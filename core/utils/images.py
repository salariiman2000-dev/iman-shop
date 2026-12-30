"""پردازش تصاویر: تغییر اندازه، بندانگشتی و هش ادراکی (برای جستجوی تصویری)."""
import io

from PIL import Image, ImageOps

MAX_DIMENSION = 1400
THUMB_DIMENSION = 480


def process_upload(image_file, max_dim: int = MAX_DIMENSION, quality: int = 85) -> Image.Image:
    """باز کردن و آماده‌سازی تصویر آپلودی (strip اطلاعات EXIF حساس، چرخش درست)."""
    img = Image.open(image_file)
    img.verify()  # اطمینان از سالم بودن فایل
    image_file.seek(0)
    img = Image.open(image_file)
    img = ImageOps.exif_transpose(img)
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGB")
    if max(img.size) > max_dim:
        img.thumbnail((max_dim, max_dim), Image.LANCZOS)
    return img


def image_to_bytes(img: Image.Image, fmt: str = "WEBP", quality: int = 85) -> bytes:
    buffer = io.BytesIO()
    if fmt == "JPEG":
        img = img.convert("RGB")
    img.save(buffer, format=fmt, quality=quality, optimize=True)
    return buffer.getvalue()


def make_thumbnail(img: Image.Image, size: int = THUMB_DIMENSION) -> Image.Image:
    thumb = img.copy()
    thumb.thumbnail((size, size), Image.LANCZOS)
    return thumb


def dhash(img: Image.Image, hash_size: int = 8) -> str:
    """هش ادراکی dHash — برای یافتن تصاویر مشابه در جستجوی تصویری."""
    resized = img.convert("L").resize((hash_size + 1, hash_size), Image.LANCZOS)
    pixels = list(resized.getdata())
    rows = [pixels[i * (hash_size + 1):(i + 1) * (hash_size + 1)] for i in range(hash_size)]
    bits = []
    for row in rows:
        for idx in range(hash_size):
            bits.append(1 if row[idx] > row[idx + 1] else 0)
    hex_value = 0
    for bit in bits:
        hex_value = (hex_value << 1) | bit
    return f"{hex_value:0{hash_size * hash_size // 4}x}"


def hamming_distance(hex_a: str, hex_b: str) -> int:
    """فاصله همینگ بین دو هش هگز."""
    if len(hex_a) != len(hex_b):
        return len(hex_a) * 4
    return bin(int(hex_a, 16) ^ int(hex_b, 16)).count("1")
