#!/usr/bin/env bash
# purge-xfce.sh — Completely removes XFCE, LightDM, X11 rice daemons, orphan deps,
# generated configs, scripts, sudoers, and logs before migrating to clean GNOME Wayland.
# Never touches personal data (~/Games, ~/Codes, ~/Pictures, Steam, Heroic, ~/.ssh).
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/lib/common.sh"

require_root
require_void
resolve_target_user

log "Purging XFCE, LightDM, and X11 rice packages, configs, scripts & logs for '${TARGET_USER}'..."

# 1. Stop LightDM, Avahi & user X11/XFCE daemons cleanly
disable_service lightdm
disable_service avahi-daemon
if [ "${DRY_RUN}" != "1" ]; then
    sv down lightdm 2>/dev/null || true
    sv down avahi-daemon 2>/dev/null || true
    for proc in xfce4-panel xfwm4 xfdesktop xfconfd xfce4-screensaver dunst xcape conky cava nm-applet blueman-applet libinput-gestures; do
        pkill -u "${TARGET_USER}" -f "$proc" 2>/dev/null || true
    done
    [ -r "/run/user/${TARGET_UID}/auto-compositor.pid" ] && kill "$(cat "/run/user/${TARGET_UID}/auto-compositor.pid")" 2>/dev/null || true
    pkill -u "${TARGET_USER}" -f '[a]uto-compositor.sh' 2>/dev/null || true
fi

# 2. Remove every XFCE, LightDM, and X11-rice package (only those actually installed)
PURGE_PKGS=(
    xfwm4 xfce4-session xfce4-panel xfce4-settings xfdesktop xfconf xfce4-screensaver
    xfce4-power-manager xfce4-pulseaudio-plugin xfce4-clipman-plugin xfce4-genmon-plugin
    xfce-polkit xfce4-docklike-plugin xfce4-terminal xfce4-screenshooter xfce4-notifyd
    exo garcon libxfce4ui libxfce4panel libxfce4util libxfce4windowing
    Thunar thunar-archive-plugin thunar-volman thunar-media-tags-plugin tumbler ffmpegthumbnailer
    lightdm lightdm-gtk-greeter liblightdm-gobject xdg-desktop-portal-gtk
    rofi rofi-calc rofi-emoji dunst conky cava skippy-xd xcolor xcape wmctrl xdotool
    maim scrot xclip xclipboard sct libinput-gestures blueman network-manager-applet brightnessctl
    xarchiver ristretto mousepad pavucontrol avahi nss-mdns xinit xorg xorg-minimal
)

TO_REMOVE=()
for p in "${PURGE_PKGS[@]}"; do
    if [ "${DRY_RUN}" = "1" ] || xbps-query "$p" >/dev/null 2>&1; then
        TO_REMOVE+=("$p")
    fi
done

if [ "${#TO_REMOVE[@]}" -gt 0 ]; then
    run_cmd xbps-remove -Ry "${TO_REMOVE[@]}"
fi

# 3. Sweep all orphaned dependencies and obsolete package cache
log "Sweeping orphaned dependencies & XBPS cache..."
run_cmd xbps-remove -yo
run_cmd xbps-remove -O

# 4. Remove system-level LightDM / X11-rice configs, helpers, sudoers & logs
SYS_PATHS=(
    /etc/X11/xorg.conf.d/30-input-libinput.conf
    /etc/elogind/system-sleep/10-lock.sh
    /etc/sudoers.d/zz-noir-greeter-bg
    /usr/local/bin/noir-set-greeter-bg
    /etc/lightdm
    /usr/share/themes/Noir-Glass
    /usr/share/themes/Astolfo-Noir
    /var/log/lightdm
    /var/cache/lightdm
    /var/lib/lightdm
    /var/lib/lightdm-data
)
for path in "${SYS_PATHS[@]}"; do
    if [ "${DRY_RUN}" = "1" ]; then
        info "[dry-run] rm -rf $path"
    elif [ -e "$path" ] || [ -L "$path" ]; then
        rm -rf "$path"
    fi
done
if [ "${DRY_RUN}" != "1" ]; then
    rm -f /var/log/Xorg*.log* 2>/dev/null || true
    if [ -f /etc/nsswitch.conf ]; then
        sed -i -E '/^hosts:/s/[[:space:]]+mdns(_minimal)?([[:space:]]+\[[^]]+\])?//g' /etc/nsswitch.conf
    fi
fi

