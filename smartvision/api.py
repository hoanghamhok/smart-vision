"""Local HTTP API. Only generated identifiers are accepted as file references."""

import csv
import io
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .session import ACTIVE, Monitor, preview
from .settings import (
    CLASSES,
    DATA,
    DEMO,
    MAX_UPLOAD,
    PORT,
    REPORT_PORT,
    ROOT,
    telegram_ready,
)
from .store import Store
from .world import DEFAULT_PROMPTS, VOCAB, prepare_prompts

storage = Store(DATA)
monitor = Monitor(storage)
Source = Literal["demo", "upload", "camera"]
Key = Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]
Review = Literal["pending", "confirmed", "false"]
WEB = ROOT / "web"


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    source: Source = "demo"
    camera: int = Field(default=0, ge=0, le=8)
    upload: Key | None = None
    timeout: float = Field(default=30, ge=1, le=600)
    radius: float = Field(default=0.45, ge=0.1, le=2)
    confidence: float = Field(default=0.35, ge=0.1, le=0.95)
    roi: tuple[float, float, float, float] | None = None
    classes: list[int] = Field(default_factory=lambda: list(CLASSES), max_length=len(CLASSES))
    prompts: list[str] = Field(default_factory=lambda: list(DEFAULT_PROMPTS), max_length=12)
    background: bool = True
    world_confidence: float = Field(default=0.28, ge=0.1, le=0.95)
    require_owner: bool = True
    speed: Literal[1, 2, 4, 8] = 1
    telegram: bool = False

    @model_validator(mode="after")
    def validate_fields(self):
        if self.source == "upload" and not self.upload:
            raise ValueError("Thiếu video")
        if not set(self.classes).issubset(CLASSES):
            raise ValueError("Loại đồ vật không hợp lệ")
        prepare_prompts(self.prompts)
        if not (self.classes or self.prompts or self.background):
            raise ValueError("Cần bật ít nhất một phương pháp phát hiện")
        if self.roi:
            x, y, r, b = self.roi
            if not (0 <= x < r <= 1 and 0 <= y < b <= 1 and r - x >= 0.03 and b - y >= 0.03):
                raise ValueError("Vùng chọn không hợp lệ")
        if self.telegram and (self.source == "demo" or not telegram_ready()):
            raise ValueError("Telegram chưa khả dụng")
        return self


class Verdict(BaseModel):
    review: Review


@asynccontextmanager
async def lifespan(app):
    yield
    monitor.stop()
    if monitor.thread:
        monitor.thread.join(timeout=20)


app = FastAPI(title="Smart Vision", version="2.0", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.middleware("http")
async def local(request: Request, call_next):
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        if origin and origin not in {f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"}:
            return JSONResponse({"detail": "Nguồn yêu cầu không hợp lệ."}, status_code=403)
        if request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "Yêu cầu khác nguồn."}, status_code=403)
        if request.url.path == "/api/upload" and not (
            0 < int(request.headers.get("content-length", "0")) <= MAX_UPLOAD + 65536
        ):
            return JSONResponse({"detail": "Tệp phải có dung lượng tối đa 1 GB."}, status_code=413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(WEB / "index.html")


@app.get("/api/config")
def config():
    return dict(
        classes=CLASSES,
        prompts=DEFAULT_PROMPTS,
        vocabulary=VOCAB,
        telegram=telegram_ready(),
        report=f"http://127.0.0.1:{REPORT_PORT}",
        demo=DEMO.exists(),
        name="Smart Vision",
    )


def resolve(options):
    if options.source == "demo":
        return DEMO, "ABODA · Phòng học"
    if options.source == "camera":
        return None, f"Webcam {options.camera}"
    path = storage.uploads / (options.upload + ".video")
    if not path.is_file():
        raise HTTPException(404, "Video không còn tồn tại. Hãy tải lại.")
    return path, path.with_suffix(".txt").read_text(encoding="utf8")


@app.post("/api/upload")
def upload(file: UploadFile):
    name = Path(file.filename or "").name
    if Path(name).suffix.lower() not in (".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v"):
        raise HTTPException(415, "Chọn video MP4, AVI, MOV, MKV hoặc WebM.")
    key = uuid4().hex
    path = storage.uploads / (key + ".video")
    try:
        size = 0
        with path.open("wb") as out:
            while block := file.file.read(1024 * 1024):
                if not size and not (
                    block[4:8] == b"ftyp"
                    or block[:4] in (b"RIFF", b"\x1aE\xdf\xa3")
                    or block[4:8] in (b"moov", b"mdat", b"wide")
                ):
                    raise HTTPException(415, "Nội dung tệp không phải video được hỗ trợ.")
                size += len(block)
                if size > MAX_UPLOAD:
                    raise HTTPException(413, "Tệp vượt quá 1 GB.")
                out.write(block)
        preview("upload", path)
        path.with_suffix(".txt").write_text(name[:180], encoding="utf8")
    except Exception as exc:
        path.unlink(missing_ok=True)
        if isinstance(exc, ValueError):
            raise HTTPException(400, str(exc)) from exc
        raise
    return {"upload": key, "title": name[:180]}


@app.post("/api/preview")
def still(options: Options):
    path, _ = resolve(options)
    if options.source == "camera" and monitor.status()["status"] in ACTIVE:
        raise HTTPException(409, "Đang xử lý. Hãy dừng trước khi xem thử camera.")
    try:
        return Response(preview(options.source, path, options.camera), media_type="image/jpeg")
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.post("/api/start")
def start(options: Options):
    path, title = resolve(options)
    try:
        return monitor.start(options, path, title)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.post("/api/stop")
def stop():
    return monitor.stop()


@app.get("/api/status")
def status():
    return monitor.status()


@app.get("/api/frame")
def frame():
    data = monitor.frame
    if data is None:
        return Response(status_code=204)
    return Response(data, media_type="image/jpeg")


@app.get("/api/events")
def events(
    review: Review | None = None,
    run_id: Key | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    return {"events": storage.events(limit, offset, review, run_id), "summary": storage.summary()}


@app.patch("/api/events/{key}")
def review_event(key: Key, verdict: Verdict):
    if not storage.update(key, "review", verdict.review):
        raise HTTPException(404, "Không tìm thấy cảnh báo.")
    return verdict


@app.get("/api/media/{key}/{kind}")
def media(key: Key, kind: Literal["jpg", "mp4"]):
    path = storage.media / f"{key}.{kind}"
    if not path.is_file():
        raise HTTPException(404, "Chưa có tệp.")
    return FileResponse(path, media_type="image/jpeg" if kind == "jpg" else "video/mp4")


@app.get("/api/export")
def export():
    buf = io.StringIO()
    columns = "id created source title seconds kind item_id owner alone confidence method review clip telegram run_id".split()
    writer = csv.DictWriter(buf, fieldnames=columns)
    writer.writeheader()
    for row in storage.events(-1):
        if row["title"].lstrip().startswith(("=", "+", "-", "@")):
            row["title"] = "'" + row["title"]
        writer.writerow(row)
    return Response(
        buf.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=smart-vision.csv"},
    )
