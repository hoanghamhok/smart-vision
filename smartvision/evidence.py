"""Keep a bounded pre-roll and write evidence off the inference thread."""

import logging
import os
import subprocess
from collections import deque
from concurrent.futures import ThreadPoolExecutor

import imageio_ffmpeg
import requests

from .settings import POST_SECONDS, PRE_SECONDS, PROCESS_FPS, telegram_ready

log = logging.getLogger(__name__)


def send_photo(store, key, data, caption):
    # Never put a token, response body, image or request URL in a log.
    try:
        endpoint = "https://api.telegram.org/bot" + os.environ["TELEGRAM_BOT_TOKEN"] + "/sendPhoto"
        r = requests.post(
            endpoint,
            data={"chat_id": os.environ["TELEGRAM_CHAT_ID"], "caption": caption},
            files={"photo": ("alert.jpg", data, "image/jpeg")},
            timeout=(4, 10),
            allow_redirects=False,
        )
        ok = r.status_code == 200 and r.json().get("ok")
    except (requests.RequestException, ValueError, KeyError):
        ok = False
    store.update(key, "telegram", "sent" if ok else "failed")


def encode(store, key, frames):
    out = store.media / f"{key}.mp4"
    tmp = out.with_suffix(".partial.mp4")
    try:
        cmd = [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "image2pipe",
            "-framerate",
            str(PROCESS_FPS),
            "-vcodec",
            "mjpeg",
            "-i",
            "pipe:0",
            "-vf",
            "pad=ceil(iw/2)*2:ceil(ih/2)*2",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-threads",
            "2",
            "-crf",
            "22",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(tmp),
        ]
        proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
        try:
            # Re-sample source timestamps so the clip plays at source speed even on a slow CPU.
            idx = 0
            count = 1 + round((frames[-1][0] - frames[0][0]) * PROCESS_FPS)
            for i in range(min(count, (PRE_SECONDS + POST_SECONDS + 1) * PROCESS_FPS)):
                t = frames[0][0] + i / PROCESS_FPS
                while idx + 1 < len(frames) and frames[idx + 1][0] <= t + 1e-5:
                    idx += 1
                proc.stdin.write(frames[idx][1])
            proc.stdin.close()
            if proc.wait(timeout=30):
                raise RuntimeError("FFmpeg failed")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        tmp.replace(out)
        store.update(key, "clip", "ready")
    except Exception:
        log.exception("Clip %s", key)
        tmp.unlink(missing_ok=True)
        store.update(key, "clip", "failed")


class Recorder:
    def __init__(self, store, run_id, source, title, telegram):
        self.pool = ThreadPoolExecutor(max_workers=2)
        self.store, self.run_id = store, run_id
        self.source, self.title = source, title
        self.notify = telegram and source != "demo" and telegram_ready()
        self.buffer = deque(maxlen=PRE_SECONDS * (PROCESS_FPS + 2) + 1)
        self.pending = {}

    def push(self, t, jpg, alerts):
        self.buffer.append((t, jpg))
        while self.buffer[0][0] < t - PRE_SECONDS:
            self.buffer.popleft()
        for key, (end, frames) in list(self.pending.items()):
            frames.append((t, jpg))
            if t >= end:
                self.pool.submit(encode, self.store, key, frames)
                del self.pending[key]
        for item in alerts:
            key = self.store.add(self.run_id, self.source, self.title, t, item, jpg)
            self.pending[key] = t + POST_SECONDS, list(self.buffer)
            if self.notify:
                self.store.update(key, "telegram", "sending")
                caption = f"Smart Vision • {item.det.label} #{item.uid} có thể bị bỏ quên ({item.elapsed:.1f} giây)."
                self.pool.submit(send_photo, self.store, key, jpg, caption)

    def close(self):
        for key, (_, frames) in self.pending.items():
            self.pool.submit(encode, self.store, key, frames)
        self.pending.clear()
        self.pool.shutdown(wait=True)
