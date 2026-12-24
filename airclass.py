"""AirClass: write over slides in the air, tidy shapes, export notes as PDF.
Index = draw | Index+middle = pause | Three fingers = next slide
Open palm = clear slide | S = save PDF | Q = quit
Put slide images (png/jpg) in a folder named "slides" (optional).
"""
import glob
import math
import time

import cv2
import numpy as np
from PIL import Image

from hand_tracker import HandTracker

W, H = 1280, 720


def load_slides():
    files = sorted(glob.glob("slides/*.png") + glob.glob("slides/*.jpg"))
    slides = [cv2.resize(cv2.imread(f), (W, H)) for f in files]
    return slides or [np.full((H, W, 3), 255, np.uint8) for _ in range(5)]


def tidy(canvas, stroke):
    """Draw the finished stroke as a clean line, triangle, rectangle or circle."""
    pts = np.array(stroke, np.int32)
    length = cv2.arcLength(pts, False)
    start, end = stroke[0], stroke[-1]
    gap = math.dist(start, end)
    colour = (200, 60, 0)
    if length > 100 and gap > 0.95 * length:
        cv2.line(canvas, start, end, colour, 5)
        return
    if length > 200 and gap < 0.15 * length:
        closed = cv2.arcLength(pts, True)
        roundness = 4 * math.pi * cv2.contourArea(pts) / closed ** 2
        corners = cv2.approxPolyDP(pts, 0.04 * closed, True)
        if roundness > 0.82:
            (x, y), r = cv2.minEnclosingCircle(pts)
            cv2.circle(canvas, (int(x), int(y)), int(r), colour, 5)
            return
        if len(corners) == 3:
            cv2.polylines(canvas, [corners], True, colour, 5)
            return
        if len(corners) == 4:
            x, y, w, h = cv2.boundingRect(pts)
            cv2.rectangle(canvas, (x, y), (x + w, y + h), colour, 5)
            return
    cv2.polylines(canvas, [pts], False, colour, 5)  # handwriting stays as drawn


def merge(slide, canvas):
    page = slide.copy()
    mask = canvas.any(axis=2)
    page[mask] = canvas[mask]
    return page


def main():
    camera = cv2.VideoCapture(0)
    tracker = HandTracker()
    slides = load_slides()
    notes = [np.zeros((H, W, 3), np.uint8) for _ in slides]
    page, stroke, last_next, missed = 0, [], 0, 0

    while True:
        ok, frame = camera.read()
        if not ok:
            print("Could not read the webcam.")
            break
        frame = cv2.resize(cv2.flip(frame, 1), (W, H))
        tip, up = tracker.read(frame)
        drawing = up == [True, False, False, False]

        if drawing:
            stroke.append(tip)
            missed = 0
        else:
            missed += 1
            if stroke and missed > 4:  # ignore brief detection glitches
                if len(stroke) > 5:
                    tidy(notes[page], stroke)
                stroke = []
                missed = 0

        if up == [True, True, True, False] and time.time() - last_next > 1.5:
            page, stroke, last_next = (page + 1) % len(slides), [], time.time()
        elif up == [True, True, True, True]:
            notes[page][:] = 0
            stroke = []

        view = merge(slides[page], notes[page])
        if len(stroke) > 1:
            cv2.polylines(view, [np.array(stroke, np.int32)], False, (0, 0, 255), 4)
        if tip:
            cv2.circle(view, (int(tip[0]), int(tip[1])), 10, (0, 0, 255), 2)
        view[H - 180:, W - 320:] = cv2.resize(frame, (320, 180))
        cv2.imshow("AirClass", view)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord("s"):
            pages = [Image.fromarray(cv2.cvtColor(merge(s, n), cv2.COLOR_BGR2RGB))
                     for s, n in zip(slides, notes)]
            pages[0].save("class_notes.pdf", save_all=True, append_images=pages[1:])
            print("Saved class_notes.pdf")

    camera.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()