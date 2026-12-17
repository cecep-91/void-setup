#!/usr/bin/env bash
# Module 20: Minimal GNOME 48 Wayland (gnome-core + GDM) + Intel/AMD graphics +
# native GNOME core apps (GNOME Terminal, Nautilus, Loupe, Papers, Text Editor, File Roller) +
# Firefox, mpv, exFAT/NTFS/MTP/SMB/AFC drives, CLI power tools & native input/power defaults.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/lib/common.sh"

require_root
require_void
resolve_target_user

log "Module 20: Installing minimal GNOME 48 Wayland (gnome-core + GDM), GPU drivers & core apps..."

# Note: do NOT install power-profiles-daemon alongside TLP (they conflict).
xbps_install \
    gnome-core gdm gnome-tweaks \
    mesa-dri vulkan-loader \
    gnome-terminal loupe papers gnome-text-editor file-roller gnome-calculator gnome-system-monitor \
    firefox mpv \
    udisks2 exfatprogs ntfs-3g gvfs-mtp gvfs-smb xdg-user-dirs \
    zip unzip 7zip zstd bzip2 xz gzip \
    ncdu fzf ripgrep fd zoxide bat eza
xbps_install_available unrar gvfs-afc

# Vulkan + video-acceleration stack for every detected GPU vendor (both if detection is impossible)
VENDORS="$(gpu_vendors)"
[ -n "$VENDORS" ] || VENDORS="8086 1002"
for v in $VENDORS; do
    case "$v" in
        8086) info "Intel graphics detected"; xbps_install_available intel-media-driver mesa-vulkan-intel ;;
        1002) info "AMD graphics detected";   xbps_install_available mesa-vulkan-radeon mesa-vaapi mesa-vdpau ;;
    esac
done

# QEMU/KVM guest integration: automatic display resize & clipboard via SPICE
if grep -qiE 'QEMU|KVM|Bochs' /sys/class/dmi/id/sys_vendor /sys/class/dmi/id/product_name 2>/dev/null \
    || lspci -n 2>/dev/null | grep -qE '(^|[[:space:]])(1af4|1b36):'; then
    info "QEMU/KVM virtual machine detected — installing SPICE guest agent..."
    xbps_install_available spice-vdagent
    enable_service spice-vdagentd
fi

# Switch display manager cleanly to GDM
disable_service lightdm
enable_service gdm

# Hardware-decoded mpv (VA-API on integrated GPU keeps playback cool & dGPU asleep)
install_file "${REPO_ROOT}/configs/mpv/mpv.conf" "${TARGET_HOME}/.config/mpv/mpv.conf" 0644
run_cmd chown -R "${TARGET_USER}:${TARGET_USER}" "${TARGET_HOME}/.config/mpv"

if [ "${DRY_RUN}" != "1" ]; then
    usermod -aG video "${TARGET_USER}" 2>/dev/null || true
    su -s /bin/sh - "${TARGET_USER}" -c xdg-user-dirs-update 2>/dev/null || true
fi

# Trim unused GNOME background daemons (~130-160 MB idle RAM & zero background indexing wakeups)
log "Disabling unused GNOME background daemons (Tracker indexer, Evolution alarm, Wacom/Printer/Smartcard/Sharing)..."
if [ "${DRY_RUN}" = "1" ]; then
    info "[dry-run] write Hidden=true autostart masks in ${TARGET_HOME}/.config/autostart/"
else
    mkdir -p "${TARGET_HOME}/.config/autostart"
    for desk in \
        localsearch-3.desktop \
        org.gnome.Evolution-alarm-notify.desktop \
        org.gnome.SettingsDaemon.PrintNotifications.desktop \
        org.gnome.SettingsDaemon.Sharing.desktop \
        org.gnome.SettingsDaemon.Smartcard.desktop \
        org.gnome.SettingsDaemon.Wacom.desktop; do
        printf '[Desktop Entry]\nType=Application\nName=%s\nHidden=true\n' "${desk%.desktop}" \
            > "${TARGET_HOME}/.config/autostart/${desk}"
    done
    chown -R "${TARGET_USER}:${TARGET_USER}" "${TARGET_HOME}/.config/autostart"
fi

# Pre-seed native GNOME input, WM, Nautilus, and power/lock defaults (works live or headless TTY)
log "Applying native GNOME input, windowing, Nautilus & power defaults..."
run_user_dbus '
# Touchpad ergonomics + 1:1 raw flat mouse acceleration for FPS/CS2
gsettings set org.gnome.desktop.peripherals.touchpad tap-to-click true
gsettings set org.gnome.desktop.peripherals.touchpad tap-and-drag true
gsettings set org.gnome.desktop.peripherals.touchpad natural-scroll true
gsettings set org.gnome.desktop.peripherals.touchpad disable-while-typing true
gsettings set org.gnome.desktop.peripherals.touchpad click-method "fingers"
gsettings set org.gnome.desktop.peripherals.mouse accel-profile "flat"
gsettings set org.gnome.desktop.peripherals.mouse speed 0.0

# Snappy keyboard repeat (230 ms delay, 35 Hz rate)
gsettings set org.gnome.desktop.peripherals.keyboard repeat true
gsettings set org.gnome.desktop.peripherals.keyboard delay 230
gsettings set org.gnome.desktop.peripherals.keyboard repeat-interval 28

# Centered new windows, edge tiling, dynamic workspaces
gsettings set org.gnome.mutter center-new-windows true
gsettings set org.gnome.mutter edge-tiling true
gsettings set org.gnome.mutter dynamic-workspaces true

# Nautilus modern defaults
gsettings set org.gtk.Settings.FileChooser sort-directories-first true 2>/dev/null || true
gsettings set org.gtk.gtk4.Settings.FileChooser sort-directories-first true 2>/dev/null || true
gsettings set org.gnome.nautilus.preferences show-delete-permanently true 2>/dev/null || true

# Disable Tracker3 background file indexing (Nautilus filename search still works)
gsettings set org.freedesktop.Tracker3.Miner.Files crawling-interval -2 2>/dev/null || true
gsettings set org.freedesktop.Tracker3.Miner.Files enable-monitors false 2>/dev/null || true

# Clean lock on idle & suspend (native GNOME + GDM)
gsettings set org.gnome.desktop.screensaver lock-enabled true
gsettings set org.gnome.desktop.screensaver lock-delay 0
gsettings set org.gnome.desktop.session idle-delay 600
gsettings set org.gnome.settings-daemon.plugins.power sleep-inactive-battery-type "suspend"
gsettings set org.gnome.settings-daemon.plugins.power sleep-inactive-battery-timeout 900
gsettings set org.gnome.settings-daemon.plugins.power sleep-inactive-ac-type "nothing"
' || warn "Failed to apply desktop GNOME gsettings."

ok "Module 20 (desktop) complete."
