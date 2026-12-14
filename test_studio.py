"""Integration tests with a temporary loopback server and fictional input."""

import http.client
import json
import threading
import unittest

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


if __name__ == "__main__":
    unittest.main()
