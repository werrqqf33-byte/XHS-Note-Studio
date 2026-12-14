"""笔记统计、互动排名和草稿检查。仅处理传入的数据，无需第三方库。"""

import math
import re
import statistics
from bisect import bisect_left, bisect_right
from collections import Counter
from difflib import SequenceMatcher


MAX_NOTES = 50
MAX_TITLE = 300
MAX_BODY = 12_000
MAX_TOTAL_BODY = 120_000
WEIGHTS = {"likes": 0.4, "saves": 0.4, "comments": 0.2}
LABELS = {"likes": "点赞", "saves": "收藏", "comments": "评论"}
STOPWORDS = set("一个 这个 那个 我们 你们 真的 可以 就是 还是 因为 所以 今天 分享 小红书".split())
COMMON_WORDS = STOPWORDS | set("推荐 大家 如何 方法 干货 必看".split())
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")


def _text(value, limit, label):
    if value is None:
        return ""
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"{label}须为文本，最多 {limit} 字")
    return value.strip()


def _references(notes):
    if not isinstance(notes, list) or len(notes) > MAX_NOTES:
        raise ValueError(f"请提供最多 {MAX_NOTES} 篇参考笔记的列表")
    rows, total = [], 0
    for index, item in enumerate(notes, 1):
        if not isinstance(item, dict):
            raise ValueError(f"第 {index} 篇参考笔记格式有误")
        row = {
            "title": _text(item.get("title"), MAX_TITLE, f"第 {index} 篇标题"),
            "body": _text(item.get("body"), MAX_BODY, f"第 {index} 篇正文"),
        }
        total += len(row["body"])
        if total > MAX_TOTAL_BODY:
            raise ValueError(f"参考正文合计最多 {MAX_TOTAL_BODY} 字")
        for field, label in LABELS.items():
            n = item.get(field)
            if n is None or n == "":
                row[field] = None
            elif type(n) is int and 0 <= n <= 2**53 - 1:
                row[field] = n
            else:
                raise ValueError(f"第 {index} 篇{label}数须为非负安全整数或留空")
        rows.append(row)
    return rows


def _distribution(values):
    """分位数用相邻值线性插值，缺失数据不参与统计。"""
    clean = sorted(v for v in values if v is not None)
    if not clean:
        return dict(count=0, mean=None, median=None, p75=None, p90=None, min=None, max=None)

    def quantile(fraction):
        pos = (len(clean) - 1) * fraction
        low, high = math.floor(pos), math.ceil(pos)
        return round(clean[low] + (clean[high] - clean[low]) * (pos - low), 2)

    return dict(count=len(clean), mean=round(statistics.fmean(clean), 2),
                median=quantile(0.5), p75=quantile(0.75), p90=quantile(0.9),
                min=clean[0], max=clean[-1])


def _grams(text, size):
    return (text[i:i + size] for i in range(len(text) - size + 1))


def _keywords(text):
    counts = Counter(re.findall(r"#[^#\s，。！？]{2,20}", text))
    counts.update(re.findall(r"[a-z]{3,}", text.lower()))
    filler = re.compile(r"[的是了和也在有就都很]+")
    for segment in re.findall(r"[\u4e00-\u9fff]{2,}", text):
        for size in (2, 3, 4):
            counts.update(word for word in _grams(segment, size)
                          if word not in STOPWORDS and not filler.fullmatch(word))
    # 同频时优先展示更完整的词组，减少相邻字片段占据整个列表。
    common = sorted(counts.most_common(150), key=lambda item: (-item[1], -len(item[0])))
    selected = []
    for word, _ in common:
        if not any(word in other for other in selected):
            selected.append(word)
        if len(selected) == 20:
            break
    return selected


def _statistics(notes):
    titles = [n["title"] for n in notes if n["title"]]
    bodies = [n["body"] for n in notes if n["body"]]
    text = "\n".join(titles + bodies)

    def ratio(pattern):
        if not titles:
            return None
        return round(sum(bool(re.search(pattern, t)) for t in titles) / len(titles), 4)

    return {
        "title_length": _distribution(map(len, titles)),
        "body_length": _distribution(map(len, bodies)),
        "paragraph_count": _distribution(
            sum(bool(line.strip()) for line in b.splitlines()) for b in bodies
        ),
        "title_feature_ratios": {
            "number": ratio(r"\d"), "question": ratio(r"[?？]"),
            "exclamation": ratio(r"[!！]"), "emoji": ratio(EMOJI),
        },
        "emoji_count": len(EMOJI.findall(text)),
        "keywords": _keywords(text),
        **{key: _distribution(n[key] for n in notes) for key in WEIGHTS},
    }


