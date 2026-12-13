#!/usr/bin/env bash
# HyperOS V4.2 Final - One-Command Build (Import Icons -> Compile 3 RRO APKs -> KSU ZIP + MTZ -> Verify)
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

echo "=== [1/5] Preparing Icons Archive (auto-detects drop_external_icons_here/ or glass-only default) ==="
python3 import_iconpack.py "$@"

echo "=== [2/5] Pre-Build Automated Verification (XML + HyperOS 4.0.2 ARSC + Redlines) ==="
python3 tests/verify_v4.py

# Auto-detect Android SDK build-tools & android.jar (Linux / macOS / WSL / Git Bash)
SDK_ROOT="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
if [ -z "$SDK_ROOT" ]; then
    for cand in "$HOME/Android/Sdk" "$HOME/Library/Android/sdk" "/opt/android-sdk" "/usr/lib/android-sdk"; do
        if [ -d "$cand" ]; then SDK_ROOT="$cand"; break; fi
    done
fi

if [ -z "${BUILD_TOOLS:-}" ] && [ -n "$SDK_ROOT" ]; then
    BUILD_TOOLS="$(ls -d "$SDK_ROOT"/build-tools/* 2>/dev/null | sort -V | tail -n 1 || true)"
fi
if [ -z "${ANDROID_JAR:-}" ] && [ -n "$SDK_ROOT" ]; then
    ANDROID_JAR="$(ls "$SDK_ROOT"/platforms/android-*/android.jar 2>/dev/null | sort -V | tail -n 1 || true)"
fi

AAPT2="${BUILD_TOOLS:+$BUILD_TOOLS/aapt2}"
[ -x "${AAPT2:-}" ] || AAPT2="$(command -v aapt2 || true)"
ZIPALIGN="${BUILD_TOOLS:+$BUILD_TOOLS/zipalign}"
[ -x "${ZIPALIGN:-}" ] || ZIPALIGN="$(command -v zipalign || true)"
APKSIGNER="${BUILD_TOOLS:+$BUILD_TOOLS/apksigner}"
[ -x "${APKSIGNER:-}" ] || APKSIGNER="$(command -v apksigner || true)"

if [ -z "$AAPT2" ] || [ -z "$ZIPALIGN" ] || [ -z "$APKSIGNER" ] || [ ! -f "${ANDROID_JAR:-}" ]; then
    echo "[ERROR] Missing Android SDK tools (aapt2 / zipalign / apksigner / android.jar)."
    echo "        Found: AAPT2=${AAPT2:-NONE} ZIPALIGN=${ZIPALIGN:-NONE} APKSIGNER=${APKSIGNER:-NONE} ANDROID_JAR=${ANDROID_JAR:-NONE}"
    echo "        Fix:   ANDROID_HOME=/your/Android/Sdk bash build_v4.sh"
    exit 1
fi

KEYSTORE="$ROOT_DIR/build_tmp/v42_rro.jks"
OUT_OVERLAY="$ROOT_DIR/ksu-module/system/product/overlay"
mkdir -p "$ROOT_DIR/build_tmp" "$OUT_OVERLAY" "$ROOT_DIR/dist"

if [ ! -f "$KEYSTORE" ]; then
    keytool -genkeypair -v -keystore "$KEYSTORE" -alias v4rro \
        -keyalg RSA -keysize 2048 -validity 10000 \
        -storepass android -keypass android \
        -dname "CN=HyperOSV42iOSGlass, O=V4Lab" >/dev/null 2>&1
fi

build_rro() {
    local name="$1"
    local src="$ROOT_DIR/overlays/$name"
    local tmp="$ROOT_DIR/build_tmp/$name"
    rm -rf "$tmp" && mkdir -p "$tmp"

    echo "  -> Compiling RRO: $name"
    "$AAPT2" compile --dir "$src/res" -o "$tmp/res.zip"
    "$AAPT2" link \
        -o "$tmp/unsigned.apk" \
        -I "$ANDROID_JAR" \
        --manifest "$src/AndroidManifest.xml" \
        "$tmp/res.zip" \
        --auto-add-overlay \
        --min-sdk-version 33 \
        --target-sdk-version 35

    "$ZIPALIGN" -p -f 4 "$tmp/unsigned.apk" "$tmp/aligned.apk"
    "$APKSIGNER" sign \
        --ks "$KEYSTORE" --ks-pass pass:android --key-pass pass:android \
        --out "$OUT_OVERLAY/V4_${name}.apk" "$tmp/aligned.apk"
    rm -f "$OUT_OVERLAY/V4_${name}.apk.idsig"
}

echo "=== [3/5] Compiling 3 Static iOS RRO APKs ==="
for mod in island-cc-glass sysui-qs-icons miui-ext-icons; do
    build_rro "$mod"
done

echo "=== [4/5] Packaging Flashable KSU Module ZIP + Fallback MTZ (Python deterministic packager) ==="
OUT_ZIP="$ROOT_DIR/dist/HyperOS_V4.2_Final_iOS_LiquidGlass_KSU.zip"
python3 - "$ROOT_DIR/ksu-module" "$OUT_ZIP" <<'PY'
import os, sys, zipfile
src_dir, out_zip = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
    for r, dirs, files in os.walk(src_dir):
        dirs.sort()
        for fn in sorted(files):
            if fn in (".DS_Store", ".gitkeep"):
                continue
            full = os.path.join(r, fn)
            rel = os.path.relpath(full, src_dir).replace("\\", "/")
            zi = zipfile.ZipInfo(filename=rel, date_time=(2026, 12, 11, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = (0o755 if fn.endswith(".sh") else 0o644) << 16
            with open(full, "rb") as f:
                zf.writestr(zi, f.read())
print(f"[OK] Packed KSU ZIP: {out_zip}")
PY
python3 export_mtz.py

echo "=== [5/5] Post-Build Verification ==="
python3 tests/verify_v4.py --check-zip "$OUT_ZIP"
echo ""
echo "[ALL PASSED] Deliverables ready:"
echo "  1) KSU Root Module: $OUT_ZIP"
echo "  2) Fallback MTZ:    $ROOT_DIR/dist/HyperOS_V4.2_Final_iOS_LiquidGlass_Fallback.mtz"
