import cv2
import numpy as np
from PIL import Image
from image_io import load_image
from segmentation import predict_mask


def resize_foreground(rgb, alpha, bounds, crop_origin, source_size, background_size):
    x0, y0, x1, y1 = bounds
    crop_x, crop_y = crop_origin
    source_width, source_height = source_size
    width, height = background_size

    source_cx = (x0 + x1) / 2
    source_cy = (y0 + y1) / 2

    target_cx = source_cx / source_width * width
    target_cy = source_cy / source_height * height

    available_width = 2 * min(target_cx, width - target_cx)
    scale = min(height / source_height, available_width / (x1 - x0))

    old_h, old_w = alpha.shape

    new_w = max(1, round(old_w * scale))
    new_h = max(1, round(old_h * scale))

    interpolation = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR

    premultiplied = cv2.resize(
        rgb * alpha[..., None],
        (new_w, new_h),
        interpolation=interpolation
    )

    alpha = cv2.resize(
        alpha,
        (new_w, new_h),
        interpolation=interpolation
    )

    rgb = premultiplied / np.maximum(alpha[..., None], 1e-6)
    rgb = np.clip(rgb, 0, 1)
    alpha = np.clip(alpha, 0, 1)

    center_x = (source_cx - crop_x) * new_w / old_w
    center_y = (source_cy - crop_y) * new_h / old_h

    x = round(target_cx - center_x)
    y = round(target_cy - center_y)

    return rgb, alpha, x, y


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

    mask = np.clip(predict_mask(image), 0, 1).astype(np.float32)
    opacity = np.asarray(image.getchannel("A"), dtype=np.float32) / 255
    mask = np.minimum(mask, opacity)

    ys, xs = np.where(mask > .5)

    if not len(xs):
        raise ValueError("Нейросеть не обнаружила человека на исходном фото.")

    mask = cv2.morphologyEx(
        mask,
        cv2.MORPH_CLOSE,
        np.ones((3, 3), np.uint8)
    )

    alpha = np.minimum(
        cv2.GaussianBlur(mask, (0, 0), 1.5),
        opacity
    )

    core = (mask > .8).astype(np.float32)
    weight = cv2.GaussianBlur(core, (0, 0), 2)

    clean = cv2.GaussianBlur(
        rgb * core[..., None], (0, 0), 2
    ) / np.maximum(weight[..., None], 1e-6)

    edge = ((1 - core) * (weight > .001))[..., None]
    rgb = rgb * (1 - edge) + clean * edge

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
    a = alpha[..., None]

    fg_mean = (rgb * a).sum((0, 1)) / max(a.sum(), 1e-6)
    bg_mean = (target * a).sum((0, 1)) / max(a.sum(), 1e-6)

    gain = np.clip(
        (bg_mean + .08) / (fg_mean + .08),
        .65,
        1.45
    )

    rgb = np.clip(rgb * (.65 + .35 * gain), 0, 1)

    ambient = cv2.GaussianBlur(target, (0, 0), 5)
    wrap = .18 * 4 * a * (1 - a)

    rgb = rgb * (1 - wrap) + ambient * wrap

    bg[t:b, l:r] = np.clip(
        rgb ** 2.2 * a + target ** 2.2 * (1 - a),
        0,
        1
    ) ** (1 / 2.2)

    return Image.fromarray(
        np.round(bg * 255).astype(np.uint8)
    )