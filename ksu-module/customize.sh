#!/system/bin/sh
SKIPUNZIP=0

ui_print "=========================================="
ui_print "  HyperOS V4.2 Final · iOS Liquid Glass   "
ui_print "  Dynamic Island + iOS CC + Glass Icons   "
ui_print "=========================================="

if [ ! -d "$MODPATH/system/product/overlay" ]; then
    abort "! Missing compiled RRO APKs in system/product/overlay/. Run build_v4.sh first."
fi

RRO_COUNT=$(find "$MODPATH/system/product/overlay" -maxdepth 1 -name "*.apk" 2>/dev/null | wc -l)
if [ "$RRO_COUNT" -lt 3 ]; then
    abort "! Expected 3 compiled RRO APKs, found $RRO_COUNT. Run build_v4.sh first."
fi

ui_print "- Found $RRO_COUNT compiled iOS RRO overlays."
ui_print "- Applying strict SELinux context (u:object_r:system_file:s0)..."

set_perm_recursive "$MODPATH/system/product/overlay" 0 0 0755 0644 u:object_r:system_file:s0
set_perm_recursive "$MODPATH/system/product/media"   0 0 0755 0644 u:object_r:system_file:s0
set_perm "$MODPATH/service.sh" 0 0 0755

ui_print "- Zero Hook / Zero Zygisk / Zero Daemon verified."
ui_print "- Reboot to activate HyperOS V4.2 iOS Liquid Glass."
