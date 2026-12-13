#!/system/bin/sh
# Post-boot temporary-su fallback: deploys icons archive directly to /data/system/theme/
# Usage (on phone via Termux / adb shell su): sh tmp_su_apply_icons.sh /sdcard/Download/icons
set -e
SRC="${1:-./icons}"
if [ ! -f "$SRC" ]; then
    echo "[ERROR] Icons file not found: $SRC"
    echo "Usage: su -c 'sh tmp_su_apply_icons.sh /path/to/icons'"
    exit 1
fi

mkdir -p /data/system/theme
cp "$SRC" /data/system/theme/icons
chmod 644 /data/system/theme/icons
chown 9801:9801 /data/system/theme/icons 2>/dev/null || chown system:system /data/system/theme/icons
chcon u:object_r:theme_data_file:s0 /data/system/theme/icons 2>/dev/null || true

# Clear launcher icon cache & restart MIUI Home cleanly
rm -rf /data/system/theme_magic/customized_icons/* 2>/dev/null || true
am force-stop com.miui.home
echo "[OK] Deployed icons to /data/system/theme/icons and reloaded MIUI Home."
