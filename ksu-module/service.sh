#!/system/bin/sh
# One-shot boot activation for static RRO overlays (exits immediately, zero polling)
COUNT=0
while [ "$(getprop sys.boot_completed)" != "1" ] && [ "$COUNT" -lt 60 ]; do
    sleep 2
    COUNT=$((COUNT + 1))
done

sleep 3

for pkg in     com.v4.overlay.islandcc     com.v4.overlay.sysuiqs     com.v4.overlay.miuiext; do
    cmd overlay enable --user 0 "$pkg" >/dev/null 2>&1
    cmd overlay set-priority "$pkg" highest >/dev/null 2>&1
done

exit 0
