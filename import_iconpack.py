#!/usr/bin/env python3
"""
HyperOS V4.2 Smart Icon Pack Importer (Multi-Source: CN Perfect Icons + iOS 26 Liquid Glass)
--------------------------------------------------------------------------------------------
Supports:
  1. Multi-source layered merging: e.g. Chinese Perfect Icons (`AOSP-Perfect-Icons` / `pzcn`
     Perfect Icons) as base layer + `SysAdminDoc/iOSIconPack` (`--era ios26`) as high-priority
     system & Apple Liquid Glass override layer.
  2. Preserves activity-specific MIUI icons (e.g. `com.android.contacts.activities.PeopleActivity`
     vs `TwelveKeyDialer`), fixes `com.max.xiaoheihe`, safely skips non-PNG when Pillow is absent,
     and preserves an already-populated `icons` archive unless explicitly overwritten.
  3. Parses plain-text `appfilter.xml`, `component-map.json`, AND compiled Android binary XML (AXML)
     string pools inside `.apk` icon packs.
"""

import argparse
import io
import json
import os
import re
import struct
import zipfile
import xml.etree.ElementTree as ET

try:
    from PIL import Image
    import numpy as np
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

ROOT = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.join(ROOT, "iconpack", "base")
DROP_DIR = os.path.join(ROOT, "iconpack", "drop_external_icons_here")
BUILTIN_DIR = os.path.join(ROOT, "iconpack", "builtin_ios_optional")
OUT_ICONS = os.path.join(ROOT, "ksu-module", "system", "product", "media", "theme", "default", "icons")

DYNAMIC_OVERRIDE_PACKAGES = [
    "com.android.deskclock",
    "com.android.calendar",
    "com.android.settings",
    "com.miui.gallery",
    "com.miui.securitycenter",
    "com.android.fileexplorer",
    "com.miui.notes",
    "com.miui.weather2",
    "com.android.thememanager",
    "com.miui.calculator",
]

FANCY_STATIC_MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<Icon version="1" frameRate="0" width="192" height="192" screenWidth="1080" useVariableUpdater="none">
    <Image x="0" y="0" w="192" h="192" src="icon.png" />
