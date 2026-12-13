#!/usr/bin/env python3
"""
Export fallback .mtz theme from the exact same HyperOS V4.2 Final assets.
Zero external dependencies (Python 3 stdlib only).
"""
import io
import os
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))

DESCRIPTION_XML = """<?xml version="1.0" encoding="utf-8"?>
<MIUI-Theme>
    <title>HyperOS V4.2 · iOS 26 Liquid Glass (Multi-Icon)</title>
    <designer>HyperOS V4 Theme Lab</designer>
    <author>HyperOS V4 Theme Lab</author>
    <version>4.2.1</version>
    <versionCode>421</versionCode>
    <uiVersion>18</uiVersion>
    <miuiAdapterVersion>5.0</miuiAdapterVersion>
    <description>澎湃 OS 4 终版仿 iOS 26 液态玻璃主题备用包：融合 GitHub 开源国内完美图标库 + iOS 26 Liquid Glass 系统图标，统一苹果连续曲率超椭圆 + 液态玻璃微高光描边，内置 37 枚仿 iOS 状态栏图标与深浅双态控制中心配色（含 miui.systemui.plugin 双模块）。严守不改字体/锁屏/息屏/震动/ZRAM/零 framework-res。</description>
</MIUI-Theme>
"""

SYSUI_LIGHT = """<?xml version="1.0" encoding="utf-8"?>
<MIUI_Theme_Values>
    <color name="notification_focus_bg_color">#FF000000</color>
    <color name="qs_tile_icon_bg_enabled_color">#FF007AFF</color>
    <color name="qs_tile_icon_bg_disabled_color">#B8F2F2F7</color>
    <color name="qs_tile_icon_enabled_color">#FFFFFFFF</color>
    <color name="qs_tile_icon_disabled_color">#FF1C1C1E</color>
    <color name="notification_bg_color">#CCF2F2F7</color>
    <color name="media_notification_bg_color">#E01C1C1E</color>
</MIUI_Theme_Values>
"""

SYSUI_DARK = """<?xml version="1.0" encoding="utf-8"?>
<MIUI_Theme_Values>
    <color name="notification_focus_bg_color">#FF000000</color>
    <color name="qs_tile_icon_bg_enabled_color">#FF0A84FF</color>
    <color name="qs_tile_icon_bg_disabled_color">#B31C1C1E</color>
    <color name="qs_tile_icon_enabled_color">#FFF2F2F7</color>
    <color name="qs_tile_icon_disabled_color">#FFAEAEB2</color>
    <color name="notification_bg_color">#CC1C1C1E</color>
    <color name="media_notification_bg_color">#E01C1C1E</color>
</MIUI_Theme_Values>
"""


def write_det(zf, arcname, data, comp=zipfile.ZIP_DEFLATED):
    zi = zipfile.ZipInfo(filename=arcname, date_time=(2026, 12, 12, 0, 0, 0))
    zi.compress_type = comp
    zi.external_attr = 0o644 << 16
    zf.writestr(zi, data)


def build_mtz(out_path):
    icons_path = os.path.join(ROOT, "ksu-module", "system", "product", "media", "theme", "default", "icons")
    sb_dir = os.path.join(ROOT, "overlays", "island-cc-glass", "res", "drawable-xxhdpi")

    sysui_buf = io.BytesIO()
    with zipfile.ZipFile(sysui_buf, "w") as sz:
        write_det(sz, "theme_values.xml", SYSUI_LIGHT.encode("utf-8"))
        for fn in sorted(os.listdir(sb_dir)):
            if fn.endswith(".png"):
                with open(os.path.join(sb_dir, fn), "rb") as f:
                    write_det(sz, f"res/drawable-xxhdpi/{fn}", f.read())

    plugin_light_buf = io.BytesIO()
    with zipfile.ZipFile(plugin_light_buf, "w") as pz:
        write_det(pz, "theme_values.xml", SYSUI_LIGHT.encode("utf-8"))

    night_sysui_buf = io.BytesIO()
    with zipfile.ZipFile(night_sysui_buf, "w") as nsz:
        write_det(nsz, "theme_values.xml", SYSUI_DARK.encode("utf-8"))

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with zipfile.ZipFile(out_path, "w") as mtz:
        write_det(mtz, "description.xml", DESCRIPTION_XML.encode("utf-8"), comp=zipfile.ZIP_STORED)
        with open(icons_path, "rb") as f:
            write_det(mtz, "icons", f.read(), comp=zipfile.ZIP_STORED)
        write_det(mtz, "com.android.systemui", sysui_buf.getvalue(), comp=zipfile.ZIP_STORED)
        write_det(mtz, "nightmode/com.android.systemui", night_sysui_buf.getvalue(), comp=zipfile.ZIP_STORED)
        write_det(mtz, "miui.systemui.plugin", plugin_light_buf.getvalue(), comp=zipfile.ZIP_STORED)
        write_det(mtz, "nightmode/miui.systemui.plugin", night_sysui_buf.getvalue(), comp=zipfile.ZIP_STORED)
    print(f"[OK] Exported fallback MTZ: {out_path}")


if __name__ == "__main__":
    build_mtz(os.path.join(ROOT, "dist", "HyperOS_V4.2_Final_iOS_LiquidGlass_Fallback.mtz"))
