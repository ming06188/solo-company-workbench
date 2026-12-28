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
    {"k": "cn", "n": "华语 / 亚洲音乐"},
    {"k": "chill", "n": "放松 / LoFi"},
    {"k": "jazz", "n": "爵士 / 轻音乐"},
    {"k": "classical", "n": "古典 / 钢琴"},
    {"k": "pop", "n": "流行 / 复古"},
    {"k": "world", "n": "世界 / 独立"},
]

# (stationuuid, category, Chinese display name, Chinese description)
# All 50 stations verified in a real Chromium browser (HTMLAudioElement playing event).
CURATED = [
    ("dfdabc8c-8a41-4d62-889f-9757c39c5758", "cn", "891 线上音乐台 · 高清", "华语流行与经典歌曲，192k 高清 AAC 流"),
    ("7078d270-62b8-49c3-a729-ad325d60d29c", "cn", "SBS PopAsia", "澳洲 SBS 亚洲流行：华语、粤语与日韩流行"),
    ("836b2af3-7941-4c02-b5bc-ed28e46cda43", "cn", "Radi.fm 中文古典音乐", "中文古典音乐与民族乐曲"),
    ("1cd42497-caf3-448c-a322-7023c0f2afe4", "cn", "幻想乡电台 Gensokyo Radio", "中文东方 Project 同人音乐与二次元精选"),
    ("d7fc828c-4305-4fa0-8ca5-2131e26c312f", "cn", "Chiafuru 日本音乐台", "日本 J-Pop 与动画歌曲"),
    ("ba5af88c-6fa9-4f56-990f-c0eaaf7c37ba", "cn", "Listen.Moe J-Pop", "日本流行音乐 24 小时轮播"),
    ("2a81bde3-9c8f-44a7-8674-dd57510040f1", "cn", "VERTHI 首尔独立与 City Pop", "韩国独立音乐与复古 City Pop"),
    ("80e86ed2-df7c-4378-bda7-4ba5e5aae1bb", "cn", "Soshi-Subs K-Pop", "韩国 K-Pop 精选"),
    ("938c6c51-3ad8-4fcf-a344-d40f932ba2a5", "cn", "AMC+ 动漫音乐台", "日本动漫歌曲与 J-Rock"),
    ("e35e3676-58e2-48ba-94bf-e32cc024b7cb", "chill", "Nightwave Plaza", "深夜蒸汽波 / Vaporwave 频道"),
    ("be9dcb42-f365-11e8-a471-52543be04c81", "chill", "0N Chillout", "德国弛放与氛围电子"),
    ("dfaf9dd9-6705-494d-bf96-ce7fbdbba021", "chill", "Capital Chill", "英国 Capital 舒缓弛放频道"),
    ("cec943ac-b310-4fad-a958-4392843bd343", "chill", "Chillout Antenne", "德国 Chillout 与 Deep House"),
    ("4ea5195a-7223-4cdd-9e39-5f91206a0681", "chill", "Ibiza.fm", "伊比萨酒廊、Deep House 与 Lounge"),
    ("8754a436-59e9-4393-a51f-7ee0ffb1db42", "chill", "Gus Deep House", "Deep House 与酒廊律动"),
    ("7447e2c1-959e-4a33-8d91-8915841ea614", "chill", "Record Chill House", "Chill House 与灵魂浩室"),
    ("86468748-3045-4b88-97ef-e6d266c901f5", "chill", "Samui Online 酒廊", "泰国苏梅岛 Chillout、Deep House 与酒廊音乐"),
    ("6f2d8af2-4a49-4918-978d-dd95cbea7bea", "chill", "Deluxe Lounge Radio", "德国精选酒廊与轻音乐"),
    ("99a2654f-97ae-45d9-a5c9-60f1ba914192", "chill", "Lux FM Chill & Relax", "舒缓放松与轻电子氛围"),
    ("439fafd7-b35b-4a6c-b22f-d9e4fbd9dfd4", "jazz", "FUNKY RADIO", "60/70 年代放克与灵魂乐精选"),
    ("42dde628-c031-4090-a586-23c32a73496b", "jazz", "Jazz Radio", "法国 Jazz Radio 爵士广播"),
    ("1d730b8a-49e2-403d-870c-07b1e27be7fd", "jazz", "Jazz24", "美国 24 小时爵士电台"),
    ("ac80d266-8184-48bd-b227-4cff08c72886", "jazz", "Jazz FM", "英国爵士、蓝调与灵魂乐"),
    ("389011a1-3a96-11e9-9b4e-52543be04c81", "jazz", "0N Smooth Jazz", "德国丝滑爵士与轻松聆听"),
    ("0fa1bfa4-f365-11e8-a471-52543be04c81", "jazz", "0N Jazz", "德国爵士、摇摆与 Smooth Jazz"),
    ("de92b7cc-45ef-4437-8c56-4b9558cab937", "jazz", "KJazz Bebop Channel", "美国洛杉矶比波普爵士频道"),
    ("03636116-d1d3-4ef9-86e8-3ce1ef35b9ab", "jazz", "Monte Carlo Bossa Nova", "巴西 Bossa Nova 与拉丁爵士"),
    ("9f61ef81-bf7d-4bc4-8135-3fc8be52dafb", "jazz", "Classic Soul Radio", "英美经典灵魂乐"),
    ("bd1c441c-132a-4d48-a3f3-bdb386f4b09a", "classical", "Classic FM HD", "英国 Classic FM 高清古典频道"),
    ("d18943f2-7c18-4e1d-8cf2-9ce1c5616f86", "classical", "Magic Classical", "英国 Magic Classical 经典名曲"),
    ("a2bdf19f-b5b8-4ab6-b12b-591d415897d6", "classical", "Classical King FM", "西雅图 Classical King 常青古典频道"),
    ("e847f0b7-4694-4d96-a56a-3bc9543c5705", "classical", "Classic FM Essential", "英国 Classic FM 精选古典名曲"),
    ("1cedf594-9460-47c9-ad66-1c3bda41901b", "classical", "Classic FM 游戏音乐", "经典电子游戏配乐与交响改编"),
    ("fb8c37c6-6c5a-4252-9b74-87b868783ca5", "classical", "Peaceful Piano", "美国古典电台宁静钢琴频道"),
    ("f92c89e2-5fbd-41f4-a890-631e63f19163", "classical", "Whisperings 独奏钢琴", "纯钢琴独奏与疗愈旋律"),
    ("040fa36f-0ddf-4a56-95eb-73af08bd509c", "classical", "Greek Classical 320k", "希腊古典音乐高清广播"),
    ("af0682ee-3a81-40d6-b474-70e3f2ce5468", "classical", "瑞典广播 P2", "瑞典古典、歌剧与爵士公共广播"),
    ("4ad5bdc7-01e5-47c9-a1f9-751671b4707e", "pop", "Capital UK", "英国 Capital 当代热门流行"),
    ("c6c204d3-3ffd-4e85-b0f9-29bf6de7ddf4", "pop", "Absolute Radio 80s", "英国 80 年代流行与摇滚"),
    ("141e0cdb-5e31-40ad-955d-2c2c006c30b8", "pop", "Absolute Radio 90s", "英国 90 年代英伦流行与摇滚"),
    ("1bfae443-4fa5-45ed-92a5-8aecd6a70756", "pop", "Greatest Hits Radio", "英国经典金曲连播"),
    ("9f6625fe-b0a4-4f27-a876-fe53d7460226", "pop", "Magic FM 80s Hits", "英国 80 年代金曲精选"),
    ("52b80cd2-f52a-47b6-b293-9d666489c36e", "pop", "ABBA Radio", "70/80 年代欧陆流行与迪斯科金曲"),
    ("4f11fb5d-ecd1-4808-a5be-fa9342e901a1", "pop", "Italo Disco", "80 年代欧陆 Italo Disco 舞曲"),
    ("42c0308b-908d-4243-92e5-05d658ecb781", "world", "KEXP 90.3 FM", "西雅图独立音乐名台，现场演出与新歌发现"),
    ("1651c32f-55d8-4429-995d-872ea0dcf520", "world", "Worldwide FM", "伦敦全球独立、跨界与爵士精选，320k AAC"),
    ("a96f83d1-d225-4eda-91cd-1a99dc230032", "world", "Alem FM", "土耳其古典与融合音乐广播"),
    ("a2eaae1f-2471-49ef-9e9c-0fc303f5c4b7", "world", "The Current 89.3", "美国明尼苏达独立音乐与另类摇滚"),
    ("21a282be-44f4-4b8e-aae9-b4c2041af4a5", "world", "Radio Paradise 世界音乐", "非商业电台精选世界音乐与跨界佳作"),
    ("648b2abd-92a0-11e9-a605-52543be04c81", "world", "Dance Wave!", "电子舞曲与浩室精选"),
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
        stations.append(st)

    if args.probe:
        def check_stream(st):
            err = ""
            for _ in range(2):
                try:
                    probe(st["url"])
                    return True, ""
                except Exception as e:
                    err = str(e)[:50]
            return False, err

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            for st, (ok, err) in zip(stations, ex.map(check_stream, stations)):
                st["ok"] = ok
                if err:
                    warnings.append("%s: 流探测失败 %s" % (st["name"], err))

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
