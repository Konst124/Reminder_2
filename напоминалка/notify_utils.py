"""Уведомления, громкий звук и вибрация.

На Android используется напрямую Java API через pyjnius: обычный
Notification с каналом IMPORTANCE_HIGH, рингтон alarm и вибрация.
На PC — заглушка для проверки интерфейса (писк через winsound).
"""

import threading
import time

CHANNEL_ID = "meds_reminder_high"
CHANNEL_NAME = "Напоминания о лекарствах"

try:
    from jnius import autoclass, cast

    ANDROID = True
except Exception:
    ANDROID = False


_alarm_lock = threading.Lock()
_alarm_thread = None
_alarm_stop = threading.Event()


def _context():
    """Контекст приложения: в сервисе и в Activity это разные объекты."""
    if not ANDROID:
        return None
    try:
        ctx = autoclass("org.kivy.android.PythonService").mService
        if ctx is not None:
            return ctx
    except Exception:
        pass
    return autoclass("org.kivy.android.PythonActivity").mActivity


def _sdk():
    if not ANDROID:
        return 0
    return autoclass("android.os.Build").VERSION.SDK_INT


def create_channel():
    """Канал с высоким приоритетом — уведомление всплывает и звучит громко."""
    if not ANDROID or _sdk() < 26:
        return
    try:
        Context = autoclass("android.content.Context")
        NotificationManager = autoclass("android.app.NotificationManager")
        NotificationChannel = autoclass("android.app.NotificationChannel")
        RingtoneManager = autoclass("android.media.RingtoneManager")

        ctx = _context()
        manager = ctx.getSystemService(Context.NOTIFICATION_SERVICE)
        if manager.getNotificationChannel(CHANNEL_ID) is not None:
            return
        channel = NotificationChannel(
            CHANNEL_ID, CHANNEL_NAME, NotificationManager.IMPORTANCE_HIGH
        )
        channel.enableVibration(True)
        channel.setVibrationPattern([0, 600, 250, 600, 250, 600])
        channel.setDescription("Звук, вибрация и всплывающие напоминания")
        try:
            uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
            if uri is not None:
                channel.setSound(cast("android.net.Uri", uri), None)
        except Exception:
            pass
        manager.createNotificationChannel(channel)
    except Exception as exc:
        print("create_channel:", exc)


def show_notification(title, text, notif_id=100):
    if not ANDROID:
        print("\n=== УВЕДОМЛЕНИЕ ===\n%s\n%s\n" % (title, text))
        return False
    try:
        create_channel()
        Context = autoclass("android.content.Context")
        Notification = autoclass("android.app.Notification")
        PendingIntent = autoclass("android.app.PendingIntent")
        Intent = autoclass("android.content.Intent")
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        R = autoclass("android.R$drawable")

        ctx = _context()
        builder = (
            Notification.Builder(ctx, CHANNEL_ID)
            if _sdk() >= 26
            else Notification.Builder(ctx)
        )
        try:
            icon = R.stat_sys_warning
        except Exception:
            icon = ctx.getApplicationInfo().icon
        builder.setSmallIcon(icon)
        builder.setContentTitle(title)
        builder.setContentText(text)
        builder.setWhen(int(time.time() * 1000))
        builder.setAutoCancel(True)
        builder.setOngoing(False)
        if _sdk() < 26:
            builder.setPriority(Notification.PRIORITY_MAX)
        if _sdk() >= 21:
            builder.setCategory(Notification.CATEGORY_ALARM)

        intent = Intent(ctx, PythonActivity)
        flags = PendingIntent.FLAG_UPDATE_CURRENT
        if _sdk() >= 31:
            flags |= PendingIntent.FLAG_IMMUTABLE
        pending = PendingIntent.getActivity(ctx, notif_id, intent, flags)
        builder.setContentIntent(pending)
        try:
            # Всплытие даже когда экран выключен (если разрешено в настройках).
            builder.setFullScreenIntent(pending, True)
        except Exception:
            pass

        manager = ctx.getSystemService(Context.NOTIFICATION_SERVICE)
        manager.notify(notif_id, builder.build())
        return True
    except Exception as exc:
        print("show_notification:", exc)
        return False


def vibrate(pattern_ms=(0, 600, 250, 600, 250, 600)):
    if not ANDROID:
        return
    try:
        Context = autoclass("android.content.Context")
        ctx = _context()
        vibrator = ctx.getSystemService(Context.VIBRATOR_SERVICE)
        if _sdk() >= 26:
            VibrationEffect = autoclass("android.os.VibrationEffect")
            effect = VibrationEffect.createWaveform(
                list(pattern_ms), -1
            )
            vibrator.vibrate(effect)
        else:
            vibrator.vibrate(list(pattern_ms), -1)
    except Exception as exc:
        print("vibrate:", exc)


_alarm_player = None


def _play_android_alarm(seconds):
    global _alarm_player
    try:
        MediaPlayer = autoclass("android.media.MediaPlayer")
        RingtoneManager = autoclass("android.media.RingtoneManager")
        AudioManager = autoclass("android.media.AudioManager")

        ctx = _context()
        uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
        if uri is None:
            uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)

        player = MediaPlayer()
        try:
            player.setDataSource(ctx, cast("android.net.Uri", uri))
        except Exception:
            player.setDataSource(ctx, uri)
        try:
            player.setAudioStreamType(AudioManager.STREAM_ALARM)
        except Exception:
            pass
        player.setLooping(True)
        player.prepare()
        with _alarm_lock:
            _alarm_player = player
        player.start()
        # Спим по кускам, чтобы кнопка «Остановить звук» сработала сразу.
        deadline = time.time() + seconds
        while time.time() < deadline and not _alarm_stop.wait(0.25):
            pass
        try:
            player.stop()
        finally:
            player.release()
            with _alarm_lock:
                if _alarm_player is player:
                    _alarm_player = None
    except Exception as exc:
        print("play_alarm:", exc)


def play_alarm(seconds=20):
    """Громкий сигнал в отдельном потоке, чтобы не блокировать приложение."""
    global _alarm_thread
    if not ANDROID:

        def desktop_beep():
            try:
                import winsound

                for _ in range(max(1, int(seconds / 2))):
                    winsound.Beep(1200, 250)
                    time.sleep(0.15)
            except Exception:
                pass

        threading.Thread(target=desktop_beep, daemon=True).start()
        return

    with _alarm_lock:
        if _alarm_thread is not None and _alarm_thread.is_alive():
            return
        _alarm_stop.clear()
        _alarm_thread = threading.Thread(
            target=_play_android_alarm, args=(seconds,), daemon=True
        )
        _alarm_thread.start()


def stop_alarm():
    """Выключить сигнал (поток звука остановится в течение ~0,25 с)."""
    _alarm_stop.set()
