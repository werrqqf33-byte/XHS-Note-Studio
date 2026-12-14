"""Integration tests with a temporary loopback server and fictional input."""

import http.client
import json
import struct
import threading
import unittest
from pathlib import Path

from studio import Studio


class LocalStudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = Studio()
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join()

    def send(self, path, data=None, **extra):
        conn = http.client.HTTPConnection(self.server.local_host, timeout=5)
        try:
            if data is None:
                conn.request("GET", path, headers=extra)
            else:
                headers = {"Content-Type": "application/json", "Origin": self.server.origin,
                           "X-Studio": self.server.nonce, **extra}
                conn.request("POST", path, json.dumps(data), headers)
            reply = conn.getresponse()
            return reply.status, reply.read()
        finally:
            conn.close()

    def test_only_public_assets_are_served(self):
        self.assertIn(self.server.nonce.encode(), self.send("/")[1])
        self.assertEqual(self.send("/studio.css")[0], 200)
        self.assertEqual(self.send("/studio.js")[0], 200)
        for path in ["/studio.py", "/workspace.json", "/other"]:
            self.assertEqual(self.send(path)[0], 404)

    def test_local_page_required_for_computation(self):
        for headers in [{"Origin": "null"}, {"Host": "unknown.invalid"}, {"X-Studio": ""}]:
            self.assertEqual(self.send("/review", {}, **headers)[0], 403)

    def test_draft_and_compare(self):
        data = {"title": "整理抽屉", "body": "收起用不到的东西。", "topic": "布袋收纳",
                "facts": "按尺寸叠好\n把常用的放在前面"}
        code, body = self.send("/draft", data)
        self.assertEqual(code, 200)
        result = json.loads(body)
        self.assertEqual(len(result["titles"]), 5)
        self.assertNotIn(data["body"], result["body"])
        code, body = self.send("/review", {
            "notes": [{"title": data["title"], "body": data["body"], "likes": 0}],
            "title": result["titles"][0], "body": result["body"],
        })
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)["median_likes"], 0)
        self.assertEqual(json.loads(self.send("/review", {})[1])["count"], 0)

    def test_invalid_input(self):
        for path, data in [("/review", {"notes": ["not a note"]}),
                           ("/draft", {"topic": " "}),
                           ("/draft", {"topic": "画画", "angle": "bad"}),
                           ("/cover", {"title": "测试", "photo": "not an image"})]:
            self.assertEqual(self.send(path, data)[0], 400)

    def test_overlong_draft_is_not_sent_to_editor(self):
        facts = "\n".join(str(i) for i in range(1400))
        self.assertEqual(self.send("/draft", {"topic": "编号", "angle": "guide",
                                               "facts": facts})[0], 400)

    def browser_page(self):
        """Optional browser checks. Never install or download anything during tests."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("Playwright is optional")
        driver = sync_playwright().start()
        self.addCleanup(driver.stop)
        if not Path(driver.chromium.executable_path).is_file():
            self.skipTest("Playwright Chromium is optional")
        browser = driver.chromium.launch()
        self.addCleanup(browser.close)
        page = browser.new_page()
        page.set_default_timeout(5000)
        page.goto(self.server.origin)
        page.on("dialog", lambda dialog: dialog.accept())
        return page

    def test_demo_cover_and_restore(self):
        page = self.browser_page()
        page.fill("#topic", "手绘纸伞")
        page.fill("#title", "留在个人工作区")
        requests = []
        page.on("request", lambda req: requests.append(req.url))
        page.click("#demo")
        page.wait_for_selector("#titles button")
        self.assertEqual(page.locator("#titles button").count(), 5)
        self.assertIn("线夹", page.input_value("#body"))
        page.locator("#titles button").nth(1).click()
        page.click("#to-cover")
        self.assertEqual(page.input_value("#headline"), page.input_value("#title"))
        self.assertTrue(page.is_visible("#illustration"))
        page.select_option("#theme", "night")
        page.select_option("#layout", "bottom")
        with page.expect_download() as pending:
            page.click("#download")
        png = pending.value.path().read_bytes()
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", png[16:24]), (900, 1200))
        self.assertEqual([url for url in requests if url.startswith("http")],
                         [self.server.origin + "/draft"])
        page.click("#demo")
        self.assertEqual(page.input_value("#topic"), "手绘纸伞")
        self.assertEqual(page.input_value("#title"), "留在个人工作区")
        self.assertEqual(page.input_value("#theme"), "dawn")

    def test_cover_title_and_older_backup(self):
        page = self.browser_page()
        page.fill("#title", "第一篇")
        page.click("#to-cover")
        page.fill("#headline", "自定义标题")
        page.click("#cover-back")
        page.fill("#title", "更新标题")
        self.assertEqual(page.input_value("#headline"), "自定义标题")
        page.click("#to-cover")
        page.click("#use-title")
        self.assertEqual(page.input_value("#headline"), "更新标题")
        page.fill("#caption", "长" * 600)
        self.assertIn("截短", page.inner_text("#detail"))
        with page.expect_download() as pending:
            page.click("#save")
        data = json.loads(pending.value.path().read_bytes())
        del data["fields"]["theme"]
        page.select_option("#theme", "pine")
        page.set_input_files("#restore", {
            "name": "sample.json", "mimeType": "application/json",
            "buffer": json.dumps(data).encode(),
        })
        page.wait_for_selector("#write")
        self.assertEqual(page.input_value("#theme"), "dawn")
        self.assertEqual(page.input_value("#headline"), "更新标题")

    def test_static_preview_without_server_requests(self):
        page = self.browser_page()
        requests = []
        page.on("request", lambda req: requests.append(req.url))
        page.goto(Path(__file__).resolve().with_name("index.html").as_uri())
        self.assertTrue(page.is_visible("#offline"))
        for action in ("#draft", "#review", "#photo", "#stats"):
            self.assertTrue(page.is_disabled(action))
        page.click("#demo")
        inputs = {
            name: page.input_value("#" + selector)
            for name, selector in [
                ("title", "source-title"), ("body", "source-body"),
                ("topic", "topic"), ("facts", "facts"),
            ]
        }
        draft = json.loads(self.send("/draft", inputs)[1])
        self.assertEqual(page.input_value("#body"), draft["body"])
        self.assertEqual(page.locator("#titles button").all_text_contents(), draft["titles"])
        page.fill("#title", "静态样稿")
        page.click("#to-cover")
        self.assertEqual(page.input_value("#headline"), "静态样稿")
        self.assertTrue(page.is_visible("#illustration"))
        self.assertEqual([url for url in requests if url.startswith("http")], [])


if __name__ == "__main__":
    unittest.main()