def _rank(notes):
    """同值取中位排名。每篇按实际填报指标重新分配权重。"""
    samples = {k: sorted(n[k] for n in notes if n[k] is not None) for k in WEIGHTS}
    ranking = []
    for index, note in enumerate(notes):
        ranks = {}
        for key, values in samples.items():
            n = note[key]
            if n is not None:
                mid = (bisect_left(values, n) + bisect_right(values, n)) / 2
                ranks[key] = round(100 * mid / len(values), 2)
        weight = sum(WEIGHTS[k] for k in ranks)
        score = None
        if weight:
            score = round(sum(v * WEIGHTS[k] for k, v in ranks.items()) / weight, 2)
        reasons = [f"{LABELS[k]}达到样本 P{90 if v >= 90 else 75}"
                   for k, v in ranks.items() if v >= 75]
        if not ranks:
            reasons.append("缺少互动数据")
        elif all(len(samples[k]) == 1 for k in ranks):
            reasons.append("仅一条有效记录，暂取中位分")
        elif not reasons:
            reasons.append("各项互动均低于样本 P75")
        ranking.append(dict(index=index, score=score, reason="，".join(reasons), ranks=ranks))
    return sorted(ranking, key=lambda r: -(r["score"] if r["score"] is not None else -1))


def _normalize(text):
    return re.sub(r"[^\w\u4e00-\u9fff]", "", text.lower())


def _terms(text):
    tokens = re.findall(r"[a-z0-9]{2,}|[\u4e00-\u9fff]{2,}", text)
    counts = Counter(t for t in tokens if t not in COMMON_WORDS)
    counts.update(g for g in _grams(text, 3) if g not in COMMON_WORDS)
    return counts


def _cosine(a, b):
    norm = math.sqrt(sum(v * v for v in a.values()) * sum(v * v for v in b.values()))
    return 100 * sum(a[k] * v for k, v in b.items()) / norm if norm else 0.0


def _substring_index(text):
    """草稿的后缀自动机。一次建表，多篇比对，避免逐字两两比较。"""
    edges, link, length = [{}], [-1], [0]
    last = 0
    for char in text:
        current = len(edges)
        edges.append({})
        length.append(length[last] + 1)
        link.append(0)
        p = last
        while p >= 0 and char not in edges[p]:
            edges[p][char] = current
            p = link[p]
        if p >= 0:
            q = edges[p][char]
            if length[p] + 1 == length[q]:
                link[current] = q
            else:
                clone = len(edges)
                edges.append(edges[q].copy())
                length.append(length[p] + 1)
                link.append(link[q])
                while p >= 0 and edges[p].get(char) == q:
                    edges[p][char] = clone
                    p = link[p]
                link[q] = link[current] = clone
        last = current

    def longest(other):
        state = size = best = end = 0
        for i, char in enumerate(other):
            while state and char not in edges[state]:
                state = link[state]
                size = length[state]
            if char in edges[state]:
                state = edges[state][char]
                size += 1
                if size > best:
                    best, end = size, i + 1
            else:
                size = 0
        return other[end - best:end]

    return longest


def _compare(notes, title, body):
    title, body = _normalize(title), _normalize(body)
    if not notes or not (title or body):
        return None, [], None
    longest = _substring_index(body)
    grams, terms = set(_grams(body, 4)), _terms(body)
    best, matches, closest = None, [], None
    for i, note in enumerate(notes):
        t, b = _normalize(note["title"]), _normalize(note["body"])
        if not ((title and t) or (body and b)):
            continue
        title_score = SequenceMatcher(None, title, t).ratio() * 100 if title and t else 0
        phrase = longest(b) if body and b else ""
        phrase_score = 100 * len(phrase) / max(12, min(len(body), len(b)))
        other = set(_grams(b, 4))
        jaccard = 100 * len(grams & other) / len(grams | other) if grams and other else 0
        combined = 0.72 * jaccard + 0.28 * _cosine(terms, _terms(b))
        if body and body == b:
            combined = 100.0
        score = round(max(0.72 * title_score, 0.95 * phrase_score, combined), 2)
        if best is None or score > best:
            best, closest = score, i
            matches = [phrase[:80]] if len(phrase) >= 8 else []
            if title and t == title:
                matches.append(title[:80])
    return best, matches, closest


TUTORIAL_TERMS = (
    "维度一", "维度二", "维度三", "维度四", "第一点", "第二点", "第三点", "首先", "其次",
    "再次", "最后", "总的来说", "综上所述", "总结一下", "今天给大家分享", "下面从几个方面",
    "从以下几个方面", "建议大家", "值得注意的是", "需要注意的是", "不难发现",
)
TEMPLATE_ENDINGS = (
    "希望对你有帮助", "希望以上内容", "以上就是", "总结一下", "大家可以根据自己的需求选择",
    "下次购买时可以参考", "下次买", "收藏这份指南", "收藏起来", "总的来说", "综上所述",
)
SPECIFIC_MARKERS = (
    "通勤", "周末", "在家", "出门", "下雨", "预算", "实测", "对比", "但", "更像", "容易",
    "场景", "适合", "重量", "材质", "时间", "成本", "缺点", "优点", "室内", "户外",
)


