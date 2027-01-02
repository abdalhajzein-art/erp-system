#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DNA ERP — Design Migrate: تحويل القيم اللونية الثابتة في CSS الوحدات إلى رموز
النظام (static/uie/tokens.css) — المرحلة 5 (Design System Migration).

يعمل على مستوى الإعلان (الخاصية: القيمة) داخل كل قاعدة، لأن المعنى الدلالي
للون يعتمد على خاصيته:
  color:            → نص (text-primary / secondary / muted / disabled / on-brand)
  background*:      → سطح (surface-*) أو تمييز/حالة (accent-*, success/danger/warning)
  border*/outline*: → حد (border-*) أو تمييز/حالة
  box-shadow:       → الأسود rgb(var(--shadow-rgb) / a)، والشفاف الأبيض صبغة تباين

العائلات تُصنَّف بـ HSL: أبيض/أسود/رمادي داكن/رمادي متوسط/رمادي فاتح/أزرق/
سماوي/بنفسجي/أخضر/أحمر/كهرماني/وردي/سليت. القيم ذات الشفافية تصير
color-mix(in srgb, var(--token) N%, transparent). نص أبيض فوق خلفية تمييز أو
حالة يصير «نصًا على اللون» (text-on-brand). ما لا يُصنَّف يُترك ويُبلَّغ عنه.

الاستخدام (من جذر المستودع):
  python scripts/design_migrate.py                              # تقرير فقط
  python scripts/design_migrate.py --apply                      # كل ملفات CSS
  python scripts/design_migrate.py --apply path/a.css path/b.css
  python scripts/design_migrate.py --apply --strip-important ...  # + إزالة !important من إعلانات الألوان
