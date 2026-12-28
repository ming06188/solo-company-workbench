#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build self-contained workbench index.html with live weather, daily word rotation and latest AI brief."""
import argparse
import datetime as dt
import glob
import html
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(ROOT, "template.html")
WORDS_FILES = [os.path.join(ROOT, "words-50.json")] + [
    os.path.join(ROOT, "words-group-%d.json" % i) for i in range(2, 8)
]
BRIEF_GLOB = os.path.join(ROOT, "AI资讯简报", "*", "AI日报-*.md")
WEATHER_CACHE = os.path.join(ROOT, ".weather-snapshot.json")
OUTPUT = os.path.join(ROOT, "index.html")
DEPLOY_OUTPUT = os.path.join(ROOT, "deploy", "index.html")
GH_DATA = os.path.join(ROOT, "github-trending.json")
RADIO_DATA = os.path.join(ROOT, "music-stations.json")

BASE_DATE = dt.date(2026, 12, 27)  # 第 1 组（words-50.json）对应日期
GROUP_COUNT = len(WORDS_FILES)

FALLBACK_SNAPSHOT = {
    "current": {
        "time": "2026-12-27T12:45",
        "temperature_2m": 11.7,
        "relative_humidity_2m": 39,
        "apparent_temperature": 8.6,
        "precipitation": 0.0,
        "weather_code": 0,
        "wind_speed_10m": 11.6,
    },
    "daily": {
        "time": ["2026-12-27", "2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31", "2027-01-01", "2027-01-02"],
        "weather_code": [0, 3, 51, 53, 51, 3, 51],
        "temperature_2m_max": [13.4, 16.3, 17.5, 19.9, 25.0, 18.6, 14.2],
        "temperature_2m_min": [4.8, 4.5, 12.1, 15.3, 16.3, 13.1, 8.3],
        "precipitation_probability_max": [0, 0, 22, 41, 47, 16, 24],
        "precipitation_sum": [0.0, 0.0, 0.8, 2.6, 0.9, 0.0, 1.5],
        "sunrise": ["2026-12-27T07:06", "2026-12-28T07:06", "2026-12-29T07:06", "2026-12-30T07:07",
                    "2026-12-31T07:07", "2027-01-01T07:07", "2027-01-02T07:08"],
        "sunset": ["2026-12-27T17:49", "2026-12-28T17:50", "2026-12-29T17:50", "2026-12-30T17:51",
                   "2026-12-31T17:51", "2027-01-01T17:52", "2027-01-02T17:53"],
    },
}

WEATHER_URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=23.1246&longitude=113.2407"
    "&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m"
    "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum,sunrise,sunset"
    "&timezone=Asia%2FShanghai&forecast_days=7"
)


def fetch_weather():
    """Fetch live Liwan weather; fall back to last good snapshot, then built-in snapshot."""
    try:
        req = urllib.request.Request(WEATHER_URL, headers={"User-Agent": "solo-workbench/1.0"})
        with urllib.request.urlopen(req, timeout=12) as r:
            j = json.loads(r.read().decode("utf-8"))
        if not j.get("current") or not j.get("daily"):
            raise ValueError("incomplete weather response")
        snap = {
            "current": j["current"],
            "daily": j["daily"],
            "fetchedAt": dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).isoformat(timespec="minutes"),
        }
        with open(WEATHER_CACHE, "w", encoding="utf-8") as f:
            json.dump(snap, f, ensure_ascii=False)
        return snap, "live"
    except Exception as e:
        print("WARN: live weather fetch failed: %s" % e)
        if os.path.exists(WEATHER_CACHE):
            try:
                with open(WEATHER_CACHE, encoding="utf-8") as f:
                    return json.load(f), "cache"
            except Exception:
                pass
        return FALLBACK_SNAPSHOT, "builtin"


