"""Download the models and sample video into the project, checking their hashes."""

from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
ASSETS = [
    (
        "models/yolov8s-worldv2.pt",
        "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8s-worldv2.pt",
        "9b2c17ab6124a913e9b3a5c170617920d91b0f01111a8479da69f00e2cf27792",
    ),
    (
        "models/ViT-B-32.pt",
        "https://openaipublic.azureedge.net/clip/models/40d365715913c9da98579312b702a82c18be219cc2a73407c4526f58eba950af/ViT-B-32.pt",
        "40d365715913c9da98579312b702a82c18be219cc2a73407c4526f58eba950af",
    ),
    (
        "models/yolo11s.pt",
        "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11s.pt",
        "85a76fe86dd8afe384648546b56a7a78580c7cb7b404fc595f97969322d502d5",
    ),
    (
        "demo/aboda.avi",
        "https://raw.githubusercontent.com/kevinlin311tw/ABODA/master/video9.avi",
        "452b3da0a178de185e1164aa668a7005727354bb62adf66a72cb071a2859c171",
    ),
]


def fetch():
    for name, url, digest in ASSETS:
        path = ROOT / name
        if path.is_file() and sha256(path.read_bytes()).hexdigest() == digest:
            print("OK", name)
            continue
        print("Downloading", url)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".part")
        with urlopen(url, timeout=90) as response, temp.open("wb") as out:
            while block := response.read(1024 * 1024):
                out.write(block)
        if sha256(temp.read_bytes()).hexdigest() != digest:
            temp.unlink()
            raise SystemExit("Hash mismatch: " + name)
        temp.replace(path)


if __name__ == "__main__":
    fetch()
