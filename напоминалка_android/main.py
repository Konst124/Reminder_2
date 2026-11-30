"""Напоминалка приёма лекарств для Android (Xiaomi).

Крупный контрастный шрифт, настройка размера прямо в приложении,
звуковое и вибрационное оповещение, фоновый сервис.
"""

import datetime
import json
import time

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.factory import Factory
from kivy.properties import BooleanProperty, NumericProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput

import meds_schedule as sched
import notify_utils

try:
    from jnius import autoclass

    ANDROID = True
except Exception:
    ANDROID = False

SERVICE_CLASS = "org.radio.medsreminder.ServiceMedsreminder"
BG = (0.06, 0.06, 0.07, 1)
CARD = (0.14, 0.15, 0.17, 1)
TEXT = (1, 1, 1, 1)
ACCENT = (1, 0.86, 0.12, 1)
OK_COLOR = (0.36, 0.87, 0.45, 1)
BTN = (0.18, 0.24, 0.34, 1)


class RootWidget(BoxLayout):
    pass


class MedsApp(App):
    title = "Напоминалка лекарств"
    font_scale = NumericProperty(1.0)
    status_text = StringProperty("")
    service_on = BooleanProperty(False)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._last_back = 0

    # ---------- служебное ----------
    def fs(self, size):
        """Размер шрифта в sp с учётом настройки приложения и системы."""
        return "%dsp" % max(14, int(size * self.font_scale))

    def on_font_scale(self, instance, value):
        sched.save_setting("font_scale", value)
        self.rebuild_list()

    def build(self):
        Window.bind(on_keyboard=self.on_key)
        self.font_scale = float(sched.load_setting("font_scale", 1.0))
        self.status_text = "Сегодня: " + datetime.date.today().strftime("%d.%m.%Y")
        Clock.schedule_once(lambda dt: self.rebuild_list(), 0)
        Clock.schedule_once(lambda dt: self._init_android(), 0.5)
        return RootWidget()

    def on_pause(self):
        return True

    def on_resume(self):
        if ANDROID and not self.service_on:
            self.start_service()

    def _init_android(self):
        if not ANDROID:
            self.status_text = "Режим проверки на компьютере"
            return
        try:
            from android.permissions import request_permissions

            request_permissions(
                ["android.permission.POST_NOTIFICATIONS"], self._permissions_done
            )
        except Exception:
            self.start_service()
        # На старых Android callback может не прийти — страхуемся.
        Clock.schedule_once(lambda dt: self.start_service(), 1.5)

    def _permissions_done(self, permissions, grants):
        self.start_service()

    def _service(self):
        return autoclass(SERVICE_CLASS)

    def _activity(self):
        return autoclass("org.kivy.android.PythonActivity").mActivity

    # ---------- кнопки ----------
    def start_service(self):
        self.status_text = "Включение службы напоминаний..."
        if ANDROID:
            try:
                payload = json.dumps(sched.load_schedule(), ensure_ascii=False)
                self._service().start(
                    self._activity(),
                    "icon",
                    "Напоминания о лекарствах",
                    "Служба работает — напоминания придут вовремя",
                    payload,
                )
                self.service_on = True
                self.status_text = "СЛУЖБА ВКЛЮЧЕНА — напоминания активны"
            except Exception as exc:
                self.status_text = "Ошибка запуска службы: " + str(exc)[:60]
        else:
            self.status_text = "На компьютере служба не запускается"

    def stop_service(self):
        if ANDROID:
            try:
                self._service().stop(self._activity())
                self.service_on = False
                self.status_text = "СЛУЖБА ВЫКЛЮЧЕНА"
            except Exception as exc:
                self.status_text = "Ошибка остановки: " + str(exc)[:60]
        else:
            self.status_text = "На компьютере служба не запускается"

    def toggle_service(self):
        if self.service_on:
            self.stop_service()
        else:
            self.start_service()

    def test_notification(self):
        notify_utils.show_notification(
            "ПРОВЕРКА НАПОМИНАНИЯ",
            "Если вы видите это уведомление и слышите звук — всё работает.",
            777,
        )
        notify_utils.play_alarm(8)
        notify_utils.vibrate()
        self.status_text = "Тестовое уведомление отправлено"

    def stop_sound(self):
        notify_utils.stop_alarm()
        self.status_text = "Звук выключен"

    def increase_font(self):
        self.font_scale = min(2.0, round(self.font_scale + 0.15, 2))

    def decrease_font(self):
        self.font_scale = max(0.85, round(self.font_scale - 0.15, 2))

    # ---------- список лекарств ----------
    def rebuild_list(self):
        if not self.root:
            return
        grid = self.root.ids.meds_list
        grid.clear_widgets()
        items = sched.load_schedule()
        day = datetime.date.today().isoformat()
        for item in items:
            card = Factory.MedCard()
            name = Label(
                text=item["name"],
                font_size=self.fs(34),
                bold=True,
                color=ACCENT,
                size_hint_y=None,
                height=dp(52 * self.font_scale),
                halign="left",
                valign="middle",
            )
            name.bind(size=name.setter("text_size"))
            card.add_widget(name)

            for text, color, size in (
                (item["dose"], TEXT, 28),
                (item["note"], TEXT, 26),
            ):
                if text:
                    lbl = Label(
                        text=text,
                        font_size=self.fs(size),
                        color=color,
                        size_hint_y=None,
                        height=dp(42 * self.font_scale),
                        halign="left",
                        valign="middle",
                    )
                    lbl.bind(size=lbl.setter("text_size"))
                    card.add_widget(lbl)

            for t in item["times"]:
                key = sched.event_key(item, t)
                row = Factory.TimeRow()
                time_btn = Button(
                    text=t,
                    font_size=self.fs(30),
                    bold=True,
                    color=ACCENT,
                    background_color=BTN,
                    size_hint_x=None,
                    width=dp(160),
                )
                time_btn.bind(on_press=lambda inst, n=item["name"], tm=t: self.edit_time(n, tm))
                row.add_widget(time_btn)

                taken = sched.is_taken(key, day)
                take_btn = Button(
                    text="ПРИНЯТО ✓" if taken else "НЕ ПРИНЯТО",
                    font_size=self.fs(26),
                    bold=True,
                    color=(0, 0, 0, 1) if taken else TEXT,
                    background_color=OK_COLOR if taken else (0.28, 0.28, 0.3, 1),
                )
                take_btn.bind(
                    on_press=lambda inst, k=key, state=taken: self.toggle_taken(k, not state)
                )
                row.add_widget(take_btn)
                card.add_widget(row)

            grid.add_widget(card)

    def toggle_taken(self, key, value):
        sched.set_taken(key, value)
        self.rebuild_list()

    # ---------- изменение времени ----------
    def edit_time(self, med_name, old_time):
        content = BoxLayout(orientation="vertical", spacing=dp(12), padding=dp(18))
        label = Label(
            text=med_name + "\nНовое время (ЧЧ:ММ):",
            font_size=self.fs(28),
            color=TEXT,
            halign="center",
        )
        label.bind(size=label.setter("text_size"))
        content.add_widget(label)
        field = TextInput(
            text=old_time,
            font_size=self.fs(40),
            size_hint_y=None,
            height=dp(76),
            multiline=False,
            foreground_color=TEXT,
            background_color=(0.1, 0.1, 0.12, 1),
            cursor_color=ACCENT,
            halign="center",
        )
        content.add_widget(field)
        error = Label(text="", font_size=self.fs(24), color=(1, 0.4, 0.35, 1))
        content.add_widget(error)
        buttons = BoxLayout(spacing=dp(12), size_hint_y=None, height=dp(76))
        ok = Button(text="ОК", font_size=self.fs(28), background_color=BTN, color=TEXT)
        cancel = Button(
            text="ОТМЕНА", font_size=self.fs(28), background_color=(0.3, 0.3, 0.32, 1), color=TEXT
        )
        buttons.add_widget(ok)
        buttons.add_widget(cancel)
        content.add_widget(buttons)

        popup = Popup(
            title="Изменить время",
            title_size=self.fs(26),
            content=content,
            size_hint=(0.92, 0.62),
            background_color=(0.08, 0.08, 0.1, 1),
        )

        def on_ok(inst):
            value = field.text.strip()
            if not sched.valid_time(value):
                error.text = "Введите время как 08:00"
                return
            items = sched.load_schedule()
            for item in items:
                if item["name"] == med_name:
                    item["times"] = sorted(set(t for t in item["times"] if t != old_time) | {value})
            sched.save_schedule(items)
            popup.dismiss()
            self.rebuild_list()
            self.status_text = "Время сохранено: " + med_name + " — " + value

        ok.bind(on_press=on_ok)
        cancel.bind(on_press=lambda inst: popup.dismiss())
        field.bind(on_text_validate=on_ok)
        popup.open()
        field.focus = True
        field.select_all()

    # ---------- exit ----------
    def on_key(self, window, key, scancode, codepoint, modifier):
        if key != 27:  # не Android BACK
            return False
        now = time.time()
        if now - self._last_back > 2.0:
            self._last_back = now
            self.status_text = "Нажмите «назад» ещё раз для выхода"
            return True
        App.get_running_app().stop()
        return True


if __name__ == "__main__":
    MedsApp().run()
