"""Local text prompts for YOLO-World. No prompts or camera frames leave this machine."""

import re
from functools import lru_cache

from .settings import ROOT

WEIGHTS = ROOT / "models/yolov8s-worldv2.pt"
CLIP = ROOT / "models/ViT-B-32.pt"
DEFAULT_PROMPTS = ["ví tiền", "chìa khóa", "tai nghe", "kính mắt", "đồng hồ đeo tay"]
VOCAB = {
    "ví tiền": "wallet",
    "ví": "wallet",
    "bóp": "wallet",
    "ví da": "leather wallet",
    "chìa khóa": "keys",
    "chìa khoá": "keys",
    "chùm chìa khóa": "keyring",
    "tai nghe": "headphones",
    "tai nghe nhét tai": "earbuds",
    "hộp tai nghe": "earbud case",
    "kính": "eyeglasses",
    "kính mắt": "eyeglasses",
    "mắt kính": "eyeglasses",
    "kính râm": "sunglasses",
    "đồng hồ đeo tay": "wristwatch",
    "đồng hồ": "watch",
    "mũ": "hat",
    "mũ lưỡi trai": "baseball cap",
    "mũ bảo hiểm": "helmet",
    "máy ảnh": "camera",
    "máy tính bảng": "tablet computer",
    "sạc dự phòng": "power bank",
    "hộ chiếu": "passport",
    "áo khoác": "jacket",
    "hộp": "box",
    "hộp giấy": "cardboard box",
    "túi tím": "purple bag",
    "túi màu tím": "purple bag",
    "túi giấy": "paper bag",
    "túi": "bag",
    "bút": "pen",
    "bình nước": "water bottle",
    "bút chì": "pencil",
    "hộp cơm": "lunch box",
    "găng tay": "gloves",
    "đồ chơi": "toy",
    "giày": "shoes",
    "dép": "sandals",
    "ô": "umbrella",
    "dù": "umbrella",
}
# Visual alternatives reduce the chance of giving a background item the only requested name.
CONTEXT = (
    "person",
    "table",
    "chair",
    "floor",
    "wall",
    "clothing",
    "backpack",
    "handbag",
    "laptop",
    "book",
    "bottle",
)


def prepare_prompts(prompts):
    result = {}
    for text in prompts:
        text = " ".join(text.strip().split())
        if not re.fullmatch(r"[^\W_][\w '’\-]{0,47}", text):
            raise ValueError("Tên đồ vật phải bắt đầu bằng chữ hoặc số, tối đa 48 ký tự.")
        key = text.casefold()
        result.setdefault(VOCAB.get(key, key), text)
    return tuple(result.items())


@lru_cache(maxsize=4)
def embeddings(words):
    import torch
    import clip

    if not CLIP.is_file():
        raise ValueError("Thiếu CLIP. Chạy setup.bat để tải bộ mã hóa văn bản.")
    # Keep only the tiny text embeddings. Loading the full CLIP image encoder on the GPU
    # throughout the session would waste memory on smaller cards.
    with torch.no_grad():
        encoder, _ = clip.load(str(CLIP), device="cpu", jit=False)
        features = encoder.encode_text(clip.tokenize(list(words), truncate=True)).float()
        return torch.nn.functional.normalize(features, dim=-1).unsqueeze(0)


class World:
    def __init__(self, prompts, device):
        from ultralytics import YOLOWorld

        if not WEIGHTS.is_file():
            raise ValueError("Thiếu YOLO-World. Chạy setup.bat hoặc tắt tìm theo tên.")
        self.device = device
        self.prompts = prepare_prompts(prompts)
        requested = [w for w, _ in self.prompts]
        words = tuple(requested + [w for w in CONTEXT if w not in requested])
        self.net = YOLOWorld(str(WEIGHTS))
        # Equivalent to WorldModel.set_classes in the pinned Ultralytics version, using
        # the verified local CLIP file instead of downloading weights to the home folder.
        model = self.net.model
        model.txt_feats = embeddings(words)
        model.model[-1].nc = len(words)
        model.names = dict(enumerate(words))

    def predict(self, frame, confidence):
        results = self.net.predict(
            frame,
            device=self.device,
            conf=confidence,
            imgsz=640,
            verbose=False,
            agnostic_nms=True,
            iou=0.55,
            max_det=70,
        )[0]
        for x, y, r, b, score, i in results.boxes.data.cpu().tolist():
            if int(i) < len(self.prompts):
                yield (x, y, r, b), score, int(i), self.prompts[int(i)][1]
