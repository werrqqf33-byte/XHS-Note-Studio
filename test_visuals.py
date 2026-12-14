import unittest
from io import BytesIO
from unittest.mock import patch

try:
    from PIL import Image, ImageDraw, PngImagePlugin
except ModuleNotFoundError as exc:
    raise unittest.SkipTest("Install Pillow for the optional cover tests.") from exc

import visuals


def sample(focus_y=12):
    photo = Image.new("RGBA", (96, 96), "white")
    draw = ImageDraw.Draw(photo)
    for i in range(0, 96, 4):
        draw.rectangle((i, focus_y, i + 1, focus_y + 12), fill="teal")
    tags = PngImagePlugin.PngInfo()
    tags.add_text("Comment", "Sample metadata")
    exif = Image.Exif()
    exif[270] = "Test image"
    data = BytesIO()
    photo.save(data, format="PNG", pnginfo=tags, exif=exif)
    return data.getvalue()


class VisualTests(unittest.TestCase):
    def test_focus_and_metadata(self):
        for y, expected in ((12, "文字在下"), (74, "文字在上")):
            png, report = visuals.card("桌面收纳", "把常用的三件物品放在手边", sample(y))
            self.assertIn(expected, report)
            with Image.open(BytesIO(png)) as cover:
                self.assertEqual(cover.size, (900, 1200))
                self.assertEqual(cover.format, "PNG")
                self.assertFalse(cover.getexif())
                self.assertNotIn("Comment", cover.info)
                cover.load()

    def test_manual_layouts(self):
        for layout, label in (("bottom", "文字在下"), ("top", "文字在上"),
                              ("minimal", "极简排版")):
            png, report = visuals.card("Sketchbook", photo=sample(), layout=layout)
            self.assertIn(label, report)
            self.assertTrue(png.startswith(b"\x89PNG"))

    def test_no_photo_or_cjk_font(self):
        with patch.object(visuals, "_font", return_value=None):
            png, report = visuals.card("小画册 Sketches", "Notebook " * 50)
            self.assertIn("中文字体", report)
            self.assertIn("摘要过长", report)
            self.assertIn("山景", report)
            with Image.open(BytesIO(png)) as cover:
                self.assertGreater(len(cover.getcolors(100000)), 20)

    def test_bad_input(self):
        for args in ({"title": ""}, {"title": "Test", "layout": "left"},
                     {"title": "Test", "photo": b"not an image"}):
            with self.assertRaises(ValueError):
                visuals.card(**args)
        with patch.object(visuals, "MAX_BYTES", 32), self.assertRaises(ValueError):
            visuals.card("Test", photo=sample())
        with patch.object(visuals, "MAX_PIXELS", 64), self.assertRaises(ValueError):
            visuals.card("Test", photo=sample())


if __name__ == "__main__":
    unittest.main()