</Icon>
"""

# Components where MIUI distinguishes icons by full activity name instead of package name alone
ACTIVITY_SPECIFIC_KEYS = {
    "com.android.contacts.activities.PeopleActivity",
    "com.android.contacts.activities.TwelveKeyDialer",
}

ALIAS_TO_PACKAGES = {
    "phone": ["com.android.contacts", "com.android.contacts.activities.TwelveKeyDialer", "com.android.incallui"],
    "dialer": ["com.android.contacts", "com.android.contacts.activities.TwelveKeyDialer", "com.android.incallui"],
    "call": ["com.android.contacts", "com.android.contacts.activities.TwelveKeyDialer", "com.android.incallui"],
    "电话": ["com.android.contacts", "com.android.contacts.activities.TwelveKeyDialer", "com.android.incallui"],
    "contacts": ["com.android.contacts.activities.PeopleActivity"],
    "通讯录": ["com.android.contacts.activities.PeopleActivity"],
    "messages": ["com.android.mms"],
    "message": ["com.android.mms"],
    "imessage": ["com.android.mms"],
    "sms": ["com.android.mms"],
    "mms": ["com.android.mms"],
    "短信": ["com.android.mms"],
    "camera": ["com.android.camera"],
    "相机": ["com.android.camera"],
    "photos": ["com.miui.gallery"],
    "photo": ["com.miui.gallery"],
    "gallery": ["com.miui.gallery"],
    "相册": ["com.miui.gallery"],
    "settings": ["com.android.settings"],
    "setting": ["com.android.settings"],
    "设置": ["com.android.settings"],
    "clock": ["com.android.deskclock"],
    "deskclock": ["com.android.deskclock"],
    "时钟": ["com.android.deskclock"],
    "calendar": ["com.android.calendar"],
    "日历": ["com.android.calendar"],
    "weather": ["com.miui.weather2"],
    "天气": ["com.miui.weather2"],
    "calculator": ["com.miui.calculator"],
    "计算器": ["com.miui.calculator"],
    "notes": ["com.miui.notes"],
    "note": ["com.miui.notes"],
    "备忘录": ["com.miui.notes"],
    "files": ["com.android.fileexplorer"],
    "file": ["com.android.fileexplorer"],
    "finder": ["com.android.fileexplorer"],
    "文件": ["com.android.fileexplorer"],
    "文件管理": ["com.android.fileexplorer"],
    "safari": ["com.android.browser"],
    "browser": ["com.android.browser"],
    "浏览器": ["com.android.browser"],
    "music": ["com.miui.player"],
    "applemusic": ["com.miui.player"],
    "音乐": ["com.miui.player"],
    "tv": ["com.miui.video"],
    "appletv": ["com.miui.video"],
    "video": ["com.miui.video"],
    "视频": ["com.miui.video"],
    "voicememos": ["com.android.soundrecorder"],
    "voicememo": ["com.android.soundrecorder"],
    "recorder": ["com.android.soundrecorder"],
    "录音": ["com.android.soundrecorder"],
    "appstore": ["com.xiaomi.market"],
    "store": ["com.xiaomi.market"],
    "market": ["com.xiaomi.market"],
    "应用商店": ["com.xiaomi.market"],
    "security": ["com.miui.securitycenter"],
    "passwords": ["com.miui.securitycenter"],
    "安全中心": ["com.miui.securitycenter"],
    "themes": ["com.android.thememanager"],
    "theme": ["com.android.thememanager"],
    "freeform": ["com.android.thememanager"],
    "主题": ["com.android.thememanager"],
    "compass": ["com.miui.compass"],
    "指南针": ["com.miui.compass"],
    "mail": ["com.android.email"],
    "wallet": ["com.mipay.wallet"],
    "home": ["com.xiaomi.smarthome"],
    "health": ["com.mi.health"],
    "wechat": ["com.tencent.mm"],
    "weixin": ["com.tencent.mm"],
    "微信": ["com.tencent.mm"],
    "qq": ["com.tencent.mobileqq"],
    "alipay": ["com.eg.android.AlipayGphone"],
    "支付宝": ["com.eg.android.AlipayGphone"],
    "bilibili": ["tv.danmaku.bili"],
    "bili": ["tv.danmaku.bili"],
    "douyin": ["com.ss.android.ugc.aweme"],
    "tiktok": ["com.ss.android.ugc.aweme"],
    "taobao": ["com.taobao.taobao"],
    "jd": ["com.jingdong.app.mall"],
    "zhihu": ["com.zhihu.android"],
    "github": ["com.github.android"],
    "termux": ["com.termux"],
    "chatgpt": ["com.openai.chatgpt"],
    "gemini": ["com.google.android.apps.bard"],
    "deepseek": ["com.deepseek.chat"],
    "cloudmusic": ["com.netease.cloudmusic"],
    "qqmusic": ["com.tencent.qqmusic"],
    "coolapk": ["com.coolapk.market"],
    "via": ["mark.via"],
    "xiaoheihe": ["com.max.xiaoheihe"],
    "icbc": ["com.icbc"],
    "gkd": ["li.songe.gkd"],
}

SKIP_BASE_NAMES = {
    "icon_mask", "icon_border", "icon_background", "icon_pattern",
    "icon_shortcut", "icon_shortcut_arrow", "iconback", "iconmask", "iconupon",
}

SKIP_PATH_TOKENS = (
    "__macosx/", "/docs/", "/fastlane/", "/fdroid/", "/tests/", "/buildsrc/",
    "/wallpapers/", "wallpaper", "screenshot", "preview", "banner", "feature",
    "brand", "_mono", "_glyph", "_transparent", "monochrome", "ic_launcher",
    "otherimg/",
)

ERA_ORDER = ["ios14", "ios15", "ios16", "ios17", "ios18", "ios26"]


def write_det(zf: zipfile.ZipFile, arcname: str, data: bytes):
    zi = zipfile.ZipInfo(filename=arcname, date_time=(2026, 12, 12, 0, 0, 0))
    zi.compress_type = zipfile.ZIP_DEFLATED
    zi.external_attr = 0o644 << 16
    zf.writestr(zi, data)


def should_skip_path(path_str: str) -> bool:
    low = path_str.replace("\\", "/").lower()
    if any(tok in low for tok in SKIP_PATH_TOKENS):
        return True
    stem = os.path.splitext(os.path.basename(low))[0]
    if stem in SKIP_BASE_NAMES or stem in ("logo", "app_icon"):
        return True
    return False


def era_score(path_str: str, preferred_era: str) -> int:
    low = path_str.replace("\\", "/").lower()
    stem = os.path.splitext(os.path.basename(low))[0]
    score = 0
    if "drawable-xxxhdpi" in low:
        score += 8
    elif "drawable-xxhdpi" in low or "drawable-nodpi" in low:
        score += 6
    elif "drawable-xhdpi" in low:
        score += 4

    detected = None
    for era in ERA_ORDER:
        if re.search(rf'(?:^|[/_\-]){era}(?:$|[/_\-])', low) or stem.startswith(era + "_"):
            detected = era
            break

    if detected:
        if detected == preferred_era:
            score += 200
        else:
            score += 20 + ERA_ORDER.index(detected) * 10
    else:
        score += 50
    return score


def process_icon_bytes(raw_bytes: bytes, apply_glass: bool = True) -> bytes | None:
    if not HAS_PIL:
        # Never write non-PNG (WebP/JPEG) bytes into a .png file when Pillow is missing
        return raw_bytes if raw_bytes[:8] == b"\x89PNG\r\n\x1a\n" else None
    im = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
    w, h = im.size
    if w != h:
        side = min(w, h)
        left, top = (w - side) // 2, (h - side) // 2
        im = im.crop((left, top, left + side, top + side))

    target_side = 176 if apply_glass else 192
    if im.size != (target_side, target_side):
        arr = np.asarray(im, dtype=np.float32) / 255.0
        rgb, a = arr[..., :3], arr[..., 3:4]
        premul = rgb * a
        ch = [
            np.asarray(Image.fromarray((premul[..., c] * 255.0).clip(0, 255).astype(np.uint8), "L").resize((target_side, target_side), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
            for c in range(3)
        ]
        a_res = np.asarray(Image.fromarray((a[..., 0] * 255.0).clip(0, 255).astype(np.uint8), "L").resize((target_side, target_side), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
        safe_a = np.where(a_res[..., None] > 1e-3, a_res[..., None], 1.0)
        unpremul = np.where(a_res[..., None] > 1e-3, np.stack(ch, axis=-1) / safe_a, 0.0)
        out = np.concatenate([unpremul.clip(0, 1), a_res[..., None].clip(0, 1)], axis=-1)
        im = Image.fromarray((out * 255.0 + 0.5).astype(np.uint8), "RGBA")

    if apply_glass:
        canvas = Image.new("RGBA", (192, 192), (0, 0, 0, 0))
        canvas.paste(im, (8, 8))
        mask = Image.open(os.path.join(BASE_DIR, "icon_mask.png")).convert("RGBA").split()[3]
        border = Image.open(os.path.join(BASE_DIR, "icon_border.png")).convert("RGBA")
        pattern = Image.open(os.path.join(BASE_DIR, "icon_pattern.png")).convert("RGBA")
        clipped = Image.new("RGBA", (192, 192), (0, 0, 0, 0))
        clipped.paste(canvas, (0, 0), mask)
        im = Image.alpha_composite(Image.alpha_composite(clipped, pattern), border)

    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def resolve_packages_from_stem(stem: str) -> list[str]:
    low = stem.lower().strip()
    if low in SKIP_BASE_NAMES:
        return []
    if re.match(r'^[a-zA-Z0-9_]+(\.[a-zA-Z0-9_]+)+$', stem):
        return ["com.max.xiaoheihe" if stem == "com.xiaoheihe.xiaoheihe" else stem]
    if low.startswith("ic_") and low.count("_") >= 3:
        cand = stem[3:].replace("_", ".")
        if cand.startswith(("com.", "tv.", "org.", "net.", "mark.", "li.", "cn.", "me.", "gov.")):
            return [cand]
    # Strip SysAdminDoc prefixes such as ios26_lg_, ios18_, tp_
    cleaned = re.sub(r'^(?:ios\d+_(?:lg_)?|tp_)', '', low)
    norm = re.sub(r'[\s_\-\(\)\[\]]+', '', cleaned)
    for tok in ("icon", "ios26", "ios18", "ios17", "ios16", "ios15", "ios14", "ios", "liquidglass", "glass", "dark", "light", "alt"):
        if norm != tok and norm.endswith(tok):
            norm = norm[:-len(tok)]
        if norm != tok and norm.startswith(tok):
            norm = norm[len(tok):]
    if norm in ALIAS_TO_PACKAGES:
        return ALIAS_TO_PACKAGES[norm]
    if cleaned in ALIAS_TO_PACKAGES:
        return ALIAS_TO_PACKAGES[cleaned]
    if low in ALIAS_TO_PACKAGES:
        return ALIAS_TO_PACKAGES[low]
    return []


def component_to_miui_key(pkg: str, act: str) -> str:
    """Preserve MIUI activity-specific icon keys (e.g., Contacts PeopleActivity vs Dialer TwelveKeyDialer)."""
    if pkg == "com.xiaoheihe.xiaoheihe":
        pkg = "com.max.xiaoheihe"
    if act:
        full_act = (pkg + act) if act.startswith(".") else act
        if full_act in ACTIVITY_SPECIFIC_KEYS:
            return full_act
        if pkg == "com.android.contacts" and "people" in full_act.lower():
            return "com.android.contacts.activities.PeopleActivity"
        if pkg == "com.android.contacts" and "twelvekey" in full_act.lower():
            return "com.android.contacts.activities.TwelveKeyDialer"
    return pkg


def extract_appfilter_mappings(raw_bytes: bytes, preferred_era: str) -> dict[str, set[str]]:
    """Parse plain-text appfilter.xml OR Android compiled binary XML (AXML) string pool + attribute pairs."""
    drawable_to_pkgs: dict[str, set[str]] = {}

    def register(drw: str, pkg: str, act: str = ""):
        key = component_to_miui_key(pkg, act)
        if key == "com.github.android" and ("files" in drw or "safari" in drw):
            return
        if key == "com.android.contacts.activities.PeopleActivity" and "phone" in drw:
            return
        drawable_to_pkgs.setdefault(drw, set()).add(key)
        m_era = re.match(r'^(?:ios\d+_(?:lg_)?|tp_)(.+)$', drw)
        if m_era:
            base_app = m_era.group(1)
            drawable_to_pkgs.setdefault(f"{preferred_era}_{base_app}", set()).add(key)
            if preferred_era == "ios26":
                drawable_to_pkgs.setdefault(f"ios26_lg_{base_app}", set()).add(key)

    # 1. Plain-text XML
    if raw_bytes.lstrip().startswith(b"<"):
        try:
            root = ET.fromstring(raw_bytes.decode("utf-8", errors="ignore"))
            for item in root.findall("item"):
                comp = item.attrib.get("component", "")
                drw = item.attrib.get("drawable", "")
                m = re.search(r'ComponentInfo\{([^/]+)/([^}]*)\}', comp)
                if m and drw:
                    register(drw, m.group(1), m.group(2))
            return drawable_to_pkgs
        except Exception:
            pass

    # 2. Android Binary XML (AXML magic 0x00080003)
    if len(raw_bytes) > 36 and struct.unpack_from("<HH", raw_bytes, 0) == (0x0003, 0x0008):
        try:
            pos = 8
            strings: list[str] = []
            while pos + 8 <= len(raw_bytes):
                ctype, hlen, csize = struct.unpack_from("<HHI", raw_bytes, pos)
                if csize < 8 or pos + csize > len(raw_bytes):
                    break
                if ctype == 0x0001:  # RES_STRING_POOL_TYPE
                    str_count, _, flags, str_start = struct.unpack_from("<IIII", raw_bytes, pos + 8)
                    is_utf8 = bool(flags & 0x100)
                    base = pos + str_start
                    for i in range(str_count):
                        off = struct.unpack_from("<I", raw_bytes, pos + hlen + i * 4)[0]
                        p = base + off
                        if is_utf8:
                            n1 = raw_bytes[p]; p += 2 if (n1 & 0x80) else 1
                            n2 = raw_bytes[p]
                            if n2 & 0x80:
                                blen = ((n2 & 0x7F) << 8) | raw_bytes[p + 1]; p += 2
                            else:
                                blen = n2; p += 1
                            strings.append(raw_bytes[p:p + blen].decode("utf-8", errors="ignore"))
                        else:
                            n1 = struct.unpack_from("<H", raw_bytes, p)[0]; p += 2
                            if n1 & 0x8000:
                                n1 = ((n1 & 0x7FFF) << 16) | struct.unpack_from("<H", raw_bytes, p)[0]; p += 2
                            strings.append(raw_bytes[p:p + n1 * 2].decode("utf-16le", errors="ignore"))
                elif ctype == 0x0102 and strings:  # RES_XML_START_ELEMENT_TYPE
                    attr_count = struct.unpack_from("<H", raw_bytes, pos + 28)[0]
                    comp_val = drw_val = ""
                    ap = pos + 36
                    for _ in range(attr_count):
                        if ap + 20 > pos + csize:
                            break
                        _, name_i, raw_i, _, _ = struct.unpack_from("<iiiHH", raw_bytes, ap)
                        ap += 20
                        aname = strings[name_i] if 0 <= name_i < len(strings) else ""
                        aval = strings[raw_i] if 0 <= raw_i < len(strings) else ""
                        if aname == "component":
                            comp_val = aval
                        elif aname == "drawable":
                            drw_val = aval
                    if comp_val and drw_val:
                        m = re.search(r'ComponentInfo\{([^/]+)/([^}]*)\}', comp_val)
                        if m:
                            register(drw_val, m.group(1), m.group(2))
                pos += csize
        except Exception:
            pass
    return drawable_to_pkgs


def put_scored(store: dict[str, tuple[int, bytes]], pkg: str, score: int, raw: bytes):
    prev = store.get(pkg)
    if prev is None or score > prev[0]:
        store[pkg] = (score, raw)


def load_from_icons_zip_bytes(icons_zip_bytes: bytes, preferred_era: str, priority_boost: int = 0) -> dict[str, tuple[int, bytes]]:
    found = {}
    with zipfile.ZipFile(io.BytesIO(icons_zip_bytes), "r") as iz:
        for n in iz.namelist():
            if not n.lower().endswith((".png", ".webp")) or should_skip_path(n):
                continue
            stem = os.path.splitext(os.path.basename(n))[0]
            sc = era_score(n, preferred_era) + priority_boost
            for pkg in resolve_packages_from_stem(stem):
                put_scored(found, pkg, sc, iz.read(n))
        for n in iz.namelist():
            m = re.match(r'^(?:layer_animating_icons|fancy_icons)/([^/]+)/(?:quiet/layer0|icon)\.png$', n)
            if m:
                put_scored(found, m.group(1), 10 + priority_boost, iz.read(n))
    return found


def collect_external_icons(source_path: str, preferred_era: str, priority_boost: int = 0) -> dict[str, tuple[int, bytes]]:
    found = {}
    if os.path.isdir(source_path):
        for r, _, files in os.walk(source_path):
            for fn in sorted(files):
                full = os.path.join(r, fn)
                low = fn.lower()
                if low.endswith((".mtz", ".zip", ".apk")) or fn == "icons":
                    # Give SysAdminDoc/iOSIconPack slightly higher priority over CN base packs for system apps
                    boost = priority_boost + (120 if "iosiconpack" in low else 0)
                    sub = collect_external_icons(full, preferred_era, priority_boost=boost)
                    for k, (sc, raw) in sub.items():
                        put_scored(found, k, sc, raw)
                elif low.endswith((".png", ".webp", ".jpg", ".jpeg")) and not should_skip_path(full):
                    stem = os.path.splitext(fn)[0]
                    sc = era_score(full, preferred_era) + priority_boost
                    for pkg in resolve_packages_from_stem(stem):
                        with open(full, "rb") as f:
                            put_scored(found, pkg, sc, f.read())
        return found

    low = source_path.lower()
    if low.endswith(".mtz"):
        with zipfile.ZipFile(source_path, "r") as z:
            if "icons" in z.namelist():
                return load_from_icons_zip_bytes(z.read("icons"), preferred_era, priority_boost)
            with open(source_path, "rb") as f:
                return load_from_icons_zip_bytes(f.read(), preferred_era, priority_boost)

    if low.endswith((".zip", ".apk")) or os.path.basename(source_path) == "icons":
        with zipfile.ZipFile(source_path, "r") as z:
            names = z.namelist()
            if "icons" in names:
                return load_from_icons_zip_bytes(z.read("icons"), preferred_era, priority_boost)

            drawable_to_pkgs: dict[str, set[str]] = {}
            for n in names:
                if n.endswith("appfilter.xml"):
                    sub_map = extract_appfilter_mappings(z.read(n), preferred_era)
                    for drw, pkgs in sub_map.items():
                        drawable_to_pkgs.setdefault(drw, set()).update(pkgs)
                elif n.endswith("component-map.json"):
                    try:
                        cmap = json.loads(z.read(n).decode("utf-8", errors="ignore"))
                        if isinstance(cmap, dict):
                            for icon_name, entries in cmap.items():
                                stem_k = os.path.splitext(icon_name)[0]
                                if isinstance(entries, list):
                                    for item in entries:
                                        if not isinstance(item, str):
                                            continue
                                        m_ci = re.search(r'ComponentInfo\{([^/]+)/([^}]*)\}', item)
                                        m_pi = re.search(r'PackageInfo\{([^}]+)\}', item)
                                        if m_ci:
                                            drawable_to_pkgs.setdefault(stem_k, set()).add(component_to_miui_key(m_ci.group(1), m_ci.group(2)))
                                        elif m_pi:
                                            drawable_to_pkgs.setdefault(stem_k, set()).add(component_to_miui_key(m_pi.group(1), ""))
                    except Exception:
                        pass

            for n in sorted(names):
                if not n.lower().endswith((".png", ".webp", ".jpg", ".jpeg")) or should_skip_path(n):
                    continue
                stem = os.path.splitext(os.path.basename(n))[0]
                sc = era_score(n, preferred_era) + priority_boost
                raw = z.read(n)
                if stem in drawable_to_pkgs:
                    for pkg in drawable_to_pkgs[stem]:
                        put_scored(found, pkg, sc + 30, raw)
                for pkg in resolve_packages_from_stem(stem):
                    put_scored(found, pkg, sc, raw)
        return found
    return found


def count_existing_custom_icons(icons_path: str) -> int:
    if not os.path.isfile(icons_path):
        return 0
    try:
        with zipfile.ZipFile(icons_path, "r") as z:
            return sum(
                1 for n in z.namelist()
                if n.startswith("res/drawable-xxhdpi/") and n.endswith(".png") and not os.path.basename(n).startswith("icon_")
            )
    except Exception:
        return 0


def pack_icons_archive(icon_map: dict[str, bytes], mode_label: str, apply_glass: bool):
    os.makedirs(os.path.dirname(OUT_ICONS), exist_ok=True)
    tf_path = os.path.join(ROOT, "iconpack", "transform_config.xml")
    with zipfile.ZipFile(OUT_ICONS, "w") as zf:
        with open(tf_path, "rb") as f:
            write_det(zf, "transform_config.xml", f.read())
        for fn in sorted(os.listdir(BASE_DIR)):
            if fn.endswith(".png"):
                with open(os.path.join(BASE_DIR, fn), "rb") as f:
                    write_det(zf, f"res/drawable-xxhdpi/{fn}", f.read())

        anti_fb = 0
        written = 0
        for pkg in sorted(icon_map.keys()):
            final_png = process_icon_bytes(icon_map[pkg], apply_glass=apply_glass)
            if final_png is None:
                continue
            write_det(zf, f"res/drawable-xxhdpi/{pkg}.png", final_png)
            written += 1
            if pkg in DYNAMIC_OVERRIDE_PACKAGES:
                write_det(zf, f"layer_animating_icons/{pkg}/quiet/layer0.png", final_png)
                write_det(zf, f"layer_animating_icons/{pkg}/1/layer0.png", final_png)
                write_det(zf, f"fancy_icons/{pkg}/manifest.xml", FANCY_STATIC_MANIFEST.encode("utf-8"))
                write_det(zf, f"fancy_icons/{pkg}/icon.png", final_png)
                anti_fb += 2

    print(f"[OK] Built icons archive ({mode_label}): {written} custom icons + 4 Liquid Glass base layers + {anti_fb} anti-fallback layers -> {OUT_ICONS}")


def main():
    ap = argparse.ArgumentParser(description="Import GitHub/web iOS + CN Perfect icons or keep pre-fused archive.")
    ap.add_argument("--source", action="append", default=None, help="Path(s) to external .mtz/.zip/.apk/folder (repeatable; later overrides earlier)")
    ap.add_argument("--era", default="ios26", choices=ERA_ORDER, help="Preferred iOS era (default: ios26)")
    ap.add_argument("--glass-only", action="store_true", help="Force pure Liquid Glass shell (zero custom icons)")
    ap.add_argument("--use-builtin-ios", action="store_true", help="Use optional built-in classic iOS system icons (21 PNGs)")
    ap.add_argument("--no-glass-rim", action="store_true", help="Do not overlay extra glass rim on imported icons")
    args = ap.parse_args()

    if args.glass_only:
        pack_icons_archive({}, "glass-only (native + 3rd-party official logos)", apply_glass=False)
        return

    if args.use_builtin_ios:
        built = {}
        for fn in sorted(os.listdir(BUILTIN_DIR)):
            if fn.endswith(".png"):
                with open(os.path.join(BUILTIN_DIR, fn), "rb") as f:
                    built[fn[:-4]] = f.read()
        pack_icons_archive(built, f"builtin-ios ({len(built)} classic iOS system icons)", apply_glass=False)
        return

    sources = args.source or []
    if not sources and os.path.isdir(DROP_DIR):
        real_items = [x for x in os.listdir(DROP_DIR) if not x.endswith(".txt") and not x.startswith(".")]
        if real_items:
            sources = [DROP_DIR]

    if sources:
        merged: dict[str, tuple[int, bytes]] = {}
        for idx, src in enumerate(sources):
            if not os.path.exists(src):
                continue
            sub = collect_external_icons(src, preferred_era=args.era, priority_boost=idx * 150)
            for k, (sc, raw) in sub.items():
                put_scored(merged, k, sc, raw)
        if merged:
            raw_map = {k: v[1] for k, v in merged.items()}
            labels = "+".join(os.path.basename(s) for s in sources)
            pack_icons_archive(raw_map, f"external-import ({labels}, era={args.era})", apply_glass=not args.no_glass_rim)
            return
        print(f"[WARN] No matching icons found in {sources}.")

    # Preserve pre-fused icons archive if already populated!
    existing = count_existing_custom_icons(OUT_ICONS)
    if existing > 0:
        print(f"[OK] Keeping existing pre-fused icons archive ({existing} custom icons + 4 Liquid Glass base layers) -> {OUT_ICONS}")
        return

    pack_icons_archive({}, "glass-only (default: native + official logos under Apple Liquid Glass shell)", apply_glass=False)


if __name__ == "__main__":
    main()
