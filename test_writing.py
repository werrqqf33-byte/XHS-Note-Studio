"""Only fictional examples are used in these offline tests."""

import unittest

from writing import check, compose


class WritingTests(unittest.TestCase):
    def test_structure_is_reused_without_copying(self):
        source = "窗台种什么？\n午后有一方暖阳。\n你会种薄荷吗？ #盆栽"
        result = compose("窗台日记", source, "书桌收纳", "纸胶带挂在侧面\n便签放入抽屉")
        self.assertIn("问题切入", " ".join(result["outline"]))
        self.assertTrue(result["body"].endswith("？"))
        self.assertEqual(len(set(result["titles"])), 5)
        self.assertIn("纸胶带挂在侧面", result["body"])
        for fragment in ("暖阳", "薄荷", "盆栽", "窗台"):
            self.assertNotIn(fragment, str(result))
        self.assertEqual(result["warnings"], [])

    def test_angle_and_missing_evidence(self):
        result = compose("", "两种笔有什么区别？", "笔尖粗细", "甲款为 0.5 毫米")
        self.assertIn("对照", " ".join(result["outline"]))
        self.assertIn("【补充", result["body"])
        self.assertTrue(result["warnings"])
        story = compose("", "", "周末画画", "先铺报纸\n再调颜色", "story")
        self.assertLess(story["body"].index("铺报纸"), story["body"].index("调颜色"))
        self.assertNotIn("我", story["body"])
        blank = compose("", "#虚构 #话题", "", "")
        self.assertIn("【", blank["body"])
        self.assertTrue(any("标签" in w for w in blank["warnings"]))

    def test_copied_facts_and_heading_are_replaced(self):
        quote = "午后阳光只落在画架右边"
        result = compose("一张风景画", quote + "。", "一张风景画！", "转述 " + quote)
        self.assertNotIn(quote, str(result))
        self.assertNotIn("风景画", str(result))
        self.assertTrue(any("原句" in w for w in result["warnings"]))

    def test_prompt_does_not_forward_input(self):
        result = compose("青色窗框", "一盏橙色台灯", "夜间写字", "一张白纸\n收件地址请保密")
        for fragment in ("青色", "橙色", "夜间", "白纸", "收件地址"):
            self.assertNotIn(fragment, result["prompt"])
        self.assertIn("隐私", result["prompt"])
        self.assertNotIn("请保密", result["body"])
        self.assertIn("白纸", result["body"])

    def test_recheck_edited_claims(self):
        facts = "单价 19 元\n计时 10 分钟"
        self.assertFalse(check("", "01、单价 19 元。\n02、计时 10 分钟。", facts))
        warnings = " ".join(check("必买", "9 元，我实测持久 6 小时。", facts))
        for label in ("价格", "亲身体验", "时长", "夸张"):
            self.assertIn(label, warnings)
        self.assertTrue(check("", "显白", "不显白"))

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            compose("", "", "", "", "unknown")
        with self.assertRaises(ValueError):
            compose("", "", "长" * 121, "")
        with self.assertRaises(ValueError):
            check("", "长" * 30001, "")


if __name__ == "__main__":
    unittest.main()