def parse_brief(text):
    highlights = []
    for m in re.finditer(r"^\d+\.\s*【(.+?)】(.+)$", text.split("---")[0], re.M):
        highlights.append({"tag": m.group(1).strip(), "text": m.group(2).strip()})

    sections = re.split(r"^##\s+", text, flags=re.M)
    news = []
    for sec in sections:
        head = sec.splitlines()[0].strip() if sec.splitlines() else ""
        cm = re.match(r"([一二三四五]、.+?)\s*$", head)
        if not cm:
            continue
        cat = cm.group(1).strip()
        parts = re.split(r"^###\s+", sec, flags=re.M)
        for p in parts[1:]:
            lines = p.strip().splitlines()
            title = lines[0].strip()
            body = "\n".join(lines[1:])
            sm = re.search(r"\*\*来源\*\*[：:]\s*(.+?)\s*$", body, re.M)
            source_line = sm.group(1).strip() if sm else ""
            um = re.search(r"\]\((https?://[^)]+)\)", source_line)
            url = um.group(1) if um else ""
            source = re.sub(r"\s*·\s*\[原文链接\]\(https?://[^)]+\)\s*$", "", source_line).strip()
            tm = re.search(r"\*\*发布时间\*\*[：:]\s*(.+?)\s*$", body, re.M)
            pub = tm.group(1).strip() if tm else ""
            am = re.search(r"\*\*摘要\*\*[：:]\s*(.+?)(?:\n\s*-\s*\*\*|\n##|\n###|$)", body, re.S)
            summary = re.sub(r"\s+", "", am.group(1)).strip() if am else ""
            pm = re.search(r"\*\*关键要点\*\*[：:](.*)", body, re.S)
            points = []
            if pm:
                for line in pm.group(1).splitlines():
                    lm = re.match(r"^\s*-\s+(.+?)\s*$", line)
                    if lm:
                        points.append(lm.group(1).strip())
            news.append({"cat": cat, "title": title, "source": source, "time": pub,
                         "summary": summary, "points": points, "url": url})

    meta_lines = text.splitlines()[:3]
    date_m = re.search(r"(\d{4}-\d{2}-\d{2})", meta_lines[0] if meta_lines else "")
    brief_date = date_m.group(1) if date_m else ""
    window_m = re.search(r"采集时间窗口[：:]\s*(.+?)(?:\||｜|$)", meta_lines[1] if len(meta_lines) > 1 else "")
    window = window_m.group(1).strip() if window_m else ""
    return highlights, news, brief_date, window


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%d"))
    ap.add_argument("--skip-gh", action="store_true", help="reuse existing github-trending.json")
    args = ap.parse_args()
    target = dt.date.fromisoformat(args.date)
    group_no = (target - BASE_DATE).days % GROUP_COUNT + 1

    if not args.skip_gh:
        try:
            res = subprocess.run([sys.executable, os.path.join(ROOT, "fetch_github.py")],
                                 capture_output=True, text=True, timeout=120)
            print(res.stdout.strip())
            if res.returncode != 0:
                print("WARN: github collector failed: %s" % res.stderr.strip())
        except Exception as e:
            print("WARN: github collector failed: %s" % e)
    assert os.path.exists(GH_DATA), "no github-trending.json found"
    with open(GH_DATA, encoding="utf-8") as f:
        gh_raw = json.load(f)
    gh_payload = {
        "collectedAt": gh_raw.get("collectedAt", ""),
        "daily": gh_raw.get("daily", []),
        "weekly": gh_raw.get("weekly", []),
    }
    gh_meta = "%s · 日榜 %d 个 / 周榜 %d 个 · 来源 GitHub Trending（按新增 Star 排行）" % (
        gh_payload["collectedAt"] or "采集时间未知", len(gh_payload["daily"]), len(gh_payload["weekly"])
    )

    assert os.path.exists(RADIO_DATA), "no music-stations.json found"
    with open(RADIO_DATA, encoding="utf-8") as f:
        radio_raw = json.load(f)
    radio_payload = {
        "collectedAt": radio_raw.get("collectedAt", ""),
        "categories": radio_raw.get("categories", []),
        "stations": radio_raw.get("stations", []),
    }
    assert len(radio_payload["stations"]) >= 10, "too few radio stations"
    radio_meta = "%s · 精选 %d 个音乐电台（%d 个流派）· 来源 Radio Browser 公开目录，均为 HTTPS 直播流" % (
        radio_payload["collectedAt"] or "采集时间未知",
        len(radio_payload["stations"]), len(radio_payload["categories"])
    )

    with open(TEMPLATE, encoding="utf-8") as f:
        html_text = f.read()

    words_path = WORDS_FILES[group_no - 1]
    with open(words_path, encoding="utf-8") as f:
        words = json.load(f)
    assert len(words) == 50, "word group %d count != 50" % group_no

    briefs = sorted(glob.glob(BRIEF_GLOB))
    assert briefs, "no AI brief found"

    def brief_sort_key(p):
        m = re.search(r"AI日报-(\d{4}-\d{2}-\d{2})(?:-(\d{2}))?\.md$", os.path.basename(p))
        return (m.group(1) if m else "", int(m.group(2)) if m and m.group(2) else 1)

    brief_path = max(briefs, key=brief_sort_key)
    with open(brief_path, encoding="utf-8") as f:
        highlights, news, brief_date, window = parse_brief(f.read())
    assert len(news) >= 3, "too few news items: %d" % len(news)
    assert all(n["url"] and n["summary"] and n["time"] for n in news), "incomplete news item"

    weather, weather_mode = fetch_weather()

    validator = os.path.join(ROOT, "validate_brief.py")
    check_status = "格式校验未执行"
    if os.path.exists(validator):
        try:
            res = subprocess.run([sys.executable, validator, "--file", brief_path],
                                 capture_output=True, text=True, timeout=30)
            check_status = "格式校验 PASS" if "PASS" in (res.stdout + res.stderr) else "格式校验 FAIL"
        except Exception as e:
            print("WARN: brief validation failed: %s" % e)
            check_status = "格式校验未执行"

    stale = "（沿用最近一期）" if brief_date != args.date else ""
    brief_meta = "%s%s · 采集窗口 %s · 共 %d 条 · %s" % (
        brief_date, stale, window or "见简报原文", len(news), check_status
    )
    word_group_label = "今日 AI 50 词 · 第 %d / %d 组（每日自动换新，7 天一轮）" % (group_no, GROUP_COUNT)

    html_text = html_text.replace("__WORDS_JSON__", dumps(words))
    html_text = html_text.replace("__NEWS_JSON__", dumps(news))
    html_text = html_text.replace("__HIGHLIGHTS_JSON__", dumps(highlights))
    html_text = html_text.replace("__WEATHER_JSON__", dumps(weather))
    html_text = html_text.replace("__BRIEF_META__", html.escape(brief_meta))
    html_text = html_text.replace("__WORD_GROUP__", html.escape(word_group_label))
    html_text = html_text.replace("__WORD_COUNT__", str(len(words)))
    html_text = html_text.replace("__GH_JSON__", dumps(gh_payload))
    html_text = html_text.replace("__GH_META__", html.escape(gh_meta))
    html_text = html_text.replace("__GH_DAILY_COUNT__", str(len(gh_payload["daily"])))
    html_text = html_text.replace("__RADIO_JSON__", dumps(radio_payload))
    html_text = html_text.replace("__RADIO_META__", html.escape(radio_meta))
    html_text = html_text.replace("__RADIO_COUNT__", str(len(radio_payload["stations"])))

    assert not re.search(r"__[A-Z_]+__", html_text), "unreplaced placeholder left"

    with open(OUTPUT, "w", encoding="utf-8") as f:
        f.write(html_text)
    os.makedirs(os.path.dirname(DEPLOY_OUTPUT), exist_ok=True)
    shutil.copyfile(OUTPUT, DEPLOY_OUTPUT)

    print("OK: %s (%d bytes)" % (OUTPUT, os.path.getsize(OUTPUT)))
    print("  date=%s words=%s group=%d/%d" % (args.date, os.path.basename(words_path), group_no, GROUP_COUNT))
    print("  brief=%s (%d news, %d highlights) weather=%s" % (os.path.basename(brief_path), len(news), len(highlights), weather_mode))
    print("  github=%s (daily=%d weekly=%d) %s" % (gh_payload["collectedAt"], len(gh_payload["daily"]), len(gh_payload["weekly"]), gh_raw.get("warnings") or "no warnings"))
    print("  radio=%s (%d stations, %d categories)" % (radio_payload["collectedAt"], len(radio_payload["stations"]), len(radio_payload["categories"])))
    print("  synced=%s" % DEPLOY_OUTPUT)


if __name__ == "__main__":
    main()
