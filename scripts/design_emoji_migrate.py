#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DNA ERP — Design Emoji Migrate: استبدال الإيموجي المستخدمة كأيقونات بأيقونات النظام
(`<span class="uie-icon uie-icon-sm" data-icon="…"></span>`) — المرحلة 5.

الاستبدال محافظ: لا يُمسّ إلا الإيموجي الواقعة في **محتوى عنصر HTML** (بين `>` و`<`)،
في القوالب خارج كتل script/style وتعبيرات Jinja `{{ }}`/`{% %}` وخصائص الوسوم،
وفي ملفات JS فقط داخل مقاطع HTML (سلاسل قوالب). ما لا يُصنَّف في خريطة icons.js
يُترك ويُبلَّغ عنه. الأيقونات تُملأ تلقائيًا عبر UIE.hydrateIcons (MutationObserver).

الاستخدام (من جذر المستودع):
  python scripts/design_emoji_migrate.py                 # تقرير فقط
  python scripts/design_emoji_migrate.py --apply         # كل القوالب وملفات JS
  python scripts/design_emoji_migrate.py --apply path/a.html path/b.js
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICONS = os.path.join(ROOT, "static", "uie", "icons.js")
VENDOR_PREFIXES = ("static/libs/", "node_modules/", ".venv/", "static/vendor/")
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]\uFE0F?")
ICON_SPAN = '<span class="uie-icon uie-icon-sm" data-icon="%s"></span>'


def load_map():
    """يقرأ EMOJI_MAP من static/uie/icons.js (المصدر الواحد للخريطة)."""
    src = open(ICONS, encoding="utf-8").read()
    block = src[src.index("const EMOJI_MAP = {"):]
    block = block[: block.index("};")]
    mapping = {}
    for key, name in re.findall(r'"((?:\\u\{[0-9A-Fa-f]+\}|\\u[0-9A-Fa-f]{4}|[^"\\])+)?"\s*:\s*"([a-z0-9-]+)"', block):
        chars = ""
        for tok in re.finditer(r"\\u\{([0-9A-Fa-f]+)\}|\\u([0-9A-Fa-f]{4})|([^\\])", key):
            if tok.group(1):
                chars += chr(int(tok.group(1), 16))
            elif tok.group(2):
                chars += chr(int(tok.group(2), 16))
            else:
                chars += tok.group(3)
        mapping[chars] = name
    return mapping


def git_files():
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT,
                         capture_output=True, text=True).stdout
    return [f for f in out.splitlines()
            if f.endswith((".html", ".js")) and not f.startswith(VENDOR_PREFIXES)
            and "/libs/" not in f and not f.endswith(".min.js") and not f.endswith("icons.js")]


def in_jinja(text, pos):
    """هل الموضع داخل {{ }} أو {% %} أو {# #}؟"""
    last_open = max(text.rfind("{{", 0, pos), text.rfind("{%", 0, pos), text.rfind("{#", 0, pos))
    if last_open < 0:
        return False
    last_close = max(text.rfind("}}", 0, pos), text.rfind("%}", 0, pos), text.rfind("#}", 0, pos))
    return last_open > last_close


def in_raw_block(text, pos):
    """داخل <script>/<style>/<textarea>/<pre>/<code>؟"""
    for tag in ("script", "style", "textarea", "pre", "code"):
        o = text.rfind("<" + tag, 0, pos)
        if o < 0:
            continue
        c = text.find("</" + tag, o)
        if c < 0 or c > pos:
            return True
    return False


def in_tag(text, pos):
    """داخل وسم (بين `<` و`>`)؟"""
    lt = text.rfind("<", 0, pos)
    gt = text.rfind(">", 0, pos)
    return lt > gt


def migrate_html(text, mapping, report):
    out, last = [], 0
    for m in EMOJI_RE.finditer(text):
        pos = m.start()
        if in_raw_block(text, pos) or in_tag(text, pos) or in_jinja(text, pos):
            continue
        name = mapping.get(m.group(0)) or mapping.get(m.group(0).rstrip("\uFE0F"))
        if not name:
            report.unmapped[m.group(0)] = report.unmapped.get(m.group(0), 0) + 1
            continue
        out.append(text[last:pos])
        out.append(ICON_SPAN % name)
        last = m.end()
        report.replaced += 1
    out.append(text[last:])
    return "".join(out)


def icon_span(name, quote):
    return f'<span class={quote}uie-icon uie-icon-sm{quote} data-icon={quote}{name}{quote}></span>'


def migrate_js(text, mapping, report):
    """في JS: فقط داخل مقطع HTML (بين `>` و`<` في السطر نفسه)، مع اختراع علامات
    التنصيص المعاكسة لعلامات السلسلة المحيطة حتى لا تنكسر السلسلة."""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        def repl(m):
            pos = m.start()
            gt = line.rfind(">", 0, pos)
            lt = line.find("<", pos)
            if gt < 0 or lt < 0:
                report.unmapped[m.group(0)] = report.unmapped.get(m.group(0), 0) + 1
                return m.group(0)
            name = mapping.get(m.group(0)) or mapping.get(m.group(0).rstrip("\uFE0F"))
            if not name:
                report.unmapped[m.group(0)] = report.unmapped.get(m.group(0), 0) + 1
                return m.group(0)
            before = line[:pos]
            in_double = len(re.findall(r'(?<!\\)"', before)) % 2 == 1
            in_single = len(re.findall(r"(?<!\\)'", before)) % 2 == 1
            quote = "'" if in_double else ('"' if in_single else '"')
            report.replaced += 1
            return icon_span(name, quote)
        lines[i] = EMOJI_RE.sub(repl, line)
    return "\n".join(lines)


class Report:
    def __init__(self):
        self.replaced = 0
        self.unmapped = {}


def migrate_file(path, mapping, apply=False):
    full = path if os.path.isabs(path) else os.path.join(ROOT, path)
    with open(full, encoding="utf-8") as fh:
        original = fh.read()
    report = Report()
    migrated = migrate_html(original, mapping, report) if full.endswith(".html") else migrate_js(original, mapping, report)
    if apply and migrated != original:
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(migrated)
    return report


def main():
    apply = "--apply" in sys.argv
    files = [a for a in sys.argv[1:] if not a.startswith("--")] or git_files()
    mapping = load_map()
    total, unmapped_all = 0, {}
    for path in files:
        report = migrate_file(path, mapping, apply=apply)
        if report.replaced:
            print(f"{report.replaced:4d} replaced  {path}")
            total += report.replaced
        for k, v in report.unmapped.items():
            unmapped_all[k] = unmapped_all.get(k, 0) + v
    print("-" * 70)
    print(f"{'applied' if apply else 'dry-run'}: {total} emoji replaced with data-icon")
    if unmapped_all:
        print("left in place (not in EMOJI_MAP, or outside element content):")
        for k, v in sorted(unmapped_all.items(), key=lambda kv: -kv[1])[:40]:
            print(f"   {v:4d}  {k!r}  U+{ord(k[0]):04X}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
