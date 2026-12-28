#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Collect GitHub Trending daily & weekly repositories with extra learning metadata."""
import argparse
import concurrent.futures
import datetime as dt
import hashlib
import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
TRENDING_URLS = {
    "daily": "https://github.com/trending?since=daily",
    "weekly": "https://github.com/trending?since=weekly",
}
# GitHub Trending main board only lists ~10-25 repos per period. Merge per-language
# Trending boards (same "stars today / this week" ranking) to reach a stable top 30.
LANGUAGES = [
    "python", "javascript", "typescript", "go", "rust", "c++", "java", "shell",
    "html", "vue", "jupyter-notebook", "c#", "php", "ruby", "swift", "kotlin",
    "dart", "sql",
]
TARGET_COUNT = 30
CACHE_FILE = os.path.join(ROOT, ".github-trending-cache.json")
DETAIL_CACHE = os.path.join(ROOT, ".github-repo-details.json")
TRANS_CACHE = os.path.join(ROOT, ".github-translations.json")
OUTPUT = os.path.join(ROOT, "github-trending.json")
TZ = dt.timezone(dt.timedelta(hours=8))
UA_WEB = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
UA_API = "solo-company-workbench/1.0"

# Manual corrections for machine translations that mishandle technical terms.
MANUAL_TRANSLATIONS = {
    "📡 Your own AI-powered news radar. Generates daily briefings in English & Chinese. | 用 AI 构建你专属的新闻雷达":
        "📡 你专属的 AI 驱动新闻雷达，可生成中英双语每日简报 | 用 AI 构建你专属的新闻雷达",
    "Give your AI agent eyes to see the entire internet. Read & search Twitter, Reddit, YouTube, GitHub, Bilibili, XiaoHongShu — one CLI, zero API fees.":
        "为你的 AI 智能体装上「眼睛」，看遍整个互联网：读取与搜索 Twitter、Reddit、YouTube、GitHub、哔哩哔哩、小红书——一个命令行工具，零 API 调用费。",
    "Claude skills for LinkedIn. 12 Claude Code and Codex skills that write human-sounding LinkedIn posts, craft comments that get noticed, analyze your feed, and build a publishing cadence, all from your terminal. Content engineering by Creative Content Crafts. MIT.":
        "面向 LinkedIn 的 Claude 技能包：12 项 Claude Code / Codex 技能，在终端里写出自然口语化的 LinkedIn 帖子、打磨容易获得关注的评论、分析信息流并规划发布节奏。内容工程由 Creative Content Crafts 提供，MIT 开源协议。",
    "Skills, prompts, and scripts used to build and reproduce Gemini model demos":
        "用于构建和复现 Gemini 模型演示的技能、提示词与脚本",
    "Robust Speech Recognition via Large-Scale Weak Supervision":
        "基于大规模弱监督的鲁棒语音识别",
    "Web UI for the pi coding agent":
        "pi 编程智能体的 Web 界面",
    "Bring agents to mobile. Deploy real iPhones and Android devices in the cloud at scale.":
        "把 AI 智能体带到移动端：在云端规模化部署真实的 iPhone 与 Android 设备。",
    "An open ecosystem of parametric human models and perception stacks, starting with GNM Head.":
        "参数化人体模型与感知技术栈的开放生态，从 GNM Head 开始。",
    "The #1 Open Source Pentest Harness":
        "开源渗透测试框架（项目自称 #1）",
    "Cinematic launch films and motion design from code, directed by your coding agent.":
        "用代码生成电影级产品发布短片与动态设计，由你的编程智能体执导。",
    "Reverse engineer any website into a typed API client. Works with Claude Code, Codex, Cursor and OpenCode.":
        "将任意网站逆向工程为带类型的 API 客户端，支持 Claude Code、Codex、Cursor 与 OpenCode。",
    "Open-source, local-first AI notepad for private meetings. Bot-free, local SQLite, BYOK & native Rust/GPUI alternative to Granola.":
        "开源、本地优先的私密会议 AI 记事本：无需会议机器人入会、本地 SQLite 存储、自带密钥（BYOK），并提供原生 Rust/GPUI 版，可替代 Granola。",
    "3,978+ reusable AI agent skills for Claude Code, Codex, Cursor and Gemini CLI. AAS Core adds local catalog discovery, agent-owned selection and plan preview. CLI, MCP and plugins.":
        "超过 3,978 个可复用的 AI 智能体技能，适用于 Claude Code、Codex、Cursor 与 Gemini CLI。AAS Core 新增本地技能目录发现、智能体自主选择与计划预览，支持 CLI、MCP 与插件。",
    '"Vibe-Trading: Your Personal Trading Agent"':
        "「Vibe-Trading：你的个人交易智能体」",
    "The open source AI engineering platform for agents, LLMs, and ML models. MLflow enables teams of all sizes to debug, evaluate, monitor, and optimize production-quality AI applications while controlling costs and managing access to models and data.":
        "面向 AI 智能体、LLM 与机器学习模型的开源 AI 工程平台。MLflow 帮助各类规模的团队调试、评估、监控并优化生产级 AI 应用，同时控制成本并管理模型与数据的访问权限。",
    "UI motion agent, a library of 66 crafted transitions, and skills that fit your workflow.":
        "UI 动效智能体：包含 66 个精心设计的转场效果库，以及适配你工作流程的技能。",
}


