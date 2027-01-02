#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DNA ERP — Design Lint (UIE 2.0)
===============================
يفحص انزلاق الواجهة نحو التشتت مرة أخرى، ويقارن بمخطط أساس (baseline):
  1) ألوان ثابتة (hex/rgb) في CSS خارج ملف الرموز          — لا زيادة عن الأساس
  2) !important في CSS                                        — لا زيادة عن الأساس
  3) إيموجي كأيقونات في القوالب و JS                          — لا زيادة عن الأساس
  4) روابط CDN غير مثبّتة الإصدار في القوالب                  — صفر
  5) أنماط مضمّنة style= في القوالب                            — لا زيادة عن الأساس
  6) خطوط إدخال < 16px في CSS خاص بالجوال (قاعدة iOS)          — تحذير

الاستخدام:
  python scripts/design_lint.py            # فحص ومقارنة بالأساس
  python scripts/design_lint.py --update   # تحديث ملف الأساس بعد ترحيل مقصود
exit code: 0 نظيف · 1 انحدار · 2 ملف الأساس غير موجود
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE = os.path.join(ROOT, "scripts", "design_baseline.json")
TOKEN_FILES = {"static/uie/tokens.css"}
VENDOR_DIRS = ("static/libs/", "node_modules/", ".venv/", "static/vendor/")
IGNORED_EXT = (".min.js", ".min.css")

# قيمة لون ثابتة = ما يقع في قيمة إعلان (بعد `:` وقبل `;`/`}`)، لا أسماء معرّفات مثل #abc
DECL_VALUE_RE = re.compile(r":\s*((?!nth-|not\(|is\(|where\(|has\()[^;{}]*)")
HEX_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")
# rgb()/rgba() بخلفية ثابتة فقط؛ rgb(var(--x) / a) صيغة رموز مشروعة
RGB_RE = re.compile(r"\brgba?\((?!\s*var\()")
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]")
CDN_RE = re.compile(r'<(?:script|link)[^>]+(?:src|href)="https?://[^"]+"[^>]*>', re.I)
PINNED_RE = re.compile(r"@\d+\.\d+|@\d+/|/v?\d+\.\d+", re.I)
INPUT_FONT_RE = re.compile(r"(?:input|select|textarea)[^{]*\{[^}]*font-size:\s*(1[0-5]|0?\d)px", re.I | re.S)


def git_files():
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT,
                         capture_output=True, text=True).stdout
    return [f for f in out.splitlines() if f and not f.startswith(VENDOR_DIRS)]


def read(path):
    try:
        with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
            return fh.read()
    except (UnicodeDecodeError, OSError):
        return ""


def collect():
    m = {"hex_colors": 0, "rgb_colors": 0, "important": 0, "emoji": 0, "emoji_files": 0,
         "inline_styles": 0, "unpinned_cdn": 0, "small_input_fonts": 0}
    examples = {"unpinned_cdn": [], "emoji": []}
    for f in git_files():
        if f.endswith(IGNORED_EXT) or "/libs/" in f:
            continue
        if f.endswith(".css") and f not in TOKEN_FILES:
            s = read(f)
            s_nc = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
            m["hex_colors"] += sum(len(HEX_RE.findall(vm.group(1))) for vm in DECL_VALUE_RE.finditer(s_nc))
            m["rgb_colors"] += len(RGB_RE.findall(s_nc))
            m["important"] += s_nc.count("!important")
            m["small_input_fonts"] += len(INPUT_FONT_RE.findall(s_nc))
        elif f.endswith((".html", ".js")):
            s = read(f)
            n = len(EMOJI_RE.findall(s))
            if n:
                m["emoji"] += n
                m["emoji_files"] += 1
                if len(examples["emoji"]) < 8:
                    examples["emoji"].append(f"{f} ({n})")
            if f.endswith(".html"):
                m["inline_styles"] += len(re.findall(r'\sstyle="', s))
                for tag in CDN_RE.findall(s):
                    # تلميحات preconnect/dns-prefetch لا تُحمّل ملفاً (ليست CDN غير مثبّت)
                    if 'rel="preconnect"' in tag or 'rel="dns-prefetch"' in tag:
                        continue
                    if not PINNED_RE.search(tag):
                        m["unpinned_cdn"] += 1
                        examples["unpinned_cdn"].append(f"{f}: {tag[:90]}")
    return m, examples


def main():
    m, ex = collect()
    rows = [("hex colors (CSS, outside tokens)", "hex_colors", m["hex_colors"]),
            ("rgb()/rgba() (CSS, outside tokens)", "rgb_colors", m["rgb_colors"]),
            ("!important (CSS)", "important", m["important"]),
            ("emoji as icons (html/js)", "emoji", m["emoji"]),
            ("files with emoji", "emoji_files", m["emoji_files"]),
            ("inline style= (html)", "inline_styles", m["inline_styles"]),
            ("unpinned CDN tags (html)", "unpinned_cdn", m["unpinned_cdn"])]
    print("DNA ERP — Design Lint")
    print("-" * 56)

    if "--update" in sys.argv:
        with open(BASELINE, "w", encoding="utf-8") as fh:
            json.dump({k: m[k] for _, k, _ in rows}, fh, ensure_ascii=False, indent=2)
        print("Baseline updated →", os.path.relpath(BASELINE, ROOT))
        return 0

    if not os.path.exists(BASELINE):
        print("No baseline. Run with --update first.")
        return 2
    base = json.load(open(BASELINE, encoding="utf-8"))

    failed = False
    for label, key, val in rows:
        b = base.get(key, 0)
        hard_limit = key == "unpinned_cdn"
        status = "OK " if val <= b and not (hard_limit and val > 0) else "FAIL"
        if status == "FAIL":
            failed = True
        arrow = "=" if val == b else ("↓" if val < b else "↑")
        print(f"[{status}] {label:<40} {val:>6} {arrow} baseline {b}")
    print("-" * 56)
    print(f"[INFO] input/select/textarea font-size <16px rules in CSS: {m['small_input_fonts']} "
          f"(mobile shell enforces 16px; migrate module rules to tokens)")
    for k in ("unpinned_cdn", "emoji"):
        if ex[k]:
            print(f"  examples ({k}):")
            for e in ex[k][:6]:
                print("   -", e)
    print("Design lint:", "REGRESSED" if failed else "clean")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
