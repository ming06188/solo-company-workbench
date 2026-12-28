#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Collect curated HTTPS music radio stations from Radio Browser API."""
import argparse
import concurrent.futures
import datetime as dt
import json
import os
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
OUTPUT = os.path.join(ROOT, "music-stations.json")
API = "https://de1.api.radio-browser.info/json/stations/byuuid/"
UA = "WorkBuddy-GlobalFM/1.0"
TZ = dt.timezone(dt.timedelta(hours=8))

CATEGORIES = [
    {"k": "cn", "n": "华语音乐"},
    {"k": "chill", "n": "放松 / LoFi"},
    {"k": "jazz", "n": "爵士 / 轻音乐"},
    {"k": "classical", "n": "古典 / 钢琴"},
    {"k": "pop", "n": "流行 / 复古"},
    {"k": "world", "n": "世界 / 独立"},
]

# (stationuuid, category, Chinese display name, Chinese description)
CURATED = [
    ("dfdabc8c-8a41-4d62-889f-9757c39c5758", "cn", "891 线上音乐台 · 高清", "华语流行与经典歌曲，192k 高清 AAC 流"),
    ("ba8cf3a2-70c7-4567-9d9f-e6d028aecb2a", "cn", "两广之声音乐台", "两广地区音乐台，粤语与华语金曲"),
    ("24711f7f-8ff5-4141-8e0f-ab17f3da1b89", "cn", "怀集音乐之声", "怀集音乐之声，经典华语歌曲轮播"),
    ("751de35b-f169-45fa-9fd5-ef4284fbe91e", "cn", "Big B Radio 亚洲音乐台", "亚洲流行音乐精选，适合工作背景音"),
    ("714279f8-7e0e-4ebd-9152-215d3a6164f9", "cn", "50 首经典古典音乐", "华语平台经典古典名曲循环"),

    ("93bc647b-4641-48ff-962e-6e43783f2679", "chill", "LOFI BEATS", "LoFi 节拍，专注学习与码字时的背景音"),
    ("478fd7f4-dc36-11e9-a8ba-52543be04c81", "chill", "Smooth Chill", "英国 Smooth 旗下舒缓弛放频道"),
    ("c6c669a7-6db3-42e2-a38d-02405e882699", "chill", "Chillhouse Live", "德国 Chillhouse 慵懒 Deep House 节拍"),
    ("1ffcdc65-c25d-44af-820f-92599bd35466", "chill", "Knob Bear FM · Ambience", "日本氛围环境音乐，安静不打扰"),
    ("e35e3676-58e2-48ba-94bf-e32cc024b7cb", "chill", "Nightwave Plaza", "深夜蒸汽波 / Vaporwave 频道"),

    ("d1a54d2e-623e-4970-ab11-35f7b56c5ec3", "jazz", "Classic Vinyl HD", "经典黑胶：老牌流行、爵士与轻松弦乐，320k MP3"),
    ("31044e47-bc49-47d4-9b17-5262a88cb113", "jazz", "Cafe Roma Lounge", "罗马咖啡馆风格爵士、Bossa 与氛围音乐"),
    ("ef07dbb2-1176-4b09-bb87-9e841300c3cf", "jazz", "Smooth Jazz Lounge", "丝滑爵士酒廊，适合放松与阅读"),
    ("439fafd7-b35b-4a6c-b22f-d9e4fbd9dfd4", "jazz", "FUNKY RADIO", "60/70 年代放克与灵魂乐精选"),

    ("8890f793-36f4-4218-8f53-3d34a75db66a", "classical", "Radio Classique", "法国国家古典音乐广播"),
    ("bd1c441c-132a-4d48-a3f3-bdb386f4b09a", "classical", "Classic FM HD", "英国 Classic FM 高清古典频道"),
    ("d18943f2-7c18-4e1d-8cf2-9ce1c5616f86", "classical", "Magic Classical", "英国 Magic Classical 经典名曲"),
    ("64bb1467-2585-4454-a96f-34cfbc864d41", "classical", "WALM 2 HD", "WALM 2 古典与轻音乐，320k MP3"),
    ("a2bdf19f-b5b8-4ab6-b12b-591d415897d6", "classical", "Classical King FM", "西雅图 Classical King 常青古典频道"),
    ("a3923012-3b2c-4930-87b2-00058121709c", "classical", "Beethoven Piano Sonatas", "贝多芬钢琴奏鸣曲全集轮播"),

    ("c4077677-dc2f-11e9-a8ba-52543be04c81", "pop", "Heart 80s", "英国 80 年代流行金曲"),
    ("60ceaabd-4efd-4f47-b961-0dab6f475731", "pop", "EuroDance 90 Radio", "90 年代欧陆舞曲与电子流行"),
    ("c1792128-4c6a-4fd6-8f16-4115607c0f1b", "pop", "Retro-Ko Radio", "日本复古 City Pop 与昭和金曲"),

    ("42c0308b-908d-4243-92e5-05d658ecb781", "world", "KEXP 90.3 FM", "西雅图独立音乐名台，现场演出与新歌发现"),
    ("1651c32f-55d8-4429-995d-872ea0dcf520", "world", "Worldwide FM", "伦敦全球独立、跨界与爵士精选，320k AAC"),
]


