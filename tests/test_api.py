"""Exercise HTTP upload → worker → SQLite → playable clip using a deterministic detector."""

import time
from types import SimpleNamespace
from unittest.mock import Mock

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from smartvision import api, evidence, session
from smartvision.rules import Detection
from smartvision.store import Store


class StubDetector:
    name = "Test"

    def reset(self, options):
        self.counter = 0

    def detect(self, frame, confidence, classes):
        self.counter += 1
        nearby = [Detection(3, 0, (30, 10, 80, 155))] if self.counter < 21 else []
        return [Detection(7, 24, (86, 76, 121, 114), 0.91), *nearby]


@pytest.fixture
def client(tmp_path, monkeypatch):
    storage = Store(tmp_path)
    monkeypatch.setattr(api, "storage", storage)
    monkeypatch.setattr(api, "monitor", session.Monitor(storage))
    monkeypatch.setattr(session, "Detector", StubDetector)
    with TestClient(api.app) as client:
        yield client


def test_http_pipeline(client, tmp_path):
    path = tmp_path / "test.avi"
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10, (320, 200))
    assert out.isOpened()
    for i in range(100):
        out.write(np.full((200, 320, 3), i + 50, dtype=np.uint8))
    out.release()
    response = client.post("/api/upload", files={"file": ("test.avi", path.read_bytes())})
    assert response.status_code == 200, response.text
    opts = {"source": "upload", "upload": response.json()["upload"], "speed": 8, "timeout": 2}
    assert client.post("/api/preview", json=opts).content[:2] == b"\xff\xd8"
    assert client.post("/api/start", json=opts).status_code == 200
    assert client.post("/api/start", json=opts).status_code == 409
    api.monitor.thread.join(timeout=90)
    state = client.get("/api/status").json()
    assert state["status"] == "done", state
    assert state["events"] == 1
    (event,) = client.get("/api/events").json()["events"]
    assert event["seconds"] == 4 and event["alone"] == 2
    assert event["clip"] == "ready"
    key = event["id"]
    assert client.get(f"/api/media/{key}/jpg").status_code == 200
    assert client.get(f"/api/media/{key}/mp4").status_code == 200
    clip = cv2.VideoCapture(str(api.storage.media / (key + ".mp4")))
    assert clip.isOpened() and clip.read()[0]
    assert 88 <= clip.get(7) <= 93
    clip.release()
    assert client.patch("/api/events/" + key, json={"review": "false"}).status_code == 200
    assert client.get("/api/events?review=false").json()["summary"]["false"] == 1
    assert "test.avi" in client.get("/api/export").text


def test_invalid_input_and_origin(client):
    for opts in (
        {"roi": [0.8, 0, 0.5, 1]},
        {"classes": [], "prompts": [], "background": False},
        {"classes": [99]},
        {"source": "upload", "upload": "../../evil"},
        {"telegram": True},
        {"timeout": 0},
    ):
        assert client.post("/api/start", json=opts).status_code == 422
    assert (
        client.post("/api/start", json={}, headers={"Origin": "https://example.com"}).status_code
        == 403
    )
    assert (
        client.post("/api/upload", files={"file": ("test.mp4", b"not a video")}).status_code == 415
    )
    assert not list(api.storage.uploads.iterdir())


def test_telegram_is_opt_in_and_mocked(client, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "test")
    mock = Mock(return_value=SimpleNamespace(status_code=200, json=lambda: {"ok": True}))
    monkeypatch.setattr(evidence.requests, "post", mock)
    recorder = evidence.Recorder(api.storage, "x", "demo", "test", True)
    assert not recorder.notify
    recorder.close()
    mock.assert_not_called()
    store = Mock()
    evidence.send_photo(store, "id", b"data", "caption")
    store.update.assert_called_once_with("id", "telegram", "sent")
    mock.side_effect = evidence.requests.Timeout()
    evidence.send_photo(store, "id", b"data", "caption")
    store.update.assert_called_with("id", "telegram", "failed")


def test_early_stop(client):
    opts = {"source": "demo", "timeout": 2}
    assert client.post("/api/start", json=opts).status_code == 200
    client.post("/api/stop")
    api.monitor.thread.join(timeout=15)
    assert client.get("/api/status").json()["status"] == "stopped"


def test_camera_preview_and_release(client, monkeypatch):
    cam = Mock()
    cam.read.return_value = (True, np.full((200, 320, 3), 125, dtype=np.uint8))
    open_cam = Mock(return_value=cam)
    monkeypatch.setattr(session.cv2, "VideoCapture", open_cam)
    opts = {"source": "camera", "camera": 2}
    response = client.post("/api/preview", json=opts)
    assert response.status_code == 200
    open_cam.assert_called_once_with(2)
    cam.release.assert_called_once()
    assert client.post("/api/start", json=opts).status_code == 200
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and api.monitor.status()["version"] < 3:
        time.sleep(0.02)
    assert client.post("/api/preview", json=opts).status_code == 409
    client.post("/api/stop")
    api.monitor.thread.join(timeout=5)
    status = api.monitor.status()
    assert status["status"] == "stopped" and status["seconds"] >= 0.18
    assert cam.release.call_count == 2


def test_camera_unavailable(client, monkeypatch):
    cam = Mock()
    cam.isOpened.return_value = False
    monkeypatch.setattr(session.cv2, "VideoCapture", Mock(return_value=cam))
    assert client.post("/api/preview", json={"source": "camera"}).status_code == 400
    cam.release.assert_called_once()
