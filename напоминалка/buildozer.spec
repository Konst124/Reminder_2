[app]

title = Напоминалка лекарств
package.name = medsreminder
package.domain = org.radio

source.dir = .
source.include_exts = py,kv,json,png
source.exclude_dirs = bin, build, .buildozer, __pycache__

version = 1.0
requirements = python3,kivy,pyjnius,android

orientation = portrait
fullscreen = 0
android.permissions = POST_NOTIFICATIONS, FOREGROUND_SERVICE_HEALTH, WAKE_LOCK, VIBRATE, USE_FULL_SCREEN_INTENT

# Фоновый сервис: foreground + автоперезапуск.
# Тип health нужен Android 14+ (иначе startForeground выбросит исключение).
services = medsreminder:services/meds_service.py:foreground:sticky:foregroundServiceType=health

android.api = 35
android.minapi = 21
p4a.branch = develop

log_level = 2

[buildozer]

log_level = 2
warn_on_root = 1
