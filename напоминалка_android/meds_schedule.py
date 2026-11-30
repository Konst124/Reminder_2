"""Расписание приёма лекарств и работа с локальными файлами приложения.

Этот модуль используют и основное приложение, и фоновый сервис, поэтому
он не должен зависеть от Kivy.
"""

import datetime
import json
import os
import re

SCHEDULE_FILE = "schedule.json"
TAKEN_FILE = "taken.json"
SETTINGS_FILE = "settings.json"

# Время по умолчанию. Меняется прямо в приложении (нажмите на часы).
# Дозы указаны только как подсказка — уточните у врача!
DEFAULT_SCHEDULE = [
    {
        "name": "Омепразол",
        "dose": "1 капсула (по назначению врача)",
        "note": "за 30 минут до еды",
        "times": ["08:00", "20:00"],
    },
    {
        "name": "Бифидум",
        "dose": "1 пакетик/капсула (по назначению врача)",
        "note": "во время еды",
        "times": ["08:00", "14:00", "20:00"],
    },
    {
        "name": "Альфа Нормикс",
        "dose": "по назначению врача",
        "note": "после еды",
        "times": ["08:00", "20:00"],
    },
    {
        "name": "Ксарелта",
        "dose": "по назначению врача",
        "note": "во время ужина, строго в одно и то же время",
        "times": ["20:00"],
    },
    {
        "name": "Супрастин",
        "dose": "по назначению врача",
        "note": "вечером (может вызывать сонливость)",
        "times": ["21:00"],
    },
]

TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def data_dir():
    """Внутренняя папка приложения: доступна и UI, и сервису без прав SD-карты."""
    try:
        from android.storage import app_storage_path

        return app_storage_path()
    except Exception:
        return os.path.dirname(os.path.abspath(__file__))


def _path(filename):
    return os.path.join(data_dir(), filename)


def valid_time(value):
    return bool(TIME_RE.match((value or "").strip()))


def load_schedule():
    try:
        with open(_path(SCHEDULE_FILE), "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list) and data:
            cleaned = []
            for item in data:
                times = [t for t in item.get("times", []) if valid_time(t)]
                cleaned.append(
                    {
                        "name": str(item.get("name", "")),
                        "dose": str(item.get("dose", "")),
                        "note": str(item.get("note", "")),
                        "times": sorted(set(times)),
                    }
                )
            if cleaned:
                return cleaned
    except Exception:
        pass
    save_schedule(DEFAULT_SCHEDULE)
    return json.loads(json.dumps(DEFAULT_SCHEDULE))


def save_schedule(items):
    with open(_path(SCHEDULE_FILE), "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)


def load_taken():
    try:
        with open(_path(TAKEN_FILE), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_taken(data):
    with open(_path(TAKEN_FILE), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def is_taken(key, day=None):
    day = day or datetime.date.today().isoformat()
    return key in load_taken().get(day, [])


def set_taken(key, value, day=None):
    day = day or datetime.date.today().isoformat()
    data = load_taken()
    keys = set(data.get(day, []))
    if value:
        keys.add(key)
    else:
        keys.discard(key)
    data[day] = sorted(keys)
    # Храним только последние 14 дней.
    for old in sorted(data)[:-14]:
        data.pop(old, None)
    save_taken(data)


def load_setting(name, default):
    try:
        with open(_path(SETTINGS_FILE), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get(name, default)
    except Exception:
        return default


def save_setting(name, value):
    try:
        with open(_path(SETTINGS_FILE), "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    data[name] = value
    with open(_path(SETTINGS_FILE), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def event_key(item, time_str):
    return "%s|%s" % (item["name"], time_str)


def time_object(time_str):
    return datetime.datetime.strptime(time_str, "%H:%M").time()


def today_events(items=None):
    """Плоский список событий: ключ, время, название, доза, примечание."""
    items = items if items is not None else load_schedule()
    events = []
    for item in items:
        for t in item["times"]:
            events.append(
                {
                    "key": event_key(item, t),
                    "time": time_object(t),
                    "time_str": t,
                    "name": item["name"],
                    "dose": item["dose"],
                    "note": item["note"],
                }
            )
    return sorted(events, key=lambda e: e["time"])