def get(url, ua=UA_WEB, timeout=20, retries=2):
    import http.client
    last = None
    for _ in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Language": "en-US,en;q=0.9"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace"), r.headers
        except http.client.IncompleteRead as e:
            # GitHub occasionally terminates the chunked stream early; the partial body is usually complete HTML.
            partial = e.partial.decode("utf-8", "replace") if isinstance(e.partial, bytes) else ""
            if "</html>" in partial.lower() or 'class="Box-row"' in partial:
                return partial, {}
            last = e
        except Exception as e:
            last = e
    raise last


def clean(s):
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def num(s):
    return int(re.sub(r"[^\d]", "", s) or 0)


def parse_trending(page, period):
    out = []
    for idx, raw_art in enumerate(re.findall(r'<article class="Box-row">(.*?)</article>', page, re.S), 1):
        art = re.sub(r"<svg\b.*?</svg>", "", raw_art, flags=re.S)
        hm = re.search(r'<h2[^>]*>.*?href="/([^"]+)"', art, re.S)
        if not hm:
            continue
        full = hm.group(1).strip()
        if "/" not in full:
            continue
        owner, name = full.split("/", 1)
        dm = re.search(r'<p class="col-9 color-fg-muted my-1[^"]*">(.*?)</p>', art, re.S)
        lm = re.search(r'itemprop="programmingLanguage">([^<]+)<', art)
        sm = re.search(r'href="/' + re.escape(full) + r'/stargazers"[^>]*>(.*?)</a>', art, re.S)
        fm = re.search(r'href="/' + re.escape(full) + r'/forks"[^>]*>(.*?)</a>', art, re.S)
        pm = re.search(r'float-sm-right">\s*([\d,]+)\s*stars?\s+(today|this week)\s*</span>', art, re.S)
        av = re.search(r'alt="@([^"]+)"', art)
        label = "今日新增" if period == "daily" else "本周新增"
        out.append({
            "rank": idx,
            "full_name": full,
            "owner": owner,
            "name": name,
            "url": "https://github.com/" + full,
            "desc": clean(dm.group(1)) if dm else "",
            "lang": clean(lm.group(1)) if lm else "",
            "stars": num(sm.group(1)) if sm else 0,
            "forks": num(fm.group(1)) if fm else 0,
            "period_stars": num(pm.group(1)) if pm else 0,
            "period_label": label,
            "avatar": "https://avatars.githubusercontent.com/" + owner + "?s=40",
            "contributors": len(set(re.findall(r'alt="@([^"]+)"', art))),
        })
    return out


