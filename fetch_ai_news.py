#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Collect AI news from public RSS/arXiv feeds and write a brief in ai-daily-brief format.

Runs with Python standard library only, so it works unchanged on GitHub Actions.
Every item keeps its original source link and parseable publication time; items whose
publication time cannot be confirmed are dropped (no fabrication).
"""
import argparse
import concurrent.futures
import datetime as dt
import email.utils
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.abspath(__file__))
TZ = dt.timezone(dt.timedelta(hours=8))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

SOURCES = [
    ("量子位", "https://www.qbitai.com/feed", "zh"),
    ("IT之家", "https://www.ithome.com/rss/", "zh"),
    ("开源中国", "https://www.oschina.net/news/rss", "zh"),
    ("爱范儿", "https://www.ifanr.com/feed", "zh"),
    ("新浪科技", "https://rss.sina.com.cn/tech/rollnews.xml", "zh"),
    ("The Verge AI", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "en"),
    ("CNBC Tech", "https://www.cnbc.com/id/19854910/device/rss/rss.html", "en"),
    ("MIT Technology Review", "https://www.technologyreview.com/feed/", "en"),
    ("Wired AI", "https://www.wired.com/feed/tag/ai/latest/rss", "en"),
    ("Hugging Face Blog", "https://huggingface.co/blog/feed.xml", "en"),
    ("OpenAI News", "https://openai.com/news/rss.xml", "en"),
    ("Google AI Blog", "https://blog.google/technology/ai/rss/", "en"),
    ("NVIDIA Blog", "https://blogs.nvidia.com/feed/", "en"),
]

ARXIV_URL = (
    "https://export.arxiv.org/api/query"
    "?search_query=cat:cs.AI+OR+cat:cs.CL+OR+cat:cs.LG"
    "&sortBy=submittedDate&sortOrder=descending&max_results=40"
)

CATEGORIES = ["一、AI 技术突破与研究进展", "二、行业动态与重大新闻",
              "三、企业与机构产品发布更新", "四、AI 政策法规变化", "五、学术前沿论文摘要"]
SHORT_TAGS = ["技术突破", "行业动态", "产品发布", "政策法规", "学术前沿"]

AI_RE = re.compile(
    r"AI|人工智能|大模型|模型|智能体|大语言|生成式|机器学习|深度学习|神经网络|"
    r"算力|推理|训练|芯片|具身|机器人|开源模型|算法|提示词|多模态|"
    r"agent|LLM|GPT|Claude|Gemini|Grok|OpenAI|Anthropic|DeepSeek|NVIDIA|"
    r"transformer|diffusion|benchmark|fine[- ]?tun|inference|token|"
    r"artificial intelligence|machine learning|foundation model|copilot", re.I
)
NOISE_RE = re.compile(r"马拉松|车钥匙|试驾|车展|房价|彩票|星座|天气|早报｜|欢迎关注|微信号", re.I)

POLICY_RE = re.compile(
    r"政策|法规|监管|合规|法案|条例|办法|网信办|工信部|发改委|国务院|"
    r"法院|判决|裁决|诉讼|禁令|处罚|起诉|行政令|标准|安全评估|备案|"
    r"regulation|policy|lawsuit|ruling|ban|compliance|act\b|legislat|court|fine[d]?\b", re.I
)
PAPER_RE = re.compile(r"arxiv|论文|预印本|paper|research paper|accepted at|NeurIPS|ICML|ICLR|ACL\b", re.I)
PRODUCT_RE = re.compile(
    r"发布|推出|上线|开源|新版|新版本|正式版|亮相|开放|API|sdk|app|"
    r"launch|release|unveil|announce|introduc|open[- ]source|available|ship", re.I
)
BREAKTHROUGH_RE = re.compile(
    r"突破|性能|效率|架构|提速|降低|提升|刷新|首创|新研究|研究表明|技术|方法|"
    r"breakthrough|outperform|state[- ]of[- ]the[- ]art|faster|reduce|improve|new method|study", re.I
)
INDUSTRY_RE = re.compile(
    r"融资|投资|收购|并购|估值|营收|财报|合作|裁员|高管|市场|份额|"
    r"funding|raises|invest|acquire|acquisition|valuation|revenue|partnership|layoff|CEO", re.I
)
AUTHORITY_RE = re.compile(r"[\u4e00-\u9fa5]{2,}(部|局|委|办|院|会|署)")

TRANS_CACHE = os.path.join(ROOT, ".news-translations.json")


def get(url, timeout=18, retries=2, ua=UA):
    last = None
    for _ in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Language": "zh-CN,en;q=0.9"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            last = e
    raise last


def clean(s):
    s = re.sub(r"<script\b.*?</script>|<style\b.*?</style>", " ", s or "", flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", html.unescape(s))
    return re.sub(r"\s+", " ", s).strip()


def parse_time(raw):
    if not raw:
        return None
    try:
        d = email.utils.parsedate_to_datetime(raw)
    except Exception:
        try:
            d = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except Exception:
            return None
    if d is None:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone(TZ)


def parse_feed(name, url, lang):
    out = []
    try:
        raw = get(url)
        root = ET.fromstring(raw)
    except Exception as e:
        print("WARN: feed %s failed: %s" % (name, str(e)[:100]))
        return out
    ns = {
        "content": "http://purl.org/rss/1.0/modules/content/",
        "dc": "http://purl.org/dc/elements/1.1/",
        "atom": "http://www.w3.org/2005/Atom",
    }
    nodes = root.findall(".//item") or root.findall(".//atom:entry", ns)
    for it in nodes:
        def val(*paths):
            for p in paths:
                el = it.find(p, ns)
                if el is not None and el.text and el.text.strip():
                    return el.text.strip()
            return ""
        title = clean(val("title", "atom:title"))
        link = val("link", "atom:link")
        if not link:
            le = it.find("atom:link", ns)
            if le is not None:
                link = (le.attrib.get("href") or "").strip()
        pub = val("pubDate", "dc:date", "atom:published", "atom:updated")
        desc = clean(val("description", "content:encoded", "atom:summary", "atom:content"))
        d = parse_time(pub)
        if not title or not link.startswith("http") or not d:
            continue  # publication time must be verifiable
        out.append({"title": title, "url": link, "time": d, "desc": desc,
                    "source": name, "lang": lang, "cat": ""})
    return out


def fetch_arxiv():
    out = []
    try:
        raw = get(ARXIV_URL, timeout=25)
        root = ET.fromstring(raw)
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for e in root.findall("a:entry", ns):
            title = clean(e.findtext("a:title", "", ns))
            link = (e.findtext("a:id", "", ns) or "").strip().replace("http://arxiv.org/", "https://arxiv.org/")
            pub = (e.findtext("a:published", "", ns) or "").strip()
            summary = clean(e.findtext("a:summary", "", ns))
            d = parse_time(pub)
            if title and link.startswith("https://arxiv.org/") and d:
                out.append({"title": title, "url": link, "time": d, "desc": summary,
                            "source": "arXiv", "lang": "en", "cat": "arxiv"})
        print("OK: arXiv -> %d entries" % len(out))
    except Exception as e:
        print("WARN: arXiv failed: %s" % str(e)[:100])
    return out


def fetch_article_text(url, limit=700):
    try:
        page = get(url, timeout=12, retries=1)
        paras = re.findall(r"<p[^>]*>(.*?)</p>", page, re.S | re.I)
        chunks = []
        for p in paras:
            t = clean(p)
            if len(t) < 30 or re.search(r"相关阅读|版权声明|责任编辑|扫码|广告|公众号|凹非寺|QbitAI|欢迎关注", t):
                continue
            chunks.append(t)
            if sum(len(x) for x in chunks) >= limit:
                break
        return " ".join(chunks)[:limit]
    except Exception:
        return ""


def load_cache():
    if os.path.exists(TRANS_CACHE):
        try:
            with open(TRANS_CACHE, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def translate(text, cache):
    """Translate English to Chinese with MyMemory; fall back to Google gtx; keep original on failure."""
    if not text or not re.search(r"[A-Za-z]{3}", text):
        return text
    key = hashlib.md5(text.encode("utf-8")).hexdigest()
    if key in cache:
        return cache[key]
    chunk = text[:450]
    urls = [
        "https://api.mymemory.translated.net/get?q=" + urllib.parse.quote(chunk) + "&langpair=en|zh-CN",
        "https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=zh-CN&dt=t&q=" + urllib.parse.quote(chunk),
    ]
    for u in urls:
        try:
            raw = get(u, timeout=10, retries=1)
            d = json.loads(raw)
            if "mymemory" in u:
                if d.get("quotaFinished"):
                    return text
                out = ((d.get("responseData") or {}).get("translatedText") or "").strip()
                if d.get("responseStatus") == 200 and out and "MYMEMORY WARNING" not in out.upper():
                    cache[key] = out
                    return out
            else:
                out = "".join(seg[0] for seg in d[0] if seg and seg[0])
                if out.strip():
                    cache[key] = out.strip()
                    return out.strip()
        except Exception:
            continue
    return text


def classify(item):
    t = item["title"] + " " + item["desc"]
    if item["cat"] == "arxiv":
        return 4
    if POLICY_RE.search(t):
        return 3
    if PRODUCT_RE.search(item["title"]):
        return 2
    if BREAKTHROUGH_RE.search(t):
        return 0
    if INDUSTRY_RE.search(t):
        return 1
    return 0


def make_summary(item, cache):
    desc = item["desc"]
    if len(desc) < 70:
        desc = fetch_article_text(item["url"])
    if item["lang"] == "en":
        desc = translate(desc, cache)
    desc = re.sub(r"\s+", "", desc)
    desc = re.split(r"#欢迎关注|相关阅读|版权声明", desc)[0]
    # Strip leading site boilerplate
    desc = re.sub(r"^.{0,4}发自凹非寺量子位\|公众号QbitAI", "", desc)
    for prefix in ("IT之家消息，", "IT之家12月", "原文链接：", "ReleaseNotes"):
        if desc.startswith(prefix):
            desc = desc[len(prefix):]
    if len(desc) < 80:
        return ""
    # Keep full sentences up to ~190 chars
    cut = desc[:190]
    last_punct = max(cut.rfind("。"), cut.rfind("！"), cut.rfind("？"))
    if last_punct >= 80:
        cut = cut[:last_punct + 1]
    else:
        cut = cut.rstrip("，、；：") + "。"
    return cut if 80 <= len(cut) <= 260 else ""


def make_points(summary):
    segs = [s.strip() for s in re.split(r"[。！？；]", summary) if len(s.strip()) >= 12]
    out = []
    for s in segs:
        s = s[:62].rstrip("，、") + "。"
        if s not in out:
            out.append(s)
        if len(out) == 3:
            break
    if len(out) < 2:
        for s in re.split(r"[，、]", summary):
            s = s.strip()
            if len(s) >= 10:
                cand = s[:62].rstrip("，、") + "。"
                if cand not in out:
                    out.append(cand)
                if len(out) == 2:
                    break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=dt.datetime.now(TZ).strftime("%Y-%m-%d"))
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "AI资讯简报"))
    args = ap.parse_args()
    target = dt.date.fromisoformat(args.date)
    start = dt.datetime.combine(target - dt.timedelta(days=1), dt.time(10, 0), TZ)
    end = dt.datetime.combine(target, dt.time(10, 0), TZ)

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(parse_feed, n, u, l) for n, u, l in SOURCES]
        futs.append(ex.submit(fetch_arxiv))
        items = []
        for f in futs:
            try:
                items.extend(f.result())
            except Exception as e:
                print("WARN: collector error: %s" % str(e)[:100])

    in_window = [x for x in items if start <= x["time"] < end
                 and AI_RE.search(x["title"] + " " + x["desc"])
                 and not NOISE_RE.search(x["title"])]
    # Deduplicate by normalized title and by URL
    seen_t, seen_u = set(), set()
    uniq = []
    for x in sorted(in_window, key=lambda a: a["time"], reverse=True):
        tk = re.sub(r"[\W_]+", "", x["title"].lower())
        if tk in seen_t or x["url"] in seen_u:
            continue
        seen_t.add(tk)
        seen_u.add(x["url"])
        uniq.append(x)
    print("Collected %d items in window, %d unique AI items" % (len(in_window), len(uniq)))

    cache = load_cache()
    buckets = [[] for _ in range(5)]
    for x in uniq:
        x["cat"] = classify(x)
        # Prefer Chinese sources for news categories; arXiv always in academic bucket
        if x["cat"] != 4 and x["lang"] == "en":
            x["priority"] = 1
        else:
            x["priority"] = 0
        buckets[x["cat"]].append(x)

    selected = [[] for _ in range(5)]
    used = set()
    for cat in range(5):
        pool = sorted(buckets[cat], key=lambda a: (a["priority"], -a["time"].timestamp()))
        for x in pool:
            if len(selected[cat]) >= 3:
                break
            title = translate(x["title"], cache) if x["lang"] == "en" else x["title"]
            summary = make_summary(x, cache)
            if not summary or title in used:
                continue
            used.add(title)
            x["title_cn"] = title.strip()
            x["summary_cn"] = summary
            x["points"] = make_points(summary)
            selected[cat].append(x)
    save_cache = dict(cache)
    try:
        with open(TRANS_CACHE, "w", encoding="utf-8") as f:
            json.dump(save_cache, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

    for cat in range(5):
        print("  %s: %d items" % (CATEGORIES[cat], len(selected[cat])))

    week = "星期" + "一二三四五六日"[target.weekday()]
    window_str = "%s 10:00 — %s 10:00" % ((target - dt.timedelta(days=1)).isoformat(), target.isoformat())
    total = sum(len(s) for s in selected)
    lines = [
        "# AI 每日资讯简报 · %s（%s）" % (target.isoformat(), week),
        "> 采集时间窗口：%s（北京时间）｜共 %d 条" % (window_str, total),
        "",
        "## 今日速览",
    ]
    ov_items = []
    for cat in range(5):
        if selected[cat]:
            ov_items.append((SHORT_TAGS[cat], selected[cat][0]["title_cn"][:78]))
    for cat in range(5):
        for x in selected[cat][1:]:
            if len(ov_items) >= 5:
                break
            ov_items.append((SHORT_TAGS[cat], x["title_cn"][:78]))
    for i, (tag, title) in enumerate(ov_items[:5], 1):
        lines.append("%d. 【%s】%s" % (i, tag, title))
    lines += ["", "---", ""]

    for cat in range(5):
        lines += ["## " + CATEGORIES[cat]]
        if not selected[cat]:
            lines += ["当日该类别无重大进展（未在采集窗口内检索到可核验来源的条目）。", ""]
            continue
        for i, x in enumerate(selected[cat], 1):
            pub = x["time"].strftime("%Y-%m-%d %H:%M")
            src = x["source"] if x["lang"] == "zh" else x["source"] + "（中文译述）"
            lines += [
                "### %d. %s" % (i, x["title_cn"]),
                "- **来源**：%s · [原文链接](%s)" % (src, x["url"]),
                "- **发布时间**：%s（北京时间）" % pub,
                "- **摘要**：%s" % x["summary_cn"],
                "- **关键要点**：",
            ]
            for pt in x["points"]:
                lines.append("  - " + pt)
            lines.append("")
    lines += [
        "> 说明：以上条目均来自公开 RSS / arXiv 与官方博客，附原文链接可回溯核验；"
        "发布时间以来源站点标注为准，已统一换算为北京时间。",
    ]

    month_dir = os.path.join(args.out_dir, target.strftime("%Y-%m"))
    os.makedirs(month_dir, exist_ok=True)
    path = os.path.join(month_dir, "AI日报-%s.md" % args.date)
    n = 2
    while os.path.exists(path):
        path = os.path.join(month_dir, "AI日报-%s-%02d.md" % (args.date, n))
        n += 1
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("OK: %s (%d bytes, %d items)" % (path, os.path.getsize(path), total))

    # Validate against the official brief schema
    validator = os.path.join(ROOT, "validate_brief.py")
    if os.path.exists(validator):
        res = subprocess.run([sys.executable, validator, "--file", path],
                             capture_output=True, text=True)
        out = (res.stdout + res.stderr).strip()
        print(out)
        if res.returncode != 0:
            print("WARN: brief schema validation FAILED; build.py will keep last valid brief")
            sys.exit(2)


if __name__ == "__main__":
    main()