"""
import colorsys
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN_FILES = {"static/uie/tokens.css"}
VENDOR_PREFIXES = ("static/libs/", "node_modules/", ".venv/", "static/vendor/")

HEX_RE = re.compile(r"#([0-9a-fA-F]{3,8})\b")
RGBA_RE = re.compile(r"\brgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*(?:,\s*([\d.]+)\s*)?\)")
RULE_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")
COLOR_DECL_RE = re.compile(r"^(\s*)(-{0,2}[a-zA-Z][a-zA-Z-]*)\s*:\s*(.*?)\s*(!important)?\s*$", re.S)
# أسماء قديمة كانت تُعاد تعريفها محليًا في الوحدات بقيم ثابتة؛ الرموز العامة تغني عنها
LEGACY_LOCAL_TOKENS = {"--bg", "--bg-card", "--bg-hover", "--bg-soft", "--border", "--border-soft", "--text", "--text-soft", "--accent", "--accent-soft", "--radius"}

TEXT_PROPS = ("color", "caret-color", "-webkit-text-fill-color")
BG_PROPS = ("background", "background-color", "background-image")
BORDER_PROPS = ("border", "border-color", "border-width", "border-top", "border-bottom", "border-left",
                "border-right", "border-inline", "border-block", "border-inline-start", "border-inline-end",
                "border-block-start", "border-block-end", "outline", "outline-color",
                "border-top-color", "border-bottom-color", "border-left-color", "border-right-color",
                "column-rule", "column-rule-color", "text-decoration-color", "text-decoration")
SHADOW_PROPS = ("box-shadow", "text-shadow", "filter", "scrollbar-color")
COLOR_PROPS = TEXT_PROPS + BG_PROPS + BORDER_PROPS + SHADOW_PROPS
ON_BRAND_MARKERS = ("--accent", "--success-fg", "--danger-fg", "--warning-fg", "--info-fg", "--brand-")


def git_css_files():
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT,
                         capture_output=True, text=True).stdout
    return [f for f in out.splitlines()
            if f.endswith(".css") and f not in TOKEN_FILES and not f.startswith(VENDOR_PREFIXES)
            and "/libs/" not in f and not f.endswith(".min.css")]


def hex_to_rgba(value):
    value = value.lower()
    if len(value) in (3, 4):
        value = "".join(ch * 2 for ch in value)
    r, g, b = int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)
    a = int(value[6:8], 16) / 255 if len(value) == 8 else 1.0
    return r, g, b, a


def classify(r, g, b):
    """يعيد (عائلة, L)."""
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    hue = h * 360
    if s < 0.09:
        if l >= 0.93:
            return "white", l
        if l <= 0.07:
            return "black", l
        if l <= 0.26:
            return "dark-grey", l
        if l <= 0.6:
            return "mid-grey", l
        return "light-grey", l
    if 200 <= hue < 250 and s < 0.35:
        return "slate", l
    if hue < 15 or hue >= 345:
        return "red", l
    if hue < 55:
        return "amber", l
    if hue < 90:
        return "lime", l
    if hue < 165:
        return "green", l
    if hue < 190:
        return "teal", l
    if hue < 250:
        return "blue", l
    if hue < 275:
        return "indigo", l
    if hue < 300:
        return "violet", l
    return "pink", l


def mix(token, alpha):
    pct = round(alpha * 100)
    return f"color-mix(in srgb, var({token}) {pct}%, transparent)"


def token_for(family, lightness, prop, alpha):
    """يعيد رمزًا دلاليًا أو None."""
    is_text = prop in TEXT_PROPS
    is_bg = prop in BG_PROPS
    is_border = prop in BORDER_PROPS

    if family == "white":
        if is_text:
            return "--text-primary"
        if is_bg and alpha == 1:
            return "--surface-card"
        if is_border:
            return "--border-strong"
        return None
    if family == "black":
        if is_text:
            return "--text-primary"
        if is_bg and alpha == 1:
            return "--surface-base"
        return None
    if family == "slate" and alpha < 1 and not is_text:
        # حدود وأشرطة تمرير شفافة بلون سليت = درجة من نص خافت (تحافظ على الشفافية نفسها)
        return "--text-muted"
    if family in ("dark-grey", "slate"):
        if is_text:
            return "--text-disabled" if lightness < 0.3 else "--text-primary"
        if is_bg:
            if lightness <= 0.06:
                return "--surface-base"
            if lightness <= 0.12:
                return "--surface-raised"
            if lightness <= 0.2:
                return "--surface-card"
            return "--surface-hover"
        if is_border:
            return "--border-default" if lightness <= 0.2 else "--border-strong"
        return None
    if family in ("mid-grey", "light-grey"):
        if is_text:
            if lightness <= 0.45:
                return "--text-disabled"
            if lightness <= 0.65:
                return "--text-muted"
            return "--text-secondary"
        if is_bg:
            return "--surface-hover" if lightness <= 0.45 else "--surface-sunken"
        if is_border:
            return "--border-strong" if lightness <= 0.6 else "--border-default"
        return None

    accent = {
        "blue": "--accent", "teal": "--accent-cyan", "indigo": "--accent-indigo", "violet": "--accent-indigo",
        "green": "--success-fg", "lime": "--success-fg", "red": "--danger-fg", "pink": "--danger-fg",
        "amber": "--warning-fg",
    }[family]
    # لون داكن مشبع (كحلي/أخضر داكن…) كخلفية أو حد = سطح/حد، لا لون تمييز ساطع
    if lightness < 0.22:
        if is_bg:
            if lightness <= 0.06:
                return "--surface-base"
            if lightness <= 0.12:
                return "--surface-raised"
            if lightness <= 0.18:
                return "--surface-card"
            return "--surface-hover"
        if is_border:
            return "--border-default" if lightness <= 0.2 else "--border-strong"
        if is_text:
            # نص داكن فوق زر تمييز ساطع (عادةً)؛ يُستبدل بـ text-primary إن لم توجد خلفية تمييز
            return "--text-on-accent"
        return accent
    if is_text or is_border or is_bg:
        return accent
    return None


def semantic_for_custom_prop(name, family, lightness):
    """خاصية مخصصة (--xxx): يُستدل على معناها من اسمها ثم من إضاءة اللون."""
    n = name.lower()
    if any(k in n for k in ("text", "fg", "color", "ink", "label")):
        return "color"
    if any(k in n for k in ("border", "brd", "line", "ring", "outline", "stroke")):
        return "border-color"
    if any(k in n for k in ("bg", "surface", "card", "panel", "elev", "well", "shade", "scrim")):
        return "background-color"
    if any(k in n for k in ("shadow", "glow")):
        return "box-shadow"
    # بلا تلميح: الداكن سطح والفاتح غير المشبع نص
    if family in ("white", "black", "dark-grey", "slate", "mid-grey", "light-grey") or lightness < 0.3:
        return "background-color" if lightness <= 0.6 else "color"
    return "color"


class Report:
    def __init__(self):
        self.replaced = 0
        self.unmapped = {}
        self.important_dropped = 0
        self.local_tokens_dropped = 0


def convert_value(value, prop, report):
    if "url(" in value:
        return value

    def emit(r, g, b, a, raw):
        family, lightness = classify(r, g, b)
        if prop == "scrollbar-color" and family == "slate" and a < 1:
            report.replaced += 1
            return mix("--text-muted", a)
        if prop in SHADOW_PROPS and family == "black":
            report.replaced += 1
            return f"rgb(var(--shadow-rgb) / {a:g})" if a < 1 else "rgb(var(--shadow-rgb))"
        if family == "white" and a < 1 and prop not in TEXT_PROPS:
            # صبغة بيضاء شفافة فوق سطح داكن = تباين خفيف؛ في الوضع الفاتح تصير داكنة
            report.replaced += 1
            return mix("--text-primary", a)
        if family == "black" and a < 1 and prop not in SHADOW_PROPS:
            report.replaced += 1
            return mix("--scrim", a / 0.6) if a <= 0.6 else mix("--scrim", 1)
        token = token_for(family, lightness, prop, a)
        if token is None and prop in SHADOW_PROPS and family not in ("white", "black", "dark-grey", "mid-grey", "light-grey"):
            # توهّج ملوّن (box-shadow بلون التمييز/الحالة)
            token = token_for(family, lightness, "color", a)
        if token is None:
            report.unmapped[raw.lower()] = report.unmapped.get(raw.lower(), 0) + 1
            return raw
        # خلفية فاتحة جدًا من عائلة ملوّنة = صبغة رقيقة لا لون صريح
        tinted = prop in BG_PROPS and family not in ("white", "black", "dark-grey", "mid-grey", "light-grey", "slate") \
            and lightness >= 0.8 and a == 1
        report.replaced += 1
        if a < 1:
            return mix(token, a)
        if tinted:
            return f"color-mix(in srgb, var({token}) 14%, var(--surface-card))"
        return f"var({token})"

    def repl_hex(m):
        r, g, b, a = hex_to_rgba(m.group(1))
        return emit(r, g, b, a, m.group(0))

    def repl_rgb(m):
        r, g, b = int(m.group(1)), int(m.group(2)), int(m.group(3))
        a = 1.0 if m.group(4) is None else float(m.group(4))
        return emit(r, g, b, a, m.group(0))

    parts = re.split(r"(var\([^)]*\)|color-mix\([^)]*\))", value)
    out = []
    for part in parts:
        if part.startswith(("var(", "color-mix(")):
            out.append(part)
            continue
        part = HEX_RE.sub(repl_hex, part)
        part = RGBA_RE.sub(repl_rgb, part)
        out.append(part)
    return "".join(out)


def token_names():
    """أسماء الرموز المعرّفة في tokens.css (لإزالة القيم الاحتياطية داخل var())."""
    names = set()
    with open(os.path.join(ROOT, "static", "uie", "tokens.css"), encoding="utf-8") as fh:
        for m in re.finditer(r"^\s*(--[a-zA-Z0-9-]+)\s*:", fh.read(), re.M):
            names.add(m.group(1))
    return names


FALLBACK_RE = re.compile(r"var\((--[a-zA-Z0-9-]+)\s*,\s*(?:#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\))\s*\)")


def migrate_css(text, report, strip_important=False, known_tokens=None):
    known_tokens = known_tokens if known_tokens is not None else token_names()

    def repl_rule(m):
        selector, body = m.group(1), m.group(2)
        if selector.strip().startswith("@"):
            return m.group(0)
        decls = body.split(";")
        converted = []
        for decl in decls:
            comment = ""
            cm = re.match(r"^(\s*(?:/\*.*?\*/\s*)+)(.*)$", decl, re.S)
            if cm:
                comment, decl = cm.group(1), cm.group(2)
            dm = COLOR_DECL_RE.match(decl)
            if not dm:
                converted.append(comment + decl)
                continue
            lead, prop, value, important = dm.group(1), dm.group(2), dm.group(3), dm.group(4)
            if prop in LEGACY_LOCAL_TOKENS:
                report.local_tokens_dropped += 1
                continue   # حذف: الرمز العام هو المصدر
            if prop.startswith("--"):
                # خاصية مخصصة: معناها من اسمها (bg/text/border) لا من خاصية الاستخدام
                r2, g2, b2, _ = first_literal_color(value)
                semantic = semantic_for_custom_prop(prop, *classify(r2, g2, b2)) if r2 is not None else "color"
                new_value = convert_value(value, semantic, report)
                if important and strip_important:
                    important = None
                    report.important_dropped += 1
            elif prop.lower() in COLOR_PROPS:
                new_value = convert_value(value, prop.lower(), report)
                if important and strip_important:
                    important = None
                    report.important_dropped += 1
            else:
                new_value = value
            converted.append(comment + f"{lead}{prop}: {new_value}" + (" !important" if important else ""))
        new_body = ";".join(converted)

        # نص أبيض فوق خلفية تمييز/حالة صريحة = «نص على اللون» (الصبغات والحدود لا تُعدّ)
        solid_on_brand = any(
            dm and dm.group(2) in BG_PROPS and "color-mix" not in dm.group(3)
            and any(marker in dm.group(3) for marker in ON_BRAND_MARKERS)
            for dm in (COLOR_DECL_RE.match(decl) for decl in converted)
        )
        if solid_on_brand:
            new_body = re.sub(r"(?<![\w-])(color:\s*)var\(--text-primary\)", r"\1var(--text-on-brand)", new_body)
        else:
            # لا خلفية تمييز صريحة → النص الداكن المشبع نص أساسي عادي
            new_body = re.sub(r"var\(--text-on-accent\)", "var(--text-primary)", new_body)
        # القيم الاحتياطية داخل var() لرموز معرّفة أصلًا في tokens.css زائدة
        new_body = FALLBACK_RE.sub(lambda fm: f"var({fm.group(1)})" if fm.group(1) in known_tokens else fm.group(0), new_body)
        return f"{selector}{{{new_body}}}"

    return RULE_RE.sub(repl_rule, text)


def first_literal_color(value):
    """يعيد (r, g, b, a) لأول لون ثابت في القيمة أو (None,)*4."""
    m = HEX_RE.search(value)
    if m:
        return hex_to_rgba(m.group(1))
    m = RGBA_RE.search(value)
    if m:
        return int(m.group(1)), int(m.group(2)), int(m.group(3)), 1.0 if m.group(4) is None else float(m.group(4))
    return None, None, None, None


def migrate_file(path, apply=False, strip_important=False):
    full = path if os.path.isabs(path) else os.path.join(ROOT, path)
    with open(full, encoding="utf-8") as fh:
        original = fh.read()
    report = Report()
    migrated = migrate_css(original, report, strip_important)
    if apply and migrated != original:
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(migrated)
    return report


def main():
    apply = "--apply" in sys.argv
    strip = "--strip-important" in sys.argv
    files = [a for a in sys.argv[1:] if not a.startswith("--")] or git_css_files()
    total = dropped = 0
    unmapped_all = {}
    for path in files:
        report = migrate_file(path, apply=apply, strip_important=strip)
        if report.replaced or report.important_dropped:
            print(f"{report.replaced:5d} replaced  {report.important_dropped:4d} !important dropped  "
                  f"{report.local_tokens_dropped:3d} local tokens dropped  {path}")
            total += report.replaced
            dropped += report.important_dropped
        for k, v in report.unmapped.items():
            unmapped_all[k] = unmapped_all.get(k, 0) + v
    print("-" * 70)
    print(f"{'applied' if apply else 'dry-run'}: {total} color replacements, {dropped} !important dropped")
    if unmapped_all:
        print("unmapped colors (left as-is, review manually):")
        for k, v in sorted(unmapped_all.items(), key=lambda kv: -kv[1])[:50]:
            print(f"   {v:4d}  {k}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
