"""One inference worker owns the tracker, camera and recording buffers."""

import logging
import math
import threading
import time
from collections import deque
from uuid import uuid4

import cv2

from .evidence import Recorder
from .rules import Rules
from .settings import PROCESS_FPS
from .vision import Detector, jpeg, render

log = logging.getLogger(__name__)
ACTIVE = ("loading", "running", "stopping", "saving")


def video_info(cap):
    fps = cap.get(cv2.CAP_PROP_FPS)
    count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    if not (math.isfinite(fps) and 0.2 <= fps <= 240):
        raise ValueError(
            "Video thiếu tốc độ khung hình hợp lệ. Hãy chuyển sang MP4 có FPS cố định."
        )
    return fps, max(0, int(count)) if math.isfinite(count) else 0


def open_source(source, path, camera):
    if source == "camera":
        cap = cv2.VideoCapture(camera)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    else:
        cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    if not cap.isOpened():
        cap.release()
        raise ValueError(
            "Không mở được webcam. Kiểm tra quyền camera hoặc chọn chỉ số khác."
            if source == "camera"
            else "Không mở được video. Hãy kiểm tra tệp hoặc chạy setup.bat để tải lại demo."
        )
    return cap


def resize(frame):
    h, w = frame.shape[:2]
    k = min(1, 1280 / w, 960 / h)
    if k < 1:
        frame = cv2.resize(frame, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA)
    return frame


def preview(source, path, camera=0):
    cap = open_source(source, path, camera)
    try:
        if source == "demo":
            cap.set(cv2.CAP_PROP_POS_FRAMES, round(32 * cap.get(cv2.CAP_PROP_FPS)))
        if source != "camera":
            video_info(cap)
        ok, frame = cap.read()
        if not ok:
            raise ValueError("Không đọc được khung hình đầu tiên.")
        return jpeg(resize(frame))
    finally:
        cap.release()


class Monitor:
    def __init__(self, store):
        self.store = store
        self.detector = None
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.thread = None
        self.frame = None
        self.state = dict(status="idle", version=0)

    def status(self):
        with self.lock:
            return self.state.copy()

    def update(self, **values):
        with self.lock:
            self.state.update(values)

    def start(self, options, path, title):
        with self.lock:
            if self.thread and self.thread.is_alive():
                raise RuntimeError("Đang xử lý một nguồn khác.")
            self.stop_event.clear()
            self.frame = None
            key = uuid4().hex
            self.state = dict(
                status="loading",
                version=0,
                run_id=key,
                title=title,
                source=options.source,
                options=options.model_dump(),
                events=0,
            )
            self.thread = threading.Thread(
                target=self._run,
                args=(key, options, path, title),
                name="smart-vision-inference",
                daemon=True,
            )
            self.thread.start()
            return self.state.copy()

    def stop(self):
        with self.lock:
            if self.state["status"] in ("loading", "running"):
                self.state["status"] = "stopping"
                self.stop_event.set()
            return self.state.copy()

    def _run(self, key, options, path, title):
        cap, recorder = None, None
        error = ""
        try:
            if self.detector is None:
                self.detector = Detector()
            self.detector.reset(options)
            live = options.source == "camera"
            cap = open_source(options.source, path, options.camera)
            fps, total = (PROCESS_FPS, 0) if live else video_info(cap)
            start = round(fps * 26) if options.source == "demo" else 0
            if start:
                cap.set(cv2.CAP_PROP_POS_FRAMES, start)
            self.update(device=self.detector.name, duration=total / fps, start=start / fps)
            rules = Rules(options.timeout, options.radius, options.roi, options.require_owner)
            recorder = Recorder(self.store, key, options.source, title, options.telegram)
            idx = start
            count = events = 0
            next_frame = start / fps
            clock = time.monotonic()
            samples = deque(maxlen=30)
            while not self.stop_event.is_set():
                if not live and idx / fps < next_frame - 0.00001:
                    if not cap.grab():
                        break
                    idx += 1
                    continue
                ok, frame = cap.read()
                if not ok:
                    if live:
                        raise ValueError("Webcam bị ngắt kết nối.")
                    if count == 0 or total and idx < total - max(fps, total * 0.03):
                        raise ValueError("Không giải mã được toàn bộ video. Kiểm tra lại tệp.")
                    break
                t = time.monotonic() - clock if live else idx / fps
                if not live:
                    next_frame += 1 / min(fps, PROCESS_FPS)
                    idx += 1
                frame = resize(frame)
                detections = self.detector.detect(frame, options.confidence, options.classes)
                h, w = frame.shape[:2]
                people, items, alerts = rules.update(detections, t, w, h)
                picture = jpeg(render(frame, people, items, options.roi))
                recorder.push(t, picture, alerts)
                count += 1
                events += len(alerts)
                samples.append(time.monotonic())
                rate = (len(samples) - 1) / max(0.001, samples[-1] - samples[0])
                if count == 1 and not live:
                    clock = time.monotonic()
                with self.lock:
                    self.frame = picture
                    self.state.update(
                        status="stopping" if self.stop_event.is_set() else "running",
                        version=count,
                        detections_by_method=dict(getattr(self.detector, "counts", {})),
                        events=events,
                        seconds=round(t, 2),
                        fps=round(rate, 1),
                        people=len(people),
                        items=[
                            {
                                "id": s.uid,
                                "kind": s.det.kind,
                                "label": s.det.label,
                                "method": s.det.method,
                                "state": s.state,
                                "owner": s.owner,
                                "alone": round(s.elapsed, 1),
                                "confidence": round(s.det.score, 2)
                                if s.det.method != "Background"
                                else None,
                            }
                            for s in items
                        ],
                    )
                deadline = clock + (
                    t + 1 / PROCESS_FPS if live else (next_frame - start / fps) / options.speed
                )
                self.stop_event.wait(max(0, deadline - time.monotonic()))
        except ValueError as e:
            error = str(e)
            log.exception("Invalid source")
        except Exception:
            log.exception("Monitor failed")
            error = "Lỗi xử lý. Kiểm tra cửa sổ chạy ứng dụng và thử lại với SMARTVISION_DEVICE=cpu trong .env."
            self.detector = None
        finally:
            if cap is not None:
                cap.release()
            if recorder:
                self.update(status="saving")
                recorder.close()
            self.update(
                status="error" if error else "stopped" if self.stop_event.is_set() else "done",
                error=error,
            )
