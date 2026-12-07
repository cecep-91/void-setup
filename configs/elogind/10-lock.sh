#!/bin/sh
# Lock active X11 sessions via xfce4-screensaver before suspend/hibernate, with LightDM fallback.
if [ "$1" = "pre" ]; then
    LOCKED=0
    for pid in $(pgrep -x xfce4-screensaver 2>/dev/null || true); do
        uid=$(awk '/^Uid:/{print $2}' "/proc/${pid}/status" 2>/dev/null || true)
        user=$(getent passwd "$uid" 2>/dev/null | cut -d: -f1 || true)
        disp=$(tr '\0' '\n' < "/proc/${pid}/environ" 2>/dev/null | sed -n 's/^DISPLAY=//p' | head -n1)
        dbus=$(tr '\0' '\n' < "/proc/${pid}/environ" 2>/dev/null | sed -n 's/^DBUS_SESSION_BUS_ADDRESS=//p' | head -n1)
        if [ -n "$user" ] && [ -n "$dbus" ]; then
            su -s /bin/sh - "$user" -c "DISPLAY='${disp:-:0}' DBUS_SESSION_BUS_ADDRESS='$dbus' xfce4-screensaver-command --lock >/dev/null 2>&1" && LOCKED=1
        fi
    done
    if [ "$LOCKED" = 0 ]; then
        export XDG_SEAT_PATH="/org/freedesktop/DisplayManager/Seat0"
        /usr/bin/dm-tool lock 2>/dev/null || true
    fi
    sleep 0.4
fi