# 5. Remove user-level XFCE / Rofi / Dunst / Conky / Thunar configs, scripts & caches
USER_PATHS=(
    "${TARGET_HOME}/.config/xfce4"
    "${TARGET_HOME}/.config/Thunar"
    "${TARGET_HOME}/.config/rofi"
    "${TARGET_HOME}/.config/dunst"
    "${TARGET_HOME}/.config/conky"
    "${TARGET_HOME}/.config/cava"
    "${TARGET_HOME}/.config/noir-glass"
    "${TARGET_HOME}/.config/skippy-xd"
    "${TARGET_HOME}/.config/libinput-gestures.conf"
    "${TARGET_HOME}/.config/mimeapps.list"
    "${TARGET_HOME}/.config/gtk-3.0/gtk.css"
    "${TARGET_HOME}/.config/gtk-3.0/settings.ini"
    "${TARGET_HOME}/.config/gtk-4.0/gtk.css"
    "${TARGET_HOME}/.config/gtk-4.0/settings.ini"
    "${TARGET_HOME}/.config/autostart/conky-widgets.desktop"
    "${TARGET_HOME}/.config/autostart/noir-glass-display-sync.desktop"
    "${TARGET_HOME}/.config/autostart/auto-compositor.desktop"
    "${TARGET_HOME}/.config/autostart/dunst.desktop"
    "${TARGET_HOME}/.config/autostart/xcape.desktop"
    "${TARGET_HOME}/.config/autostart/libinput-gestures.desktop"
    "${TARGET_HOME}/.config/autostart/gaming-display.desktop"
    "${TARGET_HOME}/.config/autostart/nm-applet.desktop"
    "${TARGET_HOME}/.config/autostart/xfce4-clipman-plugin-autostart.desktop"
    "${TARGET_HOME}/.config/autostart/at-spi-dbus-bus.desktop"
    "${TARGET_HOME}/.config/autostart/picom.desktop"
    "${TARGET_HOME}/.local/bin/noir-power-menu.py"
    "${TARGET_HOME}/.local/bin/noir-osd.sh"
    "${TARGET_HOME}/.local/bin/noir-set-wallpaper.sh"
    "${TARGET_HOME}/.local/bin/noir-find-here.sh"
    "${TARGET_HOME}/.local/bin/noir-color-pick.sh"
    "${TARGET_HOME}/.local/bin/noir-window-op.sh"
    "${TARGET_HOME}/.local/bin/noir-glass-display-sync.sh"
    "${TARGET_HOME}/.local/bin/auto-compositor.sh"
    "${TARGET_HOME}/.local/bin/dnd-status.sh"
    "${TARGET_HOME}/.local/bin/dnd-toggle.sh"
    "${TARGET_HOME}/.local/bin/nightlight-status.sh"
    "${TARGET_HOME}/.local/bin/nightlight-toggle.sh"
    "${TARGET_HOME}/.local/bin/start-gestures.sh"
    "${TARGET_HOME}/.local/bin/screenshot-region.sh"
    "${TARGET_HOME}/.local/bin/setup-gaming-display.sh"
    "${TARGET_HOME}/.local/bin/wifi-status.sh"
    "${TARGET_HOME}/.local/bin/bt-status.sh"
    "${TARGET_HOME}/.themes/Noir-Glass"
    "${TARGET_HOME}/.themes/Astolfo-Noir"
    "${TARGET_HOME}/.xprofile"
    "${TARGET_HOME}/.xsession-errors"
    "${TARGET_HOME}/.xsession-errors.old"
    "${TARGET_HOME}/.cache/xfce4"
    "${TARGET_HOME}/.cache/sessions"
    "${TARGET_HOME}/.cache/dunst"
    "${TARGET_HOME}/.cache/rofi"
    "${TARGET_HOME}/.cache/skippy-xd"
    "${TARGET_HOME}/.cache/thumbnails"
)
for path in "${USER_PATHS[@]}"; do
    if [ "${DRY_RUN}" = "1" ]; then
        info "[dry-run] rm -rf $path"
    elif [ -e "$path" ] || [ -L "$path" ]; then
        rm -rf "$path"
    fi
done

# Clean runtime leftovers
if [ "${DRY_RUN}" != "1" ]; then
    rm -f "/run/user/${TARGET_UID}/auto-compositor.pid" "/run/user/${TARGET_UID}/auto-compositor.dnd" \
          "/run/user/${TARGET_UID}/noir-power-menu.pid" /dev/shm/cava_bars 2>/dev/null || true
fi

ok "XFCE, LightDM & X11 rice completely purged (zero orphan deps, configs, scripts, or logs left)."
