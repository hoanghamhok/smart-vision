"""Check each detection method independently on ABODA 9 with no online services."""

from pathlib import Path
import sys

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from smartvision.api import Options
from smartvision.rules import Rules
from smartvision.settings import DEMO
from smartvision.vision import Detector


def check(detector, expected, options):
    detector.reset(options)
    rules = Rules(timeout=30)
    cap = cv2.VideoCapture(str(DEMO))
    fps = cap.get(cv2.CAP_PROP_FPS)
    start = round(26 * fps)
    cap.set(1, start)
    events = []
    try:
        for i in range(start, round(76 * fps)):
            if not cap.grab():
                break
            if (i - start) % 6:
                continue
            ok, frame = cap.retrieve()
            assert ok
            raw = detector.detect(frame, options.confidence, options.classes)
            people, items, new = rules.update(raw, i / fps, frame.shape[1], frame.shape[0])
            for item in new:
                events.append(
                    (
                        item.det.method,
                        item.det.label,
                        round(i / fps, 2),
                        item.det.center,
                        item.owner,
                    )
                )
    finally:
        cap.release()
    print(expected, events, flush=True)
    assert len(events) == 1, events
    method, label, seconds, (x, y), owner = events[0]
    assert method == expected and owner is not None
    assert 408 < x < 490 and 125 < y < 213 and 65 <= seconds <= 75
    if method == "YOLO-World":
        assert label == "túi tím"


if __name__ == "__main__":
    detector = Detector()
    check(detector, "Background", Options(classes=[], prompts=[]))
    check(detector, "YOLO-World", Options(classes=[], prompts=["túi tím"], background=False))
    check(detector, "YOLO11", Options(prompts=[], background=False))
    print("PASS")
