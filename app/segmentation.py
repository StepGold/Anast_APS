from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

import torch
import segmentation_models_pytorch as smp


WEIGHTS = Path(__file__).resolve().parent / "models" / "best.pt"

MEAN = np.array(
    [0.485, 0.456, 0.406],
    dtype=np.float32
)

STD = np.array(
    [0.229, 0.224, 0.225],
    dtype=np.float32
)


@lru_cache(maxsize=1)
def load_model():
    if not WEIGHTS.is_file():
        raise FileNotFoundError(
            f"Файл весов не найден: {WEIGHTS}"
        )

    device = torch.device(
        "cuda" if torch.cuda.is_available()
        else "cpu"
    )

    checkpoint = torch.load(
        WEIGHTS,
        map_location="cpu",
        weights_only=True
    )

    model = smp.Unet(
        checkpoint["encoder"],
        encoder_weights=None,
        in_channels=3,
        classes=1
    )

    model.load_state_dict(
        checkpoint["model"],
        strict=True
    )

    model.to(device).eval()

    return (
        model,
        device,
        checkpoint["size"],
        checkpoint["threshold"]
    )


def preprocess(image, size):
    image = image.convert("RGB").resize(
        (size, size),
        Image.Resampling.BILINEAR
    )

    x = np.asarray(
        image,
        dtype=np.float32
    ) / 255.0

    x = (x - MEAN) / STD

    return torch.from_numpy(
        x.transpose(2, 0, 1).copy()
    ).unsqueeze(0)


def predict_mask(image):
    model, device, size, threshold = load_model()

    x = preprocess(image, size).to(device)

    with torch.inference_mode():
        probability = model(x).sigmoid()[0, 0].cpu().numpy()

    probability = np.asarray(
        Image.fromarray(probability).resize(
            image.size,
            Image.Resampling.BILINEAR
        )
    )

    return (
        probability >= threshold
    ).astype(np.float32)
