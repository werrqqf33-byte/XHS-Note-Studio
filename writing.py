"""Offline note drafting. Reference text supplies structure, never product facts."""

import re
from difflib import SequenceMatcher
from unicodedata import normalize


ANGLES = {"guide": "分点说明", "story": "按顺序叙述", "compare": "同一维度对照"}
TAG = re.compile(r"#[^#\s]+")
BULLET = re.compile(r"^(?:[•·*-]\s+|\d{1,2}[、)）]|\d{1,2}\.\s+|[①-⑳])\s*")
QUESTION = re.compile(r"[?？]|怎么|为何|为什么|如何|哪[个款里种些]|吗[。！]?$")
COMPARE = re.compile(r"对比|区别|相比|怎么选|还是|对照|横评|二选一|\bvs\b", re.I)
STORY = re.compile(r"起初|一开始|那天|昨天|后来|当时|第一次|原来|最后才|从前")
PRIVATE = re.compile(r"@|://|www\.|(?:\d[ -]?){10}\d|联系方式|手机号|收件地址|微信号", re.I)
CLAUSE = re.compile(r"[。！？!?；;\n，,]+")

# Adapted from the original grounding checks. A match only flags a sentence
# for review. Even a verbatim match in the author's notes is not proof.
FIRST_PERSON = re.compile(
    r"最近在用|最近试了|亲测|实测|亲身|回购|亲自|"
    r"我(?:在用|试下来|实际使用|上嘴|用了|用过|觉得|发现|涂了|买了|试过)|我的(?:使用|嘴唇|唇部)"
)
FACT_MARKERS = {
    "价格": r"[¥￥]|\d{1,9}(?:\.\d{1,6})?\s{0,4}(?:元|块)|[一二三四五六七八九十百千万]{1,12}元|"
          r"(?:预算|价(?:格)?)[^，。]{0,8}(?:\d|[一二三四五六七八九十百千万])",
    "时长或参数": r"\d{1,9}(?:\.\d{1,6})?\s{0,4}(?:小时|分钟|秒|天|周|个月|毫升|升|厘米|毫米|公斤|克|"
               r"号|倍|度|km|cm|mm|ml|kg|g|%|％)|\d{1,9}\s{0,4}(?:到|至|[-—~])\s{0,4}\d+",
    "质地": r"哑光|镜面|丝绒|柔雾|滋润|水润|轻薄|拔干|质地",
    "颜色或适用性": r"显白|显黑|提气色|暖调色|冷调色|命中率|适合|不挑肤色",
    "效果": r"持久|持妆|掉色|遮盖|功效|薄涂|厚涂|上嘴|加深|更柔和|改善|提升|缓解",
    "成分或规格": r"成分|配方|官方卖点|参数|规格|材质",
}
MARKERS = {label: re.compile(pattern, re.I) for label, pattern in FACT_MARKERS.items()}
HYPE = re.compile(r"封神|天花板|闭眼冲|绝绝子|史上最强|100\s*[%％]|必买|全网第一|保证有效|根治")


def _validate(**fields: str) -> None:
    for name, limit in (("title", 300), ("body", 30000), ("topic", 120), ("facts", 6000)):
        value = fields.get(name, "")
        if not isinstance(value, str) or len(value) > limit:
            label = {"title": "标题", "body": "正文", "topic": "主题", "facts": "要点"}[name]
            raise ValueError(f"{label}应为不超过 {limit} 字的文本。")


def _normalized(text: str) -> str:
    return re.sub(r"[\W_]+", "", normalize("NFKC", text).casefold())


def _terms(text: str) -> set[str]:
    """Character pairs and triples from the original topic ranking service."""
    text = re.sub(r"\s+", "", text.lower())
    terms = set(re.findall(r"[a-z0-9]{2,}|[\u4e00-\u9fff]{2,4}", text))
    for n in (2, 3):
        terms.update(text[i:i + n] for i in range(len(text) - n + 1))
    return terms


