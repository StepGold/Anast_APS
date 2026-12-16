from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError


FORMATS = {
    ".png": "PNG",
    ".jpg": "JPEG",
    ".jpeg": "JPEG"
}


def validate_image(path):
    path = Path(path)

    expected = FORMATS.get(path.suffix.lower())

    if expected is None:
        raise ValueError(
            "Выберите изображение в формате PNG, JPG или JPEG."
        )

    try:
        with Image.open(path) as image:
            if image.format != expected:
                raise ValueError(
                    "Содержимое файла не соответствует его расширению."
                )

            image.verify()

        with Image.open(path) as image:
            image.load()

    except (
        OSError,
        SyntaxError,
        UnidentifiedImageError,
        Image.DecompressionBombError
    ) as error:
        raise ValueError(
            "Не удалось прочитать изображение. Выберите другой файл."
        ) from error

    return path


def load_image(path):
    with Image.open(path) as image:
        is_jpeg = image.format == "JPEG"

        image = ImageOps.exif_transpose(
            image
        ).convert("RGBA")

    if is_jpeg:
        with BytesIO() as buffer:
            image.save(buffer, format="PNG")
            buffer.seek(0)

            with Image.open(buffer) as png:
                return png.convert("RGBA")

    return image