import os
import time
import cv2
import numpy as np
import requests

TOKEN   = os.environ.get("TG_TOKEN", "")
CHAT_ID = os.environ.get("TG_CHAT", "")

PIVOT           = 10        # порог разности яркостей, 0..255
MOTION_FRACTION = 0.01      # 1% кадра считаем движением
FRAME_GAP       = 0.05       # пауза между сравниваемыми кадрами, с
COOLDOWN        = 30        # не чаще одного сообщения в 30 с
KERNEL          = np.ones((3, 3), np.uint8)   # не [[1]*3]*3


def grab(cam):
    ok, frame = cam.read()
    if not ok or frame is None:
        return None
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)   # правильные веса BGR
    return cv2.GaussianBlur(gray, (21, 21), 0)       # подавляем шум/мерцание


def notify(text):
    if not TOKEN:
        print("[telegram отключён]", text)
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
            json={"chat_id": CHAT_ID, "text": text},
            timeout=10,
        ).raise_for_status()
    except requests.RequestException as e:
        print("Не удалось отправить сообщение:", e)


def main():
    cam = cv2.VideoCapture(1)          # один раз, ВНЕ цикла
    if not cam.isOpened():
        raise SystemExit("Камера не открылась")
    cam.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    try:
        for _ in range(10):            # прогрев автоэкспозиции
            cam.read()

        last_send = 0.0
        while True:
            prev = grab(cam)
            time.sleep(FRAME_GAP)
            curr = grab(cam)
            if prev is None or curr is None:
                print("Кадр не получен, пауза")
                time.sleep(1)
                continue

            diff = cv2.absdiff(prev, curr)           # безопасно для uint8
            mask = cv2.threshold(diff, PIVOT, 255, cv2.THRESH_BINARY)[1]
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, KERNEL)

            square = cv2.countNonZero(mask)
            fraction = square / mask.size
            print(square, f"{fraction:.3%}")

            if fraction > MOTION_FRACTION and time.time() - last_send > COOLDOWN:
                notify(f"Движение: {fraction:.1%} кадра")
                last_send = time.time()

            cv2.imshow("mask", mask)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    except KeyboardInterrupt:
        print("Остановлено пользователем")
    finally:
        cam.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
