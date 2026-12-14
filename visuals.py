"""Local 3:4 covers. Only the returned PNG and layout description leave this module."""

import math
import re
from io import BytesIO

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

SIZE = (900, 1200)
MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 16_000_000
PAPER = (255, 249, 237)
INK = (48, 40, 37)


def _photo(data: bytes) -> Image.Image:
    if not isinstance(data, bytes) or not 0 < len(data) <= MAX_BYTES:
        raise ValueError("请提供不超过 8 MiB 的单张图片")
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as source:
            if source.width * source.height > MAX_PIXELS or max(source.size) > 8192:
                raise ValueError("请将图片缩小到 1600 万像素以内，最长边不超过 8192 像素")
            if getattr(source, "is_animated", False):
                raise ValueError("请使用静态图片")
            source.thumbnail((1800, 2400), Image.Resampling.LANCZOS)
            return ImageOps.exif_transpose(source).convert("RGBA")
    except (OSError, Image.DecompressionBombError, SyntaxError, EOFError) as exc:
        raise ValueError("图片无法读取，请使用完整的 JPEG、PNG 或 WebP 文件") from exc


def _mix(a, b, ratio):
    return tuple(round(i + (j - i) * ratio) for i, j in zip(a, b))


def _geometry(photo: Image.Image):
    """Estimate the focus and quieter margin using the original 9×9 contrast grid."""
    small = Image.new("RGB", (96, 96), PAPER)
    thumb = photo.resize(small.size, Image.Resampling.LANCZOS)
    small.paste(thumb, mask=thumb.getchannel("A"))
    edges = ImageChops.difference(small, small.filter(ImageFilter.GaussianBlur(4)))
    cells = edges.convert("L").resize((9, 9), Image.Resampling.BOX).tobytes()
    total = sum(cells)
    dominant = small.quantize(colors=5).convert("RGB").getcolors()
    color = max(dominant)[1]
    if total < 40:
        return "居中", "top", color
    cx = sum(i % 9 * w for i, w in enumerate(cells)) / total
    cy = sum(i // 9 * w for i, w in enumerate(cells)) / total
    focus = ("左" if cx < 3 else "右" if cx > 5 else "") + (
        "上" if cy < 3 else "下" if cy > 5 else ""
    )
    # Compare the top and bottom thirds. A near tie favors the side away from focus.
    delta = sum(cells[:27]) - sum(cells[-27:])
    below = cy < 4 if abs(delta) < total * 0.05 else delta > 0
    return focus or "居中", "bottom" if below else "top", color


def _font(bold: bool):
    names = (
        ("msyhbd.ttc", "NotoSansCJK-Bold.ttc", "SourceHanSansSC-Bold.otf")
        if bold else ("msyh.ttc", "NotoSansCJK-Regular.ttc", "SourceHanSansSC-Regular.otf")
    )
    for name in (*names, "PingFang.ttc", "simhei.ttf", "msyh.ttc", "NotoSansCJK-Regular.ttc"):
        try:
            return ImageFont.truetype(name, 40)
        except OSError:
            continue
    return None


def _block(text: str, *, bold: bool, warnings: list[str]):
    """Fit real glyph bounds, with word wrapping and Chinese punctuation rules."""
    if not text.strip():
        return None
    face = _font(bold)
    plain = " ".join(text.split())
    if face is None and not plain.isascii():
        warnings.append("未找到中文字体，已略去非英文字符，请安装思源黑体后重试")
    pattern = r"[^ -~一-鿿，。！？：；、‘’“”（）《》【】…—·¥～]" if face else r"[^ -~]"
    clean = re.sub(pattern, "", plain).strip()
    if face and clean != plain:
        warnings.append("部分特殊符号未绘制")
    if not clean:
        return None
    limit, max_lines = (160, 3) if bold else (240, 3)
    words = re.findall(r"(?:[A-Za-z0-9]+|.)[，。！？：；、,.!?）》】”’]*", clean[:limit])
    sizes = range(76, 39, -4) if bold else range(36, 25, -2)
    for size in sizes:
        font = face.font_variant(size=size) if face else ImageFont.load_default(size=size)
        lines = [""]
        for word in words:
            pieces = word if font.getlength(word) > 772 else (word,)
            for piece in pieces:
                if font.getlength(lines[-1] + piece) > 772:
                    lines.append("")
                lines[-1] += piece if lines[-1] else piece.lstrip()
            if len(lines) > max_lines:
                break
        # Reduce the font before leaving one or two characters on a line alone.
        orphan = len(lines) > 1 and font.getlength(lines[-1]) < size * 2.5
        if len(lines) <= max_lines and not orphan:
            break
    if len(lines) > max_lines or len(clean) > limit:
        lines = lines[:max_lines]
        end = "…" if face else "..."
        while lines[-1] and font.getlength(lines[-1] + end) > 772:
            lines[-1] = lines[-1][:-1]
        lines[-1] = lines[-1].rstrip() + end
        warnings.append("标题过长，封面已截短" if bold else "摘要过长，封面已截短")
    text = "\n".join(line.rstrip() for line in lines)
    opts = dict(font=font, spacing=size // 4)
    measure = ImageDraw.Draw(Image.new("L", (1, 1)))
    x0, y0, x1, y1 = measure.multiline_textbbox((0, 0), text, **opts)
    block = Image.new("L", (x1 - x0, y1 - y0))
    ImageDraw.Draw(block).multiline_text((-x0, -y0), text, fill=255, **opts)
    return block


def _landscape(size: tuple[int, int]):
    """The local preview's sun and layered hills, drawn without external assets."""
    w, h = (value * 2 for value in size)
    canvas = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(canvas)
    for y in range(h):
        draw.line((0, y, w, y), _mix((246, 216, 183), PAPER, y / h))
    cx, cy, r = int(w * 0.69), int(h * 0.34), int(min(w, h) * 0.18)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), (224, 96, 61))
    for i, color in enumerate(((213, 157, 109), (137, 155, 124), (33, 88, 80))):
        points = [
            (x, h * (0.53 + i * 0.145 + 0.105 * math.cos(4.6 * x / w + i * 2.2)))
            for x in range(0, w + 1, 2)
        ]
        draw.polygon(points + [(w, h), (0, h)], color)
    return canvas.resize(size, Image.Resampling.LANCZOS)