def _titles(topic: str, reference: str, angle: str, count: int) -> list[str]:
    subject = topic if len(topic) <= 20 else topic[:19] + "…"
    if angle == "compare":
        options = ["怎么选？", "，差别在哪？", "的对照笔记", "，先比这几个细节", "，换个角度看"]
    elif angle == "story":
        options = ["的一页手记", "，从细节说起", "，后来呢？", "的几个片段", "，值得记下的事"]
    else:
        options = ["，从哪儿开始？", "的实用清单", "，这几点先记下", "，先看细节", "的简明指南"]
    if count >= 2:
        options.append(f"的 {count} 个要点")
    options.extend(["，聊点具体的", "，从这里说起"])
    ref = _normalized(reference)
    topic_terms = _terms(subject)

    def score(candidate: str) -> float:
        words = _terms(candidate)
        fit = len(words & topic_terms) / max(1, len(words | topic_terms))
        originality = 1 - SequenceMatcher(None, _normalized(candidate), ref).ratio()
        return 0.20 * originality + 0.15 * fit

    candidates = [subject + suffix for suffix in options if _normalized(subject + suffix) != ref]
    return sorted(candidates, key=score, reverse=True)[:5]


def _structure(title: str, text: str, angle: str) -> tuple[list[str], bool, bool]:
    """Only return labels and counts, never quotations from the reference."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return [f"没有参考正文，按{ANGLES[angle]}起草。"], False, False
    first = re.split(r"(?<=[。！？!?])", lines[0], 1)[0]
    ask = bool(QUESTION.search(first))
    last = re.split(r"(?<=[。！？!?])", lines[-1].rstrip("。！？!?"))[-1]
    close = bool(QUESTION.search(last) or lines[-1].endswith(("?", "？")))
    heading = "提问" if QUESTION.search(title) else "直述" if title.strip() else "未提供"
    lead = "从问题切入" if ask else "从场景切入" if STORY.search(first) else "开门见山"
    cadence = "短句为主" if sum(map(len, lines)) / len(lines) <= 32 else "展开细节"
    return [
        f"标题 · {heading}",
        f"开头 · {lead}",
        f"正文 · {len(lines)} 个非空行，{cadence}，建议{ANGLES[angle]}",
        "结尾 · 留一个问题" if close else "结尾 · 用具体细节收住",
    ], ask, close


def check(title: str, body: str, facts: str) -> list[str]:
    """Flag unsupported claims and risky wording without echoing private input."""
    _validate(title=title, body=body, facts=facts)
    text = title + "\n" + body
    warnings = []
    if PRIVATE.search(text):
        warnings.append("草稿疑似含联系方式或链接，分享前请检查并移除隐私信息。")
    if HYPE.search(text):
        warnings.append("发现夸张或绝对化措辞，请改为可以核实的具体描述。")
    if "【" in text:
        warnings.append("草稿里还有待填写的内容，请补充或删掉括号中的提示。")
    supplied = {_normalized(BULLET.sub("", clause.strip())) for clause in CLAUSE.split(facts)}
    missing = set()
    for sentence in CLAUSE.split(text):
        claim = _normalized(BULLET.sub("", sentence.strip()))
        if not claim or claim in supplied:
            continue
        if FIRST_PERSON.search(sentence):
            missing.add("亲身体验")
        missing.update(label for label, pattern in MARKERS.items() if pattern.search(sentence))
    if missing:
        warnings.append("请核对要点中未能直接匹配的" + "、".join(sorted(missing)) + "。")
    return warnings


def _draft(topic: str, facts: list[str], angle: str, ask: bool, close: bool) -> str:
    openings = {
        "guide": (f"{topic}，从哪儿开始？", f"关于{topic}，先从细节说起。"),
        "story": (f"说起{topic}，先从哪里讲？", f"说起{topic}，从这件事讲起。"),
        "compare": (f"{topic}，差别到底在哪儿？", f"聊到{topic}，把细节放在一起看更清楚。"),
    }
    paragraphs = [openings[angle][0 if ask else 1]]
    if not facts:
        facts = {
            "guide": ["【补充具体场景】", "【写下可执行的做法】"],
            "story": ["【写下事情的起因】", "【补充真实经过和结果】"],
            "compare": ["【第一项的具体表现】", "【第二项在相同条件下的表现】"],
        }[angle]
    elif angle == "compare" and len(facts) == 1:
        facts = facts + ["【补充同一维度的另一项表现】"]
    for index, fact in enumerate(facts, 1):
        prefix = f"{index:02d}、" if angle == "guide" and len(facts) > 1 else ""
        suffix = "" if fact.endswith(tuple("。！？!?…】”」.")) else "。"
        paragraphs.append(prefix + fact + suffix)
    if close:
        paragraphs.append({
            "guide": "你最想多了解哪一步？",
            "story": "换成你，会怎么做？",
            "compare": "如果只能选一个，你最看重哪一点？",
        }[angle])
    return "\n\n".join(paragraphs)


def compose(title: str, body: str, topic: str, facts: str, angle: str = "auto") -> dict:
    """Create a local draft and a separate prompt containing no raw user text."""
    _validate(title=title, body=body, topic=topic, facts=facts)
    if angle not in ("auto", *ANGLES):
        raise ValueError("请选择自动、指南、故事或对比。")
    warnings = []
    reference = TAG.sub("", body).strip()
    if body.strip() and not reference:
        warnings.append("参考笔记只有话题标签，请补充正文再分析结构。")
    if angle == "auto":
        signals = title + "\n" + reference if reference else topic + "\n" + facts
        if COMPARE.search(signals):
            angle = "compare"
        elif STORY.search(signals) and not any(BULLET.match(s.strip()) for s in reference.splitlines()):
            angle = "story"
        else:
            angle = "guide"
    outline, ask, close = _structure(title, reference, angle)
    ref = _normalized(title + "\n" + reference)
    sentences = {_normalized(s) for s in re.split(r"[。！？!?；;\n]+", reference)}
    def repeated(value: str) -> bool:
        normalized = _normalized(value)
        if not normalized:
            return False
        if len(normalized) >= 4 and normalized in sentences:
            return True
        if len(normalized) >= 8 and normalized in ref:
            return True
        return any(len(part) >= 8 and part in normalized for part in sentences)

    subject = " ".join(topic.split()).rstrip("。？！?!，,")
    if not subject or PRIVATE.search(subject) or repeated(subject) or _normalized(subject) == _normalized(title):
        subject = "【自己的主题】"
        warnings.append("请填入自己的主题，避免使用原标题、联系方式或链接。")
    points = []
    for line in facts.splitlines():
        value = BULLET.sub("", line.strip()).strip()
        if not value or value in points:
            continue
        if PRIVATE.search(value):
            warnings.append("已跳过疑似含联系方式或链接的要点。")
            continue
        if repeated(value):
            warnings.append("已跳过与参考原句相同的要点，请用自己的资料重新表述。")
            continue
        points.append(value)
    titles = _titles(subject, title, angle, len(points))
    draft = _draft(subject, points, angle, ask, close)
    warnings.extend(check(titles[0], draft, facts))
    # The hand-off is intentionally a template. Free-form input may contain
    # confidential details even when it has no recognizable contact fields.
    prompt = "\n".join([
        "使用前请先核查隐私，只填可公开的资料。",
        "请写一篇自然、具体的中文原创笔记，另给出五个不同角度的标题。",
        f"按{ANGLES[angle]}组织，" + ("先问一个具体问题。" if ask else "开头直接切入主题。"),
        "结尾留一个具体问题。" if close else "用一个细节自然收尾。",
        "主题【自行填写】",
        f"已核实要点【自行填写，计划 {len(points)} 条】" if points else "已核实要点【自行填写】",
        "只使用这些要点，不编造经历、价格或效果。缺少依据时请提问，不要自行补全。",
    ])
    return {"outline": outline, "titles": titles, "body": draft, "prompt": prompt,
            "warnings": list(dict.fromkeys(warnings))}
