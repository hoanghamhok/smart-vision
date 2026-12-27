"""Pixel-based fallback for newly deposited objects in a fixed-camera view."""

import cv2
import numpy as np
from .rules import overlap


def covers(a, b):
    """Fraction of the first rectangle covered by the second."""
    x, y, r, bottom = a
    w = max(0, min(r, b[2]) - max(x, b[0]))
    h = max(0, min(bottom, b[3]) - max(y, b[1]))
    return w * h / max(1, (r - x) * (bottom - y))


def duplicate(a, b):
    return overlap(a, b) >= 0.35 or max(covers(a, b), covers(b, a)) >= 0.78


class Background:
    """Estimate a clean plate and only adapt pixels that still look like the plate."""

    def __init__(self):
        self.reference = None
        self.frames = 0

    def find(self, frame, people, known):
        h, w = frame.shape[:2]
        scale = min(1, 560 / w)
        sw, sh = round(w * scale), round(h * scale)
        image = cv2.resize(frame, (sw, sh), interpolation=cv2.INTER_AREA)
        image = cv2.GaussianBlur(image, (5, 5), 0)
        free = np.full((sh, sw), 255, dtype=np.uint8)
        for box in people:
            x, y, r, b = (round(t * scale) for t in box)
            pad = max(5, round(0.14 * (b - y)))
            cv2.rectangle(free, (x - pad, y - pad), (r + pad, b + pad), 0, -1)
        if self.reference is None or self.reference.shape != image.shape:
            self.reference = image.astype(np.float32)
            self.valid = np.zeros_like(free)
            self.free_frames = np.zeros_like(free)
            self.frames = 0
            return []
        self.free_frames = cv2.add(self.free_frames, 1)
        self.free_frames[free == 0] = 0
        learned = cv2.inRange(self.free_frames, 4, 255)
        unmasked = cv2.bitwise_and(learned, cv2.bitwise_not(self.valid))
        cv2.accumulateWeighted(image, self.reference, 1, mask=unmasked)
        self.valid |= learned
        base = cv2.convertScaleAbs(self.reference)
        # Compensate for camera exposure. Ignore scene cuts and strong camera motion.
        delta = image[::8, ::8].astype(np.int16) - base[::8, ::8]
        offset = np.median(delta, axis=(0, 1))
        adjusted = cv2.add(base, tuple(offset.tolist() + [0]))
        diff = cv2.absdiff(adjusted, image)
        mask = np.where(np.max(diff, axis=2) > 38, 255, 0).astype(np.uint8)
        mask &= free
        mask &= self.valid
        self.frames += 1
        if cv2.countNonZero(mask) > 0.3 * sw * sh:
            self.reference = None
            return []
        quiet = cv2.bitwise_and(free, cv2.bitwise_not(mask))
        cv2.accumulateWeighted(image, self.reference, 0.025, mask=quiet)
        if self.frames < 4:
            return []
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        out = []
        for region in sorted(contours, key=cv2.contourArea, reverse=True)[:40]:
            x, y, a, b = cv2.boundingRect(region)
            if x <= 1 or y <= 1 or x + a >= sw - 1 or y + b >= sh - 1:
                continue
            if (
                min(a, b) < 8
                or max(a, b) > 5 * min(a, b)
                or not 0.00065 <= a * b / (sw * sh) <= 0.11
            ):
                continue
            if cv2.contourArea(region) < 0.42 * a * b:
                continue
            box = (x / scale, y / scale, (x + a) / scale, (y + b) / scale)
            if any(duplicate(box, k) for k in known):
                continue
            out.append(box)
        return out
