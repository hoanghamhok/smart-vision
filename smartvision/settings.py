import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
DATA = Path(os.getenv("SMARTVISION_DATA", ROOT / "data")).resolve()
MODEL = ROOT / "models" / "yolo11s.pt"
DEMO = ROOT / "demo" / "aboda.avi"
CLASSES = {
    24: "Ba lô",
    26: "Túi xách",
    28: "Vali",
    63: "Laptop",
    67: "Điện thoại",
    25: "Ô",
    39: "Chai nước",
    41: "Cốc",
    73: "Sách",
    64: "Chuột máy tính",
    65: "Điều khiển",
    66: "Bàn phím",
    32: "Bóng",
    36: "Ván trượt",
    38: "Vợt tennis",
    27: "Cà vạt",
    29: "Đĩa bay",
    34: "Gậy bóng chày",
    35: "Găng bóng chày",
    76: "Kéo",
    77: "Gấu bông",
    78: "Máy sấy tóc",
    79: "Bàn chải",
    1: "Xe đạp",
}
UNKNOWN = 900
WORLD_START = 1000

PROCESS_FPS = 10
PRE_SECONDS = 5
POST_SECONDS = 5
MAX_UPLOAD = 1024**3
PORT = int(os.getenv("SMARTVISION_PORT", "8765"))
REPORT_PORT = int(os.getenv("SMARTVISION_REPORT_PORT", "8766"))
for folder in ("yolo", "torch", "matplotlib", "tmp"):
    (ROOT / "work" / folder).mkdir(exist_ok=True, parents=True)
os.environ["YOLO_CONFIG_DIR"] = str(ROOT / "work/yolo")
os.environ["TORCH_HOME"] = str(ROOT / "work/torch")
os.environ["MPLCONFIGDIR"] = str(ROOT / "work/matplotlib")
os.environ["YOLO_AUTOINSTALL"] = "false"
os.environ["YOLO_OFFLINE"] = "true"
os.environ["ULTRALYTICS_HUB"] = "false"
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "protocol_whitelist;file"


def telegram_ready():
    return bool(os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"))
