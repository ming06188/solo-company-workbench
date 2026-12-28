#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cloud daily update entry point: AI brief -> GitHub trending -> static page build."""
import datetime as dt
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
TZ = dt.timezone(dt.timedelta(hours=8))


def run(script, *extra):
    print("\n=== %s ===" % script, flush=True)
    try:
        res = subprocess.run([sys.executable, os.path.join(ROOT, script)] + list(extra),
                             cwd=ROOT, text=True, capture_output=True, timeout=300)
        if res.stdout:
            print(res.stdout.strip(), flush=True)
        if res.stderr:
            print(res.stderr.strip(), file=sys.stderr, flush=True)
        print("-> exit=%d" % res.returncode, flush=True)
        return res.returncode
    except Exception as e:
        print("WARN: %s failed: %s" % (script, e), flush=True)
        return 1


def main():
    today = dt.datetime.now(TZ).strftime("%Y-%m-%d")
    print("Daily update start: %s (Beijing)" % today, flush=True)
    rc_news = run("fetch_ai_news.py", "--date", today)
    if rc_news != 0:
        print("WARN: today's brief failed validation; build.py will keep the last valid brief", flush=True)
    rc_gh = run("fetch_github.py")
    if rc_gh != 0:
        print("WARN: GitHub collector failed; build.py will keep the last cache", flush=True)
    rc_radio = run("fetch_radio.py")
    if rc_radio != 0:
        print("WARN: radio collector failed; build.py will keep the last cache", flush=True)
    rc_build = run("build.py", "--date", today, "--skip-gh")
    if rc_build != 0:
        print("ERROR: build failed", flush=True)
        sys.exit(1)
    print("\nDaily update finished OK.", flush=True)


if __name__ == "__main__":
    main()
