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

    # 第二批 25 台（全部实测 HTTPS 音频流可播放）
    ("94de57d1-542a-46b8-8e18-d97517d93f99", "cn", "清晨音乐台", "华语流行与清晨舒缓歌曲"),
    ("d3eda505-e9d9-4c43-bb42-dae83d9566f6", "cn", "江苏经典流行音乐广播", "华语经典流行金曲"),
    ("0c2da55a-4ea0-45a6-b3a9-b8281dca1b2f", "cn", "上海经典音乐广播 FM94.7", "上海经典流行与怀旧金曲"),
    ("9f746b61-16e5-4d0b-b9b9-5ff985ff85b1", "cn", "AsiaFM 亚洲经典台", "亚洲华语经典歌曲"),
    ("7078d270-62b8-49c3-a729-ad325d60d29c", "cn", "SBS PopAsia", "澳洲 SBS 亚洲流行：华语、粤语与日韩流行"),

    ("c1484aa5-b758-47a1-b098-69db58d6fb78", "chill", "I Love Chillhop", "Chillhop 与 LoFi Hip Hop，适合学习码字"),
    ("5886456b-6ed3-40c8-a2c4-4167793d225b", "chill", "Ambient Sleeping Pill", "安静氛围环境音，助眠与放松"),
    ("e44b3091-c21e-435a-aaef-88bbbe2a6ce5", "chill", "Hunter.FM Lo-Fi", "LoFi 节拍频道"),
    ("29c8c2aa-06e5-414f-ae4a-b15dc5589186", "chill", "Chillwave Radio", "舒缓 Chillwave 与轻电子"),
    ("9467b580-dd8b-44d6-b99a-6ac688a50786", "chill", "ISEKOI Radio · Chill Zone", "法国慵懒电子与 Chill Zone"),

    ("518d02e0-9301-4358-bf25-4ed57372fd2d", "jazz", "Instrumental Jazz", "纯器乐爵士，无打扰背景音"),
    ("3b7e1d08-c979-40c1-9466-05db99ec72c0", "jazz", "上海丽都 1940s 老歌电台", "老上海时代曲与复古爵士"),
    ("34a15ee8-a71b-4004-8fce-83650b46af66", "jazz", "100% ACID JAZZ", "酸爵士、放克与器乐融合"),
    ("360bb528-cea3-4e8e-84c6-3970c55bda71", "jazz", "Funk the Planet", "迪斯科放克、灵魂乐与 Future Funk"),
    ("fc1d4165-28ef-465e-96e9-77f0b24b5361", "jazz", "Radio Motown", "摩城唱片经典灵魂乐与放克"),

    ("29010f42-faef-4a9e-b15c-3ad1613b45cb", "classical", "BR-Klassik", "巴伐利亚广播古典音乐台"),
    ("2babf29a-811c-4a51-93c3-9f3531ef2e97", "classical", "Classic FM Calm", "英国 Classic FM 舒缓古典频道"),
    ("ffd351fe-219e-4c6e-b14f-9c2e02fbe45e", "classical", "Klassik Radio Live", "德国 Klassik Radio 古典直播"),
    ("a96f83d1-d225-4eda-91cd-1a99dc230032", "classical", "Alem FM", "土耳其古典音乐广播"),

    ("98b22cd2-0ec8-4bb1-a5f6-f168de7548b5", "pop", "Retro Rádió", "匈牙利 80/90 年代复古流行与摇滚"),
    ("87906f1e-5f82-4b86-9865-69e8eab8a69a", "pop", "OLDIE ANTENNE", "德国 60-90 年代金曲连播"),
    ("4ad5bdc7-01e5-47c9-a1f9-751671b4707e", "pop", "Capital UK", "英国 Capital 当代热门流行"),

    ("1e13ed4e-daa9-4728-8550-e08d89c1c8e7", "world", "FM4 ORF", "奥地利 FM4 另类、电子与独立音乐"),
    ("6623c04a-8c8d-4ef7-aa6a-d14361fbb0be", "world", "Virgin Radio Italy", "意大利 Virgin Radio 独立与摇滚"),
    ("1bca74bf-82e7-4631-87b6-1e96be3bae43", "world", "Sound Up Station", "日本独立音乐与 J-Pop"),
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