def get(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def probe(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Icy-MetaData": "1"})
    with urllib.request.urlopen(req, timeout=10) as r:
        chunk = r.read(1024)
        ctype = r.headers.get("Content-Type", "")
        if not chunk or ("audio" not in ctype and "ogg" not in ctype and "octet-stream" not in ctype and "mpeg" not in ctype):
            raise ValueError("non-audio response: %s" % ctype)
        return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true", help="verify each stream responds with audio")
    ap.add_argument("--offline", action="store_true", help="only refresh Chinese labels using cached data")
    args = ap.parse_args()

    cached = {"stations": [], "warnings": []}
    if os.path.exists(OUTPUT):
        try:
            with open(OUTPUT, encoding="utf-8") as f:
                cached = json.load(f)
        except Exception:
            pass
    by_uuid = {s["uuid"]: s for s in cached.get("stations", [])}
    warnings = []

    if not args.offline:
        def refresh(spec):
            uuid, cat, name_cn, desc_cn = spec
            try:
                rows = get(API + uuid)
                if not rows:
                    raise ValueError("station not found")
                return uuid, rows[0], None
            except Exception as e:
                return uuid, None, "%s: %s" % (name_cn, str(e)[:60])

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
            results = list(ex.map(refresh, CURATED))
        for uuid, row, err in results:
            if err:
                warnings.append(err)
            if row:
                url = row.get("url_resolved") or row.get("url") or ""
                if not url.startswith("https://"):
                    warnings.append("%s: 非 HTTPS 流，已跳过更新" % row.get("name", uuid))
                    continue
                by_uuid[uuid] = {
                    "uuid": uuid,
                    "orig": (row.get("name") or "").strip(),
                    "country": row.get("countrycode") or "",
                    "url": url,
                    "codec": row.get("codec") or "",
                    "bitrate": row.get("bitrate") or 0,
                    "tags": row.get("tags") or "",
                    "homepage": row.get("homepage") or "",
                    "favicon": row.get("favicon") or "",
                    "clickcount": row.get("clickcount") or 0,
                }

    stations = []
    for uuid, cat, name_cn, desc_cn in CURATED:
        base = by_uuid.get(uuid, {})
        if not base.get("url"):
            warnings.append("%s: 缺少流地址" % name_cn)
            continue
        st = dict(base)
        st.update({"uuid": uuid, "cat": cat, "name": name_cn, "desc": desc_cn})
        if args.probe:
            try:
                probe(st["url"])
            except Exception as e:
                warnings.append("%s: 流探测失败 %s" % (name_cn, str(e)[:50]))
                st["ok"] = False
            else:
                st["ok"] = True
        stations.append(st)

    payload = {
        "collectedAt": dt.datetime.now(TZ).isoformat(timespec="minutes"),
        "source": "Radio Browser 公开目录（https://www.radio-browser.info）",
        "categories": CATEGORIES,
        "stations": stations,
        "warnings": warnings,
    }
    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print("OK: %s (%d stations, %d warnings)" % (OUTPUT, len(stations), len(warnings)))
    for w in warnings[:10]:
        print("  WARN:", w)


if __name__ == "__main__":
    main()
