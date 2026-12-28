#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_brief.py — 校验 AI 日报 Markdown 是否符合 references/template.md。

只做格式与结构校验，不判断内容真伪（真伪由人工与原文链接核验）。

用法：
    python3 validate_brief.py --file <简报路径> [--json]

退出码：0 = PASS，1 = FAIL
"""
import argparse
import json
import os
import re
import sys

CATEGORIES = [
    "AI 技术突破与研究进展",
    "行业动态与重大新闻",
    "企业与机构产品发布更新",
    "AI 政策法规变化",
    "学术前沿论文摘要",
]
NO_NEWS_MARK = ("无重大进展", "未能采集")
ABS_MIN, ABS_MAX = 80, 260          # 摘要字数容差区间
ITEMS_MIN, ITEMS_MAX = 3, 5         # 每类条目数


def split_items(section):
    """按 ### 切分条目，返回 [(title, body), ...]"""
    parts = re.split(r"^###\s+", section, flags=re.M)
    items = []
    for p in parts[1:]:
        lines = p.strip().splitlines()
        title = lines[0].strip() if lines else ""
        items.append((title, "\n".join(lines[1:])))
    return items


def get_summary(body):
    m = re.search(r"\*\*摘要\*\*[：:]\s*(.+?)(?:\n\s*-\s*\*\*|\n##|\n###|$)", body, re.S)
    return re.sub(r"\s+", "", m.group(1)) if m else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    errors, warnings, stats = [], [], {}
    path = os.path.abspath(args.file)

    if not os.path.isfile(path):
        print("[FAIL] 文件不存在: %s" % path, file=sys.stderr)
        sys.exit(1)

    with open(path, encoding="utf-8") as f:
        text = f.read()
    lines = text.splitlines()

    # 1) 标题行
    if not lines or not re.match(r"^#\s+AI\s*每日资讯简报", lines[0].strip()):
        errors.append("首行应为 '# AI 每日资讯简报 · YYYY-MM-DD'，实际: %r" % (lines[0][:60] if lines else ""))

    # 2) 采集窗口
    head = "\n".join(lines[:6])
    if "采集时间窗口" not in head:
        errors.append("缺少采集时间窗口说明（前 6 行内未找到『采集时间窗口』）")
    if "北京时间" not in head:
        warnings.append("采集窗口未标注『北京时间』")

    # 离线骨架模式识别：头部声明未能采集时，允许全篇 0 条
    is_skeleton = any(k in "\n".join(lines[:12]) for k in ("未能采集", "骨架模式"))
    if is_skeleton:
        warnings.append("识别为离线骨架模式：允许无条目，但须在回执说明失败原因")

    # 3) 五大类顺序
    positions = []
    for cat in CATEGORIES:
        m = re.search(r"^##\s+[一二三四五六七八九十]+[、.．]\s*" + re.escape(cat) + r"\s*$", text, re.M)
        if not m:
            m = re.search(r"^##\s*.*" + re.escape(cat), text, re.M)
        if not m:
            errors.append("缺少分类标题: %s" % cat)
            positions.append(None)
        else:
            positions.append(m.start())
    if all(p is not None for p in positions) and positions != sorted(positions):
        errors.append("五大分类顺序与规范不一致")

    # 4) 逐类校验条目
    total = 0
    sections = re.split(r"^##\s+", text, flags=re.M)
    for cat in CATEGORIES:
        sec = next((s for s in sections if re.match(r"[一二三四五六七八九十]+[、.．]\s*" + re.escape(cat), s.strip())), None)
        if sec is None:
            continue
        items = split_items("### " + sec.split("###", 1)[1]) if "###" in sec else []
        total += len(items)
        if not items:
            if any(k in sec for k in NO_NEWS_MARK):
                warnings.append("%s：0 条，已标注无结果（合规）" % cat)
            else:
                errors.append("%s：无条目且未标注『当日该类别无重大进展』" % cat)
            continue
        if not (ITEMS_MIN <= len(items) <= ITEMS_MAX):
            errors.append("%s：条目数 %d，应为 %d-%d 条" % (cat, len(items), ITEMS_MIN, ITEMS_MAX))
        for title, body in items:
            tag = "%s / %s" % (cat[:6], (title or "(无标题)")[:22])
            if not title:
                errors.append("%s：条目缺标题" % tag)
            if not re.search(r"\*\*来源\*\*", body):
                errors.append("%s：缺『来源』字段" % tag)
            if not re.search(r"\*\*发布时间\*\*", body):
                errors.append("%s：缺『发布时间』字段" % tag)
            if not re.search(r"\]\(https?://[^\s)]+\)", body):
                errors.append("%s：缺可点击原文链接" % tag)
            summary = get_summary(body)
            if not summary:
                errors.append("%s：缺『摘要』字段或摘要为空" % tag)
            elif not (ABS_MIN <= len(summary) <= ABS_MAX):
                warnings.append("%s：摘要 %d 字，建议 %d-%d 字" % (tag, len(summary), 100, 180))
            if cat == "AI 政策法规变化" and not re.search(r"[\u4e00-\u9fa5]{2,}(部|局|委|办|院|会|署)", body):
                warnings.append("%s：政策类未写明发布机关" % tag)

    stats["总条目数"] = total
    if total == 0:
        if is_skeleton:
            warnings.append("骨架模式下总条目数为 0（合规，但交付价值有限）")
        else:
            errors.append("全篇无任何条目")
    elif total < 5:
        warnings.append("总条目数仅 %d 条，覆盖度过低" % total)

    # 5) 结尾声明
    if "原文链接" not in text[-400:]:
        warnings.append("结尾缺少来源可回溯声明")

    verdict = "PASS" if not errors else "FAIL"
    payload = {
        "verdict": verdict,
        "file": path,
        "size_bytes": os.path.getsize(path),
        "stats": stats,
        "errors": errors,
        "warnings": warnings,
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("== 简报格式校验 ==")
        print("文件: %s (%d 字节)" % (path, payload["size_bytes"]))
        print("条目: %d 条" % total)
        for e in errors:
            print("[ERROR] %s" % e)
        for w in warnings:
            print("[WARN ] %s" % w)
        print("--")
        print("结论:", verdict)

    sys.exit(0 if verdict == "PASS" else 1)


if __name__ == "__main__":
    main()