def trending_sources(period):
    """Main board first, then per-language boards with the same period ranking."""
    sources = [("main", TRENDING_URLS[period])]
    for lang in LANGUAGES:
        sources.append((lang, "https://github.com/trending/" + urllib.parse.quote(lang) + "?since=" + period))
    return sources


def collect_period(period, limit=TARGET_COUNT, max_workers=8):
    """Return (top_items, ok_sources, total_sources, failed_labels)."""
    sources = trending_sources(period)

    def fetch_one(src):
        label, url = src
        try:
            page, _ = get(url, timeout=25)
            return label, parse_trending(page, period), None
        except Exception as e:
            return label, [], str(e)

    merged = {}
    ok = 0
    failed = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as ex:
        for label, items, err in ex.map(fetch_one, sources):
            if err:
                failed.append(label)
                continue
            ok += 1
            for item in items:
                # Main board entry wins when a repo appears in multiple boards.
                if item["full_name"] not in merged or label == "main":
                    merged[item["full_name"]] = item
    ranked = sorted(merged.values(), key=lambda x: (-x["period_stars"], -x["stars"], x["full_name"]))
    top = ranked[:limit]
    for i, item in enumerate(top, 1):
        item["rank"] = i
    return top, ok, len(sources), failed


def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def save_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def enrich_one(full_name):
    try:
        raw, headers = get("https://api.github.com/repos/" + full_name, ua=UA_API, timeout=10)
        d = json.loads(raw)
        if not isinstance(d, dict) or "full_name" not in d:
            return None, False
        lic = (d.get("license") or {}).get("spdx_id") or ""
        if lic == "NOASSERTION":
            lic = "自定义协议"
        rem = headers.get("X-RateLimit-Remaining") if headers else None
        has_quota = rem is None or int(rem) > 3
        return {
            "topics": (d.get("topics") or [])[:6],
            "homepage": (d.get("homepage") or "").strip(),
            "license": lic,
            "created_at": (d.get("created_at") or "")[:10],
            "pushed_at": (d.get("pushed_at") or "")[:10],
            "open_issues": d.get("open_issues_count", 0),
            "archived": bool(d.get("archived")),
        }, has_quota
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            return None, False
        return None, True
    except Exception:
        return None, True


