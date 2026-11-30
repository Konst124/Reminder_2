"""Фоновый сервис напоминаний.

Запускается как foreground-сервис (постоянная иконка в статус-баре),
поэтому MIUI не выгружает его при закрытии приложения.
Расписание читается из schedule.json при каждой проверке — изменения
в приложении подхватываются без перезапуска сервиса.
"""

import datetime
import json
import os
import time
import traceback

from jnius import autoclass

import meds_schedule as sched
import notify_utils

CHECK_EVERY_SEC = 20
# Если телефон был выключен/сервис не работал — не докучать «просрочкой».
LATE_WINDOW_SEC = 3 * 60 * 60

PythonService = autoclass("org.kivy.android.PythonService")
context = PythonService.mService

# Держим процесс в бодрствовании, чтобы проверка не засыпала вместе с экраном.
try:
    Context = autoclass("android.content.Context")
    PowerManager = autoclass("android.os.PowerManager")
    power = context.getSystemService(Context.POWER_SERVICE)
    wake_lock = power.newWakeLock(
        PowerManager.PARTIAL_WAKE_LOCK, "medsreminder:reminder"
    )
    wake_lock.acquire()
except Exception as exc:
    print("wake_lock:", exc)

# Резервный путь: если файл расписания ещё не создан, берём аргумент запуска.
argument = os.environ.get("PYTHON_SERVICE_ARGUMENT", "")
if argument:
    try:
        data = json.loads(argument)
        if isinstance(data, list) and data and not os.path.exists(
            os.path.join(sched.data_dir(), sched.SCHEDULE_FILE)
        ):
            sched.save_schedule(data)
    except Exception:
        pass

notify_utils.create_channel()

_notified = {}  # ключ события (включает дату) -> время уведомления


def _notification_id(key):
    return 1000 + (hash(key) & 0x7FFFFFFF) % 100000


def loop():
    while True:
        try:
            now = datetime.datetime.now()
            day = now.date().isoformat()
            items = sched.load_schedule()
            taken = set(sched.load_taken().get(day, []))
            current = time.time()

            for event in sched.today_events(items):
                key = event["key"]
                due = datetime.datetime.combine(
                    now.date(), event["time"]
                ).timestamp()
                delta = current - due
                if delta < 0:
                    continue
                if delta > LATE_WINDOW_SEC:
                    continue
                full_key = day + "|" + key
                if full_key in _notified or key in taken:
                    continue

                _notified[full_key] = current
                text = event["name"] + " — " + event["dose"]
                if event["note"]:
                    text += "\n" + event["note"]
                text += "\nВремя: " + event["time_str"]
                notify_utils.show_notification(
                    "ПРИЁМ ЛЕКАРСТВА", text, _notification_id(full_key)
                )
                notify_utils.play_alarm(20)
                notify_utils.vibrate()
        except Exception:
            traceback.print_exc()
        time.sleep(CHECK_EVERY_SEC)


loop()