def _style(body):
    """基于写作习惯的启发式提示，不能判断文本作者或真伪。"""
    if not _normalize(body):
        return None, []
    score, tips = 82, []
    tutorial = sum(body.count(term) for term in TUTORIAL_TERMS)
    if tutorial:
        score -= min(36, tutorial * 7)
        tips.append("检查教程式过渡词，试试直接写观点或观察。")
    headings = re.findall(r"(?m)^[ \t]*(?:维度[一二三四五六七八九十]|第[一二三四五六七八九十]+[点步]?)[：:]", body)
    if headings:
        score -= min(28, len(headings) * 9)
        tips.append("可以用具体问题替代编号小标题。")
    paragraphs = [re.sub(r"\s+", "", p) for p in body.splitlines() if p.strip()]
    sentences = [re.sub(r"\s+", "", s) for s in re.split(r"[。！？!?；;\n]+", body) if s.strip()]

    def variation(parts):
        sizes = list(map(len, parts))
        return statistics.pstdev(sizes) / statistics.fmean(sizes)

    if len(paragraphs) >= 3 and variation(paragraphs) < 0.16:
        score -= 12
        tips.append("各段长度很接近，试着让重点段落多一些细节。")
    if len(sentences) >= 4:
        cv = variation(sentences)
        if cv < 0.28:
            score -= 10
            tips.append("句子节奏接近，可以把关键判断独立成短句。")
        elif cv > 0.48:
            score += 5
    endings = sum(term in body[-140:] for term in TEMPLATE_ENDINGS)
    if endings:
        score -= min(24, endings * 10)
        tips.append("试着用具体判断或问题收尾。")
    if sum(bool(re.match(r"^(?:先说|再说|接着|然后|场景|预算).{0,10}[。？?!！]", p))
           for p in paragraphs[1:]) >= 3:
        score -= 14
        tips.append("把相关的标准放进同一个对比场景。")
    starts = Counter()
    for sentence in sentences:
        m = re.match(r"[\W_\d]*(适合|建议|如果.{0,6}(?:就|可以)|可以选择|对于.{0,8}来说)", sentence)
        if m:
            starts[m[1]] += 1
    repeated = sum(n - 1 for n in starts.values())
    if repeated >= 2:
        score -= min(18, repeated * 5)
        tips.append("有多句开头相同，可以将重复建议合并。")
    specifics = sum(term in body for term in SPECIFIC_MARKERS)
    specifics += min(3, len(re.findall(r"(?<!\d)\d+(?:\.\d+)?(?:元|支|次|%|个|种|分钟|克|天)", body)))
    if specifics >= 5:
        score += 11
    elif specifics >= 3:
        score += 6
    else:
        score -= 8
        tips.append("补充有依据的使用场景、差异或选择标准。")
    if any(t in body for t in ("我用了", "我亲自试", "我朋友买", "亲测", "用了三个月")):
        score -= 25
        tips.append("请核对文中第一手体验是否属实，并只保留能确认的细节。")
    return max(0, min(100, score)), tips


def analyze(notes: list[dict], title: str = "", body: str = "") -> dict:
    """notes 为参考笔记列表。缺失指标不计零，结果索引从零开始。

    排名按点赞、收藏、评论的样本百分位加权。相似度取最接近的一篇，
    综合标题、连续重合片段、四字片段交并比和词频余弦，不提供原创性保证。
    """
    refs = _references(notes)
    title = _text(title, MAX_TITLE, "草稿标题")
    body = _text(body, MAX_BODY, "草稿正文")
    stats = _statistics(refs)
    similarity, matches, closest = _compare(refs, title, body)
    style, tips = _style(body)
    risk = None
    if similarity is not None:
        risk = "HIGH" if similarity >= 60 else "MEDIUM" if similarity >= 30 else "LOW"
        if similarity >= 30:
            tips.insert(0, f"请核对与第 {closest + 1} 篇参考的重合部分，用自己的事实和表达重写。")
    return {
        "count": len(refs), "avg_length": stats["body_length"]["mean"],
        "median_likes": stats["likes"]["median"], "keywords": stats["keywords"],
        "ranking": _rank(refs), "stats": stats,
        "similarity": similarity, "matches": matches, "closest_index": closest,
        "risk": risk, "style": style, "tips": tips,
    }