def translate_one(text):
    """Translate an English project description to Chinese via MyMemory; return (text, has_quota)."""
    if not text or not re.search(r"[A-Za-z]{2}", text):
        return text, True
    key = hashlib.md5(text.encode("utf-8")).hexdigest()
    url = "https://api.mymemory.translated.net/get?q=" + urllib.parse.quote(text[:480]) + "&langpair=en|zh-CN"
    for _ in range(2):
        try:
            raw, _ = get(url, ua=UA_WEB, timeout=12, retries=1)
            d = json.loads(raw)
            if d.get("quotaFinished"):
                return "", False
            out = ((d.get("responseData") or {}).get("translatedText") or "").strip()
            if d.get("responseStatus") == 200 and out and "MYMEMORY WARNING" not in out.upper():
                return out, True
        except Exception:
            pass
    return "", True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-api", action="store_true", help="skip GitHub API enrichment")
    ap.add_argument("--no-translate", action="store_true", help="skip description translation")
    args = ap.parse_args()

    cache = load_json(CACHE_FILE, {})
    details = load_json(DETAIL_CACHE, {})
    now = dt.datetime.now(TZ)
    warnings = []
    result = {"collectedAt": now.isoformat(timespec="minutes"), "source": "https://github.com/trending", "daily": [], "weekly": []}

    for period in ("daily", "weekly"):
        label_cn = "日榜" if period == "daily" else "周榜"
        try:
            items, ok, total, failed = collect_period(period)
            if not items:
                raise ValueError("no trending items parsed")
            result[period] = items
            print("OK: %s trending -> %d repos (%d/%d boards)" % (period, len(items), ok, total))
            if failed:
                print("  skipped boards:", ", ".join(failed[:8]))
            if len(items) < TARGET_COUNT:
                warnings.append("%s 仅采集到 %d 个项目（目标 %d 个）" % (label_cn, len(items), TARGET_COUNT))
        except Exception as e:
            print("WARN: %s fetch failed: %s" % (period, e))
            warnings.append("%s 榜单抓取失败" % label_cn)
            result[period] = cache.get(period, [])
            if not result[period]:
                warnings.append("且无可用缓存")

    if not args.no_api:
        repos = {}
        for period in ("daily", "weekly"):
            for item in result[period]:
                repos[item["full_name"]] = item
        stale_cutoff = (now - dt.timedelta(hours=48)).isoformat()
        # Refresh details older than 48h or missing; high-gain repos go first
        # so an unauthenticated GitHub API quota affects only lower-ranked items.
        ordered = sorted(repos.values(), key=lambda x: -x["period_stars"])
        todo = [x["full_name"] for x in ordered
                if x["full_name"] not in details or details[x["full_name"]].get("_cached_at", "") < stale_cutoff]
        if todo:
            print("Enriching %d repos via GitHub API..." % len(todo))
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
                for name, (info, has_quota) in zip(todo, ex.map(enrich_one, todo)):
                    if info:
                        info["_cached_at"] = now.isoformat(timespec="minutes")
                        details[name] = info
                    if not has_quota:
                        warnings.append("GitHub API 配额接近上限，已停止补充详情")
                        break
            save_json(DETAIL_CACHE, details)

    for period in ("daily", "weekly"):
        for item in result[period]:
            d = details.get(item["full_name"], {})
            for k in ("topics", "homepage", "license", "created_at", "pushed_at", "open_issues", "archived"):
                item[k] = d.get(k, "" if k in ("homepage", "license", "created_at", "pushed_at") else [] if k == "topics" else 0)
            if not item["avatar"]:
                item["avatar"] = "https://avatars.githubusercontent.com/" + item["owner"] + "?s=40"
            item["desc_cn"] = ""

    translations = load_json(TRANS_CACHE, {})
    for en, zh in MANUAL_TRANSLATIONS.items():
        translations[hashlib.md5(en.encode("utf-8")).hexdigest()] = zh
    if not args.no_translate:
        descs = sorted({x["desc"] for period in ("daily", "weekly") for x in result[period] if x.get("desc")})
        todo = [s for s in descs if hashlib.md5(s.encode("utf-8")).hexdigest() not in translations]
        if todo:
            print("Translating %d descriptions..." % len(todo))
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
                for src, (zh, has_quota) in zip(todo, ex.map(translate_one, todo)):
                    if zh:
                        translations[hashlib.md5(src.encode("utf-8")).hexdigest()] = zh
                    if not has_quota:
                        warnings.append("翻译接口每日额度已用完，部分描述保持英文原文")
                        break
    save_json(TRANS_CACHE, translations)
    for period in ("daily", "weekly"):
        for item in result[period]:
            item["desc_cn"] = translations.get(hashlib.md5(item["desc"].encode("utf-8")).hexdigest(), "")
    print("  translated=%d/%d" % (sum(1 for p in ("daily", "weekly") for x in result[p] if x["desc_cn"]),
                                 sum(len(result[p]) for p in ("daily", "weekly"))))

    result["warnings"] = warnings
    if result["daily"] or result["weekly"]:
        save_json(CACHE_FILE, result)
    save_json(OUTPUT, result)
    print("OK: %s (daily=%d weekly=%d)" % (OUTPUT, len(result["daily"]), len(result["weekly"])))
    if warnings:
        print("  warnings:", "; ".join(warnings))


if __name__ == "__main__":
    main()
