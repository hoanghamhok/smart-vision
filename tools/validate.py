"""Real video regression, separate database, no webcam or Telegram."""

import os
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
os.environ["SMARTVISION_DATA"] = str(
    root / "work" / "validation" / datetime.now().strftime("%Y%m%d-%H%M%S")
)

import cv2  # noqa: E402

from smartvision.api import Options, monitor, storage  # noqa: E402
from smartvision.settings import DEMO  # noqa: E402

opts = Options(speed=8)
monitor.start(opts, DEMO, "ABODA 9")
monitor.thread.join()
state = monitor.status()
print(state)
events = storage.events()
print(events)
assert state["status"] == "done", state
assert len(events) == 1, "Expected one unattended bag in the demo"
alert = events[0]
assert alert["owner"] is not None and 65 <= alert["seconds"] <= 76
assert 30 <= alert["alone"] < 30.3 and alert["clip"] == "ready"
clip = cv2.VideoCapture(str(storage.media / (alert["id"] + ".mp4")))
assert clip.isOpened() and clip.read()[0]
length = clip.get(cv2.CAP_PROP_FRAME_COUNT) / clip.get(cv2.CAP_PROP_FPS)
clip.release()
assert 9.8 <= length <= 10.4, length
print("PASS", alert["kind"], alert["seconds"], "s • clip", length, "s •", storage.media)