def card(title: str, caption: str = "", photo: bytes | None = None,
         layout: str = "auto") -> tuple[bytes, str]:
    """Return an in-memory PNG and a short layout report. No source metadata copied."""
    if not isinstance(title, str) or not title.strip() or not isinstance(caption, str):
        raise ValueError("请填写标题，标题和摘要应为文字")
    if layout not in ("auto", "top", "bottom", "minimal"):
        raise ValueError("请选择自动、上方、下方或极简排版")

    picture = _photo(photo) if photo is not None else None
    focus, quiet, color = _geometry(picture) if picture else ("", "top", PAPER)
    side = quiet if layout == "auto" else layout
    paper = _mix(color, PAPER, 0.93)
    image = Image.new("RGB", SIZE, paper)
    warnings = []
    heading = _block(title, bold=True, warnings=warnings)
    summary = _block(caption, bold=False, warnings=warnings)
    blocks = [(block, ink) for block, ink in (
        (heading, INK), (summary, _mix(INK, paper, 0.23))
    ) if block is not None]
    text_h = sum(block.height for block, _ in blocks) + 34 * len(blocks)
    art_h = 1200 - 2 * 64 - text_h - 52
    y = 64 if side == "top" else 1200 - 64 - text_h
    art_y = 64 if side == "bottom" else 1200 - 64 - art_h
    if side == "minimal":
        art_h = min(420, art_h) if picture else 0
        y = (1200 - text_h - art_h - (52 if picture else 0)) // 2
        art_y = y + text_h + 52

    draw = ImageDraw.Draw(image)
    draw.rectangle((64, y, 148, y + 8), (201, 77, 45))
    for block, ink in blocks:
        y += 34
        image.paste(ink, (64, y, 64 + block.width, y + block.height), block)
        y += block.height

    if picture:
        fitted = ImageOps.contain(picture, (772, art_h), Image.Resampling.LANCZOS)
        x = (900 - fitted.width) // 2
        image.paste(fitted, (x, art_y + (art_h - fitted.height) // 2), fitted)
    elif art_h:
        image.paste(_landscape((772, art_h)), (64, art_y))

    kind = {"top": "文字在上", "bottom": "文字在下", "minimal": "极简排版"}[side]
    detail = f"画面重心估计为{focus}" if picture else ("纯文字" if not art_h else "本地绘制山景")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue(), " · ".join(dict.fromkeys([detail, kind, *warnings]))
