import os
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .background import Background, duplicate
from .rules import Detection, overlap
from .settings import CLASSES, MODEL, ROOT, WORLD_START, UNKNOWN


def clothing(frame, box):
    x, y, r, b = box
    w, h = r - x, b - y
    region = frame[int(y + 0.22 * h) : int(y + 0.75 * h), int(x + 0.22 * w) : int(r - 0.22 * w)]
    if region.size < 80:
        return None
    hsv = cv2.cvtColor(region, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1, 2], None, [12, 4, 4], [0, 180, 0, 256, 0, 256])
    hist = np.sqrt(hist / max(1, hist.sum()))
    return tuple(hist.ravel().tolist())


class Detector:
    def __init__(self):
        if not MODEL.is_file():
            raise RuntimeError("Thiếu model YOLO. Chạy setup.bat để tải lại.")
        import torch
        from ultralytics import YOLO, settings

        if settings.get("sync"):
            settings.update({"sync": False})

        device = os.getenv("SMARTVISION_DEVICE", "auto").lower()
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.device = 0 if device == "cuda" else "cpu"
        self.name = torch.cuda.get_device_name(0) if self.device == 0 else "CPU"
        self.net = YOLO(str(MODEL))
        self.tracker = str(ROOT / "smartvision/bytetrack.yaml")

        self.world = None
        self.words = None

    def reset(self, options):
        from ultralytics.trackers.byte_tracker import BYTETracker
        from ultralytics.utils import YAML, IterableSimpleNamespace
        from .world import World

        cfg = IterableSimpleNamespace(**YAML.load(self.tracker))
        cfg.track_high_thresh = min(
            cfg.track_high_thresh, options.confidence, options.world_confidence
        )
        cfg.new_track_thresh = min(
            cfg.new_track_thresh, options.confidence, options.world_confidence
        )
        # Separate person and object association so a carrier cannot inherit a bag ID.
        self.trackers = [BYTETracker(args=cfg, frame_rate=30) for _ in range(2)]
        self.background = Background() if options.background else None
        self.world_confidence = options.world_confidence
        words = tuple(options.prompts)
        if words != self.words:
            self.world = World(words, self.device) if words else None
            self.words = words
        self.labels = {
            WORLD_START + i: label
            for i, (_, label) in enumerate(self.world.prompts if self.world else [])
        }
        self.counts = {"YOLO11": 0, "YOLO-World": 0, "Background": 0}

    def detect(self, frame, confidence=0.35, classes=None):
        from ultralytics.engine.results import Boxes

        selected = CLASSES if classes is None else classes
        pred = self.net.predict(
            frame,
            classes=[0, *selected],
            device=self.device,
            conf=0.1,
            imgsz=960,
            agnostic_nms=True,
            verbose=False,
        )[0]
        people, objects = [], []
        for x, y, r, b, score, kind in pred.boxes.data.cpu().tolist():
            if kind == 0:
                people.append([x, y, r, b, score, 0])
            elif score >= confidence:
                objects.append([x, y, r, b, score, int(kind)])
        self.counts["YOLO11"] += len(objects)
        persons = [p[:4] for p in people if p[4] >= 0.25]
        if self.world:
            for box, score, i, label in self.world.predict(frame, self.world_confidence):
                if any(duplicate(box, o[:4]) for o in objects) or any(
                    overlap(box, p) > 0.65 for p in persons
                ):
                    continue
                objects.append([*box, score, WORLD_START + i])
                self.counts["YOLO-World"] += 1
        if self.background:
            for box in self.background.find(frame, persons, [o[:4] for o in objects]):
                # A fixed association weight is only used internally by ByteTrack.
                # The UI and database have no invented confidence for a foreground patch.
                objects.append([*box, 0.7, UNKNOWN])
                self.counts["Background"] += 1
        out = []
        for tracker, rows in zip(self.trackers, (people, objects)):
            boxes = Boxes(np.asarray(rows, dtype=np.float32).reshape(-1, 6), frame.shape[:2])
            tracks = tracker.update(boxes, frame)
            for x, y, r, b, tid, score, kind, _ in tracks.tolist():
                if not kind and score < min(0.28, confidence):
                    continue
                box = (x, y, r, b)
                out.append(
                    Detection(
                        int(tid),
                        int(kind),
                        box,
                        score,
                        clothing(frame, box) if kind == 0 else None,
                        self.labels.get(int(kind), ""),
                    )
                )
        return out


COLORS = {
    "new": "#c7ced8",
    "attended": "#49ebc4",
    "guarded": "#49ebc4",
    "moving": "#81bafc",
    "waiting": "#ffbc52",
    "alert": "#ff4659",
}


@lru_cache(maxsize=8)
def font(size):
    for name in [
        Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/seguisb.ttf",
        "DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]:
        try:
            return ImageFont.truetype(str(name), size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def render(frame, people, items, roi):
    im = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    w, h = im.size
    pen = ImageDraw.Draw(im, "RGBA")
    size = max(12, round(w / 62))
    weight = max(2, round(w / 480))
    face = font(size)
    if roi:
        x, y, r, b = [int(v * d) for v, d in zip(roi, (w, h, w, h))]
        for region in [(0, 0, w, y), (0, b, w, h), (0, y, x, b), (r, y, w, b)]:
            pen.rectangle(region, fill=(5, 15, 20, 125))
        pen.rectangle((x, y, r, b), outline="#63d9f2", width=weight)

    def draw_box(box, color, label, bold=False):
        x, y, r, b = map(int, box)
        pen.rectangle((x, y, r, b), outline=color, width=weight + (2 if bold else 0))
        length = int(pen.textlength(label, font=face)) + 12
        left = max(0, min(w - length, x))
        top = max(0, y - size - 10)
        pen.rounded_rectangle((left, top, left + length, top + size + 9), radius=3, fill=color)
        pen.text(
            (left + 6, top + size // 2 + 4),
            label,
            anchor="lm",
            font=face,
            fill="#0a1621" if not bold else "white",
        )

    for p in people:
        draw_box(p.box, "#84b4fc", f"P{p.id}")
    for s in items:
        label = f"{s.det.label} #{s.uid}"
        if s.state in ("waiting", "alert"):
            label += f"  {int(s.elapsed)}s"
        elif s.owner:
            label += f"  · P{s.owner}"
        draw_box(s.det.box, COLORS[s.state], label, s.state == "alert")
    return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)


def jpeg(frame):
    ok, data = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 89])
    if not ok:
        raise ValueError("Không mã hóa được khung hình.")
    return data.tobytes()
