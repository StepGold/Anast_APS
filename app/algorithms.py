import numpy as np


def morphology(mask, operation):
    h, w = mask.shape
    padded = np.pad(mask, 1, mode="edge")
    result = mask.copy()

    for y in range(3):
        for x in range(3):
            operation(result, padded[y:y+h, x:x+w], out=result)

    return result


def morphological_close(mask):
    return morphology(morphology(mask, np.maximum), np.minimum)


def gaussian_blur(image, sigma):
    radius = round(4 * sigma)
    x = np.arange(-radius, radius + 1, dtype=np.float32)

    kernel = np.exp(-(x ** 2) / (2 * sigma ** 2))
    kernel /= kernel.sum()

    result = image.astype(np.float32, copy=False)

    for axis in (0, 1):
        padding = [(0, 0)] * result.ndim
        padding[axis] = (radius, radius)

        padded = np.moveaxis(
            np.pad(result, padding, mode="reflect"), axis, 0
        )

        n = result.shape[axis]
        filtered = np.zeros_like(np.moveaxis(result, axis, 0))

        for i, weight in enumerate(kernel):
            filtered += padded[i:i+n] * weight

        result = np.moveaxis(filtered, 0, axis)

    return result


def remove_color_halo(rgb, mask):
    core = (mask > .8).astype(np.float32)
    weight = gaussian_blur(core, 2)

    clean = gaussian_blur(
        rgb * core[..., None], 2
    ) / np.maximum(weight[..., None], 1e-6)

    edge = ((1 - core) * (weight > .001))[..., None]

    return rgb * (1 - edge) + clean * edge


def resize_axis(image, size, axis):
    data = np.moveaxis(image, axis, 0)
    n = len(data)

    if size == n:
        return image

    if size < n:
        result = np.empty((size, *data.shape[1:]), dtype=np.float32)
        scale = n / size

        for i in range(size):
            start = i * scale
            end = min((i + 1) * scale, n)

            first = int(start)
            last = min(n, int(np.ceil(end)))

            pixels = np.arange(first, last)
            weights = np.minimum(end, pixels + 1) - np.maximum(start, pixels)
            weights = (weights / (end - start)).astype(np.float32)
            weights = weights.reshape((-1,) + (1,) * (data.ndim - 1))

            result[i] = (data[first:last] * weights).sum(axis=0)

    else:
        pos = np.clip(
            (np.arange(size) + .5) * n / size - .5,
            0,
            n - 1
        )

        left = np.floor(pos).astype(int)
        right = np.minimum(left + 1, n - 1)

        weight = (pos - left).astype(np.float32)
        weight = weight.reshape((-1,) + (1,) * (data.ndim - 1))

        result = data[left] * (1 - weight) + data[right] * weight

    return np.moveaxis(result, 0, axis)


def resize_image(image, width, height):
    return resize_axis(
        resize_axis(image, width, 1), height, 0
    )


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

    premultiplied = resize_image(
        rgb * alpha[..., None], new_w, new_h
    )

    alpha = np.clip(resize_image(alpha, new_w, new_h), 0, 1)

    rgb = np.clip(
        premultiplied / np.maximum(alpha[..., None], 1e-6),
        0,
        1
    )

    center_x = (source_cx - crop_x) * new_w / old_w
    center_y = (source_cy - crop_y) * new_h / old_h

    x = round(target_cx - center_x)
    y = round(target_cy - center_y)

    return rgb, alpha, x, y


def correct_color(rgb, target, alpha):
    a = alpha[..., None]
    total = max(a.sum(), 1e-6)

    fg_mean = (rgb * a).sum((0, 1)) / total
    bg_mean = (target * a).sum((0, 1)) / total

    gain = np.clip(
        (bg_mean + .08) / (fg_mean + .08),
        .65,
        1.45
    )

    rgb = np.clip(rgb * (.65 + .35 * gain), 0, 1)

    ambient = gaussian_blur(target, 5)
    wrap = .18 * 4 * a * (1 - a)

    return rgb * (1 - wrap) + ambient * wrap


def alpha_composite(rgb, target, alpha):
    a = alpha[..., None]

    return np.clip(
        rgb ** 2.2 * a + target ** 2.2 * (1 - a),
        0,
        1
    ) ** (1 / 2.2)
