"""Windows-версия напоминалки (без Kivy).

Использует то же расписание meds_schedule.py и ту же логику уведомлений.
Запуск: python desktop.py
"""

import datetime
import threading
import time
import tkinter as tk
from tkinter import ttk

import meds_schedule as sched

BG = "#101014"
CARD = "#24252b"
ACCENT = "#ffdb33"
TEXT = "#ffffff"
OK = "#5cdb73"
BTN = "#2f3d55"

CHECK_MS = 5000
LATE_WINDOW_SEC = 3 * 60 * 60


class ReminderApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Напоминалка лекарств")
        self.root.geometry("900x760")
        self.root.configure(bg=BG)

        self.scale = float(sched.load_setting("font_scale", 1.0))
        self.enabled = True
        self.notified = set()
        self.alarm_stop = threading.Event()
        self.alarm_thread = None

        self._build_header()
        self._build_list()
        self.root.after(1500, self.check_due)

    # ---------- шрифты ----------
    def f(self, size, bold=False):
        weight = "bold" if bold else "normal"
        return ("Segoe UI", max(12, int(size * self.scale)), weight)

    def _build_header(self):
        top = tk.Frame(self.root, bg=BG)
        top.pack(fill="x", padx=16, pady=(14, 6))

        tk.Label(
            top,
            text="НАПОМИНАЛКА ЛЕКАРСТВ",
            font=self.f(32, True),
            fg=ACCENT,
            bg=BG,
        ).pack(anchor="w")

        self.status = tk.Label(
            top,
            text="Сегодня: " + datetime.date.today().strftime("%d.%m.%Y"),
            font=self.f(21),
            fg=TEXT,
            bg=BG,
        )
        self.status.pack(anchor="w", pady=(4, 10))

        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill="x", padx=16, pady=6)
        self.toggle_btn = tk.Button(
            bar, text="ВЫКЛЮЧИТЬ", font=self.f(20, True), bg="#ff8c40", fg="#000000",
            command=self.toggle, width=14,
        )
        self.toggle_btn.pack(side="left", padx=4, pady=4)
        tk.Button(
            bar, text="ТЕСТ ЗВУКА", font=self.f(20, True), bg=BTN, fg=TEXT,
            command=self.test_sound,
        ).pack(side="left", padx=4, pady=4)
        tk.Button(
            bar, text="СТОП ЗВУК", font=self.f(20), bg="#5a2b2b", fg=TEXT,
            command=self.stop_sound,
        ).pack(side="left", padx=4, pady=4)
        tk.Button(
            bar, text="А−", font=self.f(20), bg=BTN, fg=TEXT,
            command=lambda: self.change_scale(-0.15), width=4,
        ).pack(side="left", padx=4, pady=4)
        tk.Button(
            bar, text="А+", font=self.f(20, True), bg=ACCENT, fg="#000000",
            command=lambda: self.change_scale(0.15), width=4,
        ).pack(side="left", padx=4, pady=4)

    def _build_list(self):
        if hasattr(self, "canvas"):
            self.canvas.destroy()
        self.canvas = tk.Canvas(self.root, bg=BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.root, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=BG)
        self.inner.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True, padx=(16, 0), pady=10)
        scrollbar.pack(side="right", fill="y", pady=10)

        day = datetime.date.today().isoformat()
        for item in sched.load_schedule():
            card = tk.Frame(
                self.inner, bg=CARD, highlightbackground="#3a3b42", highlightthickness=2
            )
            card.pack(fill="x", pady=6)
            tk.Label(
                card, text=item["name"], font=self.f(28, True), fg=ACCENT, bg=CARD,
            ).pack(anchor="w", padx=12, pady=(8, 2))
            if item["dose"]:
                tk.Label(
                    card, text=item["dose"], font=self.f(21), fg=TEXT, bg=CARD,
                ).pack(anchor="w", padx=12)
            if item["note"]:
                tk.Label(
                    card, text=item["note"], font=self.f(19), fg="#d0d0d5", bg=CARD,
                ).pack(anchor="w", padx=12, pady=(0, 6))

            for t in item["times"]:
                row = tk.Frame(card, bg=CARD)
                row.pack(fill="x", padx=10, pady=4)
                key = sched.event_key(item, t)
                tk.Button(
                    row, text=t, font=self.f(24, True), fg=ACCENT, bg=BTN, width=7,
                    command=lambda n=item["name"], tm=t: self.edit_time(n, tm),
                ).pack(side="left", padx=(0, 8))
                taken = sched.is_taken(key, day)
                tk.Button(
                    row,
                    text="ПРИНЯТО ✓" if taken else "НЕ ПРИНЯТО",
                    font=self.f(20, True),
                    fg="#000000" if taken else TEXT,
                    bg=OK if taken else "#4a4a51",
                    command=lambda k=key, st=taken: self.set_taken(k, not st),
                ).pack(side="left", fill="x", expand=True)

        tk.Label(
            self.inner,
            text="Нажмите на время, чтобы изменить его. Нажмите «НЕ ПРИНЯТО», чтобы отметить приём.",
            font=self.f(18),
            fg="#bdbdc4",
            bg=BG,
            wraplength=850,
        ).pack(anchor="w", padx=12, pady=10)

    def set_taken(self, key, value):
        sched.set_taken(key, value)
        self._build_list()

    def change_scale(self, delta):
        self.scale = min(2.0, max(0.85, round(self.scale + delta, 2)))
        sched.save_setting("font_scale", self.scale)
        self._build_list()

    def toggle(self):
        self.enabled = not self.enabled
        self.toggle_btn.configure(text="ВКЛЮЧИТЬ" if not self.enabled else "ВЫКЛЮЧИТЬ")
        self.status.configure(
            text="Напоминания ВЫКЛЮЧЕНЫ" if not self.enabled else "Напоминания включены"
        )

    def edit_time(self, med_name, old_time):
        win = tk.Toplevel(self.root, bg=BG)
        win.title("Изменить время")
        win.geometry("520x340")
        tk.Label(win, text=med_name, font=self.f(26, True), fg=ACCENT, bg=BG).pack(pady=12)
        tk.Label(win, text="Новое время (ЧЧ:ММ):", font=self.f(21), fg=TEXT, bg=BG).pack()
        entry = tk.Entry(win, font=self.f(34), justify="center")
        entry.insert(0, old_time)
        entry.pack(pady=12)
        entry.focus_set()
        entry.select_range(0, "end")
        error = tk.Label(win, text="", font=self.f(18), fg="#ff8c80", bg=BG)
        error.pack()

        def save(event=None):
            value = entry.get().strip()
            if not sched.valid_time(value):
                error.configure(text="Введите время как 08:00")
                return
            items = sched.load_schedule()
            for item in items:
                if item["name"] == med_name:
                    item["times"] = sorted(
                        set(t for t in item["times"] if t != old_time) | {value}
                    )
            sched.save_schedule(items)
            win.destroy()
            self._build_list()
            self.status.configure(text="Время сохранено: " + med_name + " — " + value)

        tk.Button(win, text="ОК", font=self.f(22, True), bg=ACCENT, fg="#000000",
                  command=save, width=10).pack(pady=6)
        entry.bind("<Return>", save)
        tk.Button(win, text="ОТМЕНА", font=self.f(20), bg=BTN, fg=TEXT,
                  command=win.destroy).pack(pady=2)

    # ---------- звук ----------
    def beep_loop(self, seconds=20):
        import winsound

        end = time.time() + seconds
        while time.time() < end and not self.alarm_stop.wait(0.2):
            try:
                winsound.Beep(1200, 300)
            except Exception:
                pass
            time.sleep(0.15)

    def start_sound(self, seconds=20):
        self.stop_sound()
        self.alarm_stop = threading.Event()
        self.alarm_thread = threading.Thread(
            target=self.beep_loop, args=(seconds,), daemon=True
        )
        self.alarm_thread.start()

    def stop_sound(self):
        if hasattr(self, "alarm_stop"):
            self.alarm_stop.set()

    def test_sound(self):
        self.start_sound(6)
        self.status.configure(text="Тестовый звук идёт 6 секунд")

    def show_alarm(self, event, full_key):
        self.notified.add(full_key)
        self.start_sound(20)
        win = tk.Toplevel(self.root, bg=BG)
        win.title("ПРИЁМ ЛЕКАРСТВА")
        win.geometry("760x480")
        tk.Label(
            win, text="ПРИЁМ ЛЕКАРСТВА", font=self.f(34, True), fg=ACCENT, bg=BG
        ).pack(pady=(24, 12))
        text = "%s\n%s\nВремя: %s" % (
            event["name"],
            event["dose"],
            event["time_str"],
        )
        if event["note"]:
            text += "\n" + event["note"]
        tk.Label(
            win, text=text, font=self.f(26), fg=TEXT, bg=BG, justify="left", wraplength=680
        ).pack(pady=12)

        def close(mark=True):
            if mark:
                sched.set_taken(event["key"], True)
                self._build_list()
            self.stop_sound()
            win.destroy()

        tk.Button(
            win, text="ПРИНЯТО ✓", font=self.f(26, True), bg=OK, fg="#000000",
            command=lambda: close(True), width=16,
        ).pack(pady=12)
        tk.Button(
            win, text="ЗАКРЫТЬ", font=self.f(22), bg=BTN, fg=TEXT,
            command=lambda: close(False),
        ).pack()

    # ---------- проверка времени ----------
    def check_due(self):
        if self.enabled:
            now = datetime.datetime.now()
            day = now.date().isoformat()
            taken = set(sched.load_taken().get(day, []))
            for event in sched.today_events():
                due = datetime.datetime.combine(now.date(), event["time"]).timestamp()
                delta = time.time() - due
                full_key = day + "|" + event["key"]
                if (
                    0 <= delta <= LATE_WINDOW_SEC
                    and full_key not in self.notified
                    and event["key"] not in taken
                ):
                    self.show_alarm(event, full_key)
        self.root.after(CHECK_MS, self.check_due)


if __name__ == "__main__":
    root = tk.Tk()
    ReminderApp(root)
    root.mainloop()
