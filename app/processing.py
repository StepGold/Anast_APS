import numpy as np
from PIL import Image

from image_io import load_image
from segmentation import predict_mask
from algorithms import (
    morphological_close,
    gaussian_blur,
    remove_color_halo,
    resize_foreground,
    correct_color,
    alpha_composite
)


def replace_background(source, background):
    image = load_image(source)

    bg = np.asarray(
        load_image(background).convert("RGB"),
        dtype=np.float32
    ) / 255

    rgb = np.asarray(
        image.convert("RGB"),
        dtype=np.float32
    ) / 255

    mask = predict_mask(image)
    opacity = np.asarray(image.getchannel("A"), dtype=np.float32) / 255
    mask = np.minimum(mask, opacity)

    ys, xs = np.where(mask > .5)

    if not len(xs):
        raise ValueError("Нейросеть не обнаружила человека на исходном фото.")

    mask = morphological_close(mask)
    alpha = np.minimum(gaussian_blur(mask, 1.5), opacity)

    rgb = remove_color_halo(rgb, mask)

    bounds = (
        int(xs.min()),
        int(ys.min()),
        int(xs.max()) + 1,
        int(ys.max()) + 1
    )

    x0, y0, x1, y1 = bounds

    crop_x = max(0, x0 - 6)
    crop_y = max(0, y0 - 6)

    right = min(image.width, x1 + 6)
    bottom = min(image.height, y1 + 6)

    rgb = rgb[crop_y:bottom, crop_x:right]
    alpha = alpha[crop_y:bottom, crop_x:right]

    H, W = bg.shape[:2]

    rgb, alpha, x, y = resize_foreground(
        rgb,
        alpha,
        bounds,
        (crop_x, crop_y),
        image.size,
        (W, H)
    )

    h, w = alpha.shape

    l = max(0, x)
    t = max(0, y)
    r = min(W, x + w)
    b = min(H, y + h)

    rgb = rgb[t-y:b-y, l-x:r-x]
    alpha = alpha[t-y:b-y, l-x:r-x]

    target = bg[t:b, l:r]

    rgb = correct_color(rgb, target, alpha)
    bg[t:b, l:r] = alpha_composite(rgb, target, alpha)

    return Image.fromarray(
        np.round(bg * 255).astype(np.uint8)
    )
