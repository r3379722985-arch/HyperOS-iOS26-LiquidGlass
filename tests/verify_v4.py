#!/usr/bin/env python3
import argparse, json, os, re, zipfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FORBIDDEN_TARGETS = {"android", "framework-res", "com.icbc"}

def check_xml_and_arsc():
    with open(os.path.join(ROOT, "tests", "arsc_whitelist_hyperos402.json"), "r", encoding="utf-8") as f:
        wl = json.load(f)

    missing = []
    checked = 0
    for mod in ("island-cc-glass", "sysui-qs-icons", "miui-ext-icons"):
        mdir = os.path.join(ROOT, "overlays", mod)
        man = ET.parse(os.path.join(mdir, "AndroidManifest.xml")).getroot()
        target = man.find("overlay").attrib["{http://schemas.android.com/apk/res/android}targetPackage"]
        assert target not in FORBIDDEN_TARGETS, f"Forbidden targetPackage: {target}"
        assert target in wl

        for vdir in ("values", "values-night"):
            cpath = os.path.join(mdir, "res", vdir, "colors.xml")
            if os.path.exists(cpath):
                for c in ET.parse(cpath).getroot().findall("color"):
                    val = (c.text or "").strip()
                    assert re.match(r'^#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})$', val), f"Bad hex {val} in {cpath}"
                    checked += 1
                    if c.attrib["name"] not in wl[target]["color"]:
                        missing.append(f"{target}:color/{c.attrib['name']}")

        for ddir in ("drawable", "drawable-xxhdpi"):
            dp = os.path.join(mdir, "res", ddir)
            if not os.path.isdir(dp): continue
            for fn in sorted(os.listdir(dp)):
                if fn.endswith(".xml"):
                    ET.parse(os.path.join(dp, fn))
                    rname = fn[:-4]
                elif fn.endswith(".png"):
                    rname = fn[:-4]
                else:
                    continue
                checked += 1
                if rname not in wl[target]["drawable"]:
                    missing.append(f"{target}:drawable/{rname}")

    assert not missing, f"ARSC key mismatch: {missing[:10]}"
    print(f"[PASS] XML syntax, hex colors & HyperOS 4.0.2 ARSC key match: {checked}/{checked} (100%)")

def check_icons_archive():
    icons_zip = os.path.join(ROOT, "ksu-module", "system", "product", "media", "theme", "default", "icons")
    assert os.path.isfile(icons_zip), "Missing icons archive. Run python3 import_iconpack.py first."
    with zipfile.ZipFile(icons_zip, "r") as z:
        names = set(z.namelist())
        tf = z.read("transform_config.xml").decode("utf-8")
        assert "<ScaleX>1.0</ScaleX>" in tf and "<ScaleY>1.0</ScaleY>" in tf
        for base in ("icon_background.png", "icon_mask.png", "icon_border.png", "icon_pattern.png"):
            assert f"res/drawable-xxhdpi/{base}" in names, f"Missing base layer {base}"
        custom = [n for n in names if n.startswith("res/drawable-xxhdpi/") and n.endswith(".png") and not os.path.basename(n).startswith("icon_")]
    mode = "glass-only (native + official logos)" if len(custom) == 0 else f"custom/imported ({len(custom)} icons)"
    print(f"[PASS] Icons archive verified: 4 Apple Liquid Glass base layers + {mode}")

def check_redlines():
    mod_dir = os.path.join(ROOT, "ksu-module")
    for r, dirs, files in os.walk(mod_dir):
        for name in dirs + files:
            low = name.lower()
            for fw in ("font", "lockscreen", "aod", "framework-res", "zram", "vibrat"):
                assert fw not in low, f"Redline violation: {os.path.join(r, name)}"
    with open(os.path.join(mod_dir, "customize.sh"), "r", encoding="utf-8") as f:
        assert "u:object_r:system_file:s0" in f.read()
    print("[PASS] Strict redlines (zero framework-res / fonts / lockscreen / vibration / ZRAM; SELinux s0 verified)")

def check_final_zip(zip_path):
    assert os.path.isfile(zip_path), f"Missing zip: {zip_path}"
    with zipfile.ZipFile(zip_path, "r") as z:
        names = set(z.namelist())
        for req in (
            "module.prop", "customize.sh", "service.sh",
            "system/product/media/theme/default/icons",
            "system/product/overlay/V4_island-cc-glass.apk",
            "system/product/overlay/V4_sysui-qs-icons.apk",
            "system/product/overlay/V4_miui-ext-icons.apk",
        ):
            assert req in names, f"Missing required entry in KSU ZIP: {req}"
    print(f"[PASS] Flashable KSU ZIP structure verified: {zip_path}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check-zip", default=None)
    args = ap.parse_args()
    check_xml_and_arsc()
    check_icons_archive()
    check_redlines()
    if args.check_zip:
        check_final_zip(args.check_zip)
