"""SilentSOS Pro prototype: palm, fist, palm, fist triggers an alert.

H = stealth screen | Q = quit
Real cancel: type your PIN (SOS_PIN, default 27).
C = FAKE cancel: shows Cancelled but still sends the alert.
Set TELEGRAM_TOKEN and TELEGRAM_CHAT_ID to send real alerts.
Set SOS_PLACE (for example "Girls hostel, Block B") to include a location.
"""
import collections
import csv
import os
import threading
import time

import cv2
import numpy as np
import requests

from hand_tracker import HandTracker

SEQUENCE = ["palm", "fist", "palm", "fist"]
TIME_LIMIT, HOLD, COUNTDOWN = 8, 0.4, 5
RED, GREEN, WHITE = (0, 0, 255), (0, 220, 0), (255, 255, 255)
FONT = cv2.FONT_HERSHEY_SIMPLEX


def send_alert(clip, fps, note=""):
    """Save the video evidence, log the event and send it to Telegram."""
    stamp = time.strftime("%Y%m%d_%H%M%S")
    name = f"sos_{stamp}.mp4"
    h, w = clip[0].shape[:2]
    video = cv2.VideoWriter(name, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    for frame in clip:
        video.write(frame)
    video.release()

    message = (f"{note}SOS! Help needed at {os.getenv('SOS_PLACE', 'unknown location')}. "
               f"Time: {time.strftime('%d-%m-%Y %H:%M:%S')}")
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    status = "test mode"
    if token and chat:
        try:
            with open(name, "rb") as file:
                reply = requests.post(f"https://api.telegram.org/bot{token}/sendVideo",
                                      data={"chat_id": chat, "caption": message},
                                      files={"video": file}, timeout=60)
            status = "sent" if reply.ok else f"failed {reply.status_code}"
        except requests.RequestException:
            status = "failed: no connection"
    with open("sos_log.csv", "a", newline="") as log:
        csv.writer(log).writerow([stamp, name, status])
    print(message, "|", status)


def draw_hud(view, step, tip, progress, alert_at, now):
    h, w = view.shape[:2]
    cv2.rectangle(view, (0, 0), (w, 70), (30, 30, 30), -1)
    cv2.putText(view, "SilentSOS", (15, 45), FONT, 1, WHITE, 2)
    for i, name in enumerate(SEQUENCE):
        x = w - 320 + i * 80
        cv2.circle(view, (x, 28), 18, GREEN if i < step else (90, 90, 90), -1)
        cv2.putText(view, name, (x - 20, 64), FONT, 0.5, WHITE, 1)
    if tip and progress > 0:  # ring fills while a gesture is held
        cv2.ellipse(view, tip, (30, 30), -90, 0, int(360 * progress), GREEN, 5)
    if alert_at:
        if int(now * 4) % 2:  # flashing border
            cv2.rectangle(view, (0, 0), (w - 1, h - 1), RED, 20)
        cv2.putText(view, str(int(alert_at - now) + 1), (w // 2 - 45, h // 2 + 40),
                    FONT, 5, RED, 12)
        cv2.putText(view, "Enter PIN to cancel", (20, h - 30), FONT, 1, RED, 2)


def main():
    camera = cv2.VideoCapture(0, cv2.CAP_DSHOW)

    if not camera.isOpened():
        print("Could not open webcam.")
        return

    print("Webcam opened successfully!")

    tracker = HandTracker()
    buffer = collections.deque(maxlen=150)
    step, started, current, since, alert_at = 0, 0, None, 0, None
    used, stealth, fps, last = False, False, 15.0, time.time()
    pin, typed, fake_until = os.getenv("SOS_PIN", "27"), "", 0

    while True:
        ok, frame = camera.read()
        if not ok:
            print("Could not read the webcam.")
            break
        frame = cv2.flip(frame, 1)
        buffer.append(frame.copy())
        tip, up = tracker.read(frame)
        pose = None
        if up is not None:
            pose = "palm" if all(up) else "fist" if not any(up) else None

        now = time.time()
        fps = 0.9 * fps + 0.1 / max(now - last, 0.001)
        last = now
        if pose != current:
            current, since, used = pose, now, False
        if step and now - started > TIME_LIMIT:
            step = 0

        progress = 0
        if alert_at is None and not used and pose == SEQUENCE[step]:
            progress = min((now - since) / HOLD, 1)
            if progress >= 1:
                if step == 0:
                    started = now
                step, used = step + 1, True
                if step == len(SEQUENCE):
                    alert_at, step, typed = now + COUNTDOWN, 0, ""
        if alert_at and now >= alert_at:
            threading.Thread(target=send_alert, args=(list(buffer), fps)).start()
            alert_at = None

        if stealth:  # looks like an idle clock screen
            view = np.zeros_like(frame)
            cv2.putText(view, time.strftime("%H:%M"), (view.shape[1] // 2 - 110,
                        view.shape[0] // 2), FONT, 3, (120, 120, 120), 4)
            if alert_at:  # discreet dot so you know it can still be cancelled
                cv2.circle(view, (20, 20), 6, RED, -1)
        else:
            view = frame
            draw_hud(view, step, tip, progress, alert_at, now)
        if now < fake_until:
            cv2.putText(view, "Alert cancelled", (20, 120), FONT, 1, GREEN, 2)
        cv2.imshow("SilentSOS", view)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q") and not alert_at:
            break
        if key == ord("h"):
            stealth = not stealth
        if alert_at and ord("0") <= key <= ord("9"):
            typed = (typed + chr(key))[-len(pin):]
            if typed == pin:  # real cancel
                alert_at, typed = None, ""
        if alert_at and key == ord("c"):  # duress: pretend to cancel
            threading.Thread(target=send_alert,
                             args=(list(buffer), fps, "FORCED CANCEL. ")).start()
            alert_at, typed, fake_until = None, "", now + 3

    camera.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()