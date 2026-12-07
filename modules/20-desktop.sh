#!/usr/bin/env bash
# Module 20: Minimal Xorg + Intel/AMD graphics (auto-detected) + XFCE 4.20 + LightDM +
# xfce4-terminal + Firefox + Thunar/gvfs/ntfs-3g/tumbler + desktop portals + viewers + lid-close lock.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/lib/common.sh"

require_root
require_void
resolve_target_user

log "Module 20: Installing Xorg, GPU drivers, minimal XFCE 4.20, LightDM, xfce4-terminal & core apps..."

xbps_install \
    xorg mesa-dri vulkan-loader \
    xfwm4 xfce4-session xfce4-panel xfce4-settings xfdesktop xfconf xfce4-screensaver \
    Thunar thunar-archive-plugin thunar-volman thunar-media-tags-plugin \
    xfce4-power-manager xfce4-pulseaudio-plugin xfce4-clipman-plugin xfce4-genmon-plugin xfce-polkit xfce4-docklike-plugin \
    lightdm lightdm-gtk-greeter gnome-keyring libsecret \
    udisks2 exfatprogs gvfs gvfs-mtp gvfs-smb ntfs-3g tumbler ffmpegthumbnailer xdg-user-dirs \
    xdg-desktop-portal xdg-desktop-portal-gtk \
    firefox xfce4-terminal pavucontrol xfce4-screenshooter brightnessctl blueman python3-gobject sct libinput-gestures \
    zip unzip 7zip zstd bzip2 xz gzip xarchiver ristretto mpv mousepad \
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

# Enable LightDM display manager
enable_service lightdm

# Configure hardware-decoded mpv (VA-API on the integrated GPU keeps playback cool)
install_file "${REPO_ROOT}/configs/mpv/mpv.conf" "${TARGET_HOME}/.config/mpv/mpv.conf" 0644
run_cmd chown -R "${TARGET_USER}:${TARGET_USER}" "${TARGET_HOME}/.config/mpv"

# Laptop touchpad ergonomics (tap-to-click, natural scroll, DWT) + flat external gaming mouse accel
install_file "${REPO_ROOT}/configs/xorg/30-input-libinput.conf" "/etc/X11/xorg.conf.d/30-input-libinput.conf" 0644

if [ "${DRY_RUN}" != "1" ]; then
    # video group enables passwordless brightnessctl; input group enables libinput-gestures
    usermod -aG video,input "${TARGET_USER}" 2>/dev/null || true
    udevadm trigger --subsystem-match=backlight 2>/dev/null || true
    su -s /bin/sh - "${TARGET_USER}" -c xdg-user-dirs-update 2>/dev/null || true

    # Auto-unlock gnome-keyring on LightDM password login (optional '-' rules never risk lockout)
    if [ -f /etc/pam.d/lightdm ] && ! grep -q 'pam_gnome_keyring\.so' /etc/pam.d/lightdm; then
        cp -n /etc/pam.d/lightdm /etc/pam.d/lightdm.bak 2>/dev/null || true
        tmp_pam="$(mktemp /etc/pam.d/lightdm.XXXXXX)"
        awk '
            /^auth[[:space:]]/     { last_auth = NR }
            /^password[[:space:]]/ { last_pass = NR }
            { lines[NR] = $0 }
            END {
                for (i = 1; i <= NR; i++) {
                    print lines[i]
                    if (i == last_auth) print "-auth       optional    pam_gnome_keyring.so"
                    if (i == last_pass) print "-password   optional    pam_gnome_keyring.so use_authtok"
                }
                print "-session    optional    pam_gnome_keyring.so auto_start"
            }
        ' /etc/pam.d/lightdm > "$tmp_pam"
        chmod 0644 "$tmp_pam"
        mv -f "$tmp_pam" /etc/pam.d/lightdm
    fi
fi

# Always lock screen via xfce4-screensaver (with LightDM fallback) before suspend / lid close
log "Configuring screen locker, keyring, USB auto-mount & auto-lock on suspend..."
install_file "${REPO_ROOT}/configs/elogind/10-lock.sh" "/etc/elogind/system-sleep/10-lock.sh" 0755

run_xfconf_session '
xfconf-query -c xfce4-session -p /general/LockCommand -n -t string -s "xflock4"
xfconf-query -c xfce4-session -p /general/SaveOnExit -n -t bool -s false
xfconf-query -c xfce4-session -p /general/AutoSave -n -t bool -s false
xfconf-query -c xfce4-session -p /general/PromptOnLogout -n -t bool -s false
xfconf-query -c xfce4-session -p /compat/LaunchGNOME -n -t bool -s true
xfconf-query -c xfce4-screensaver -p /saver/enabled -n -t bool -s true
xfconf-query -c xfce4-screensaver -p /saver/mode -n -t int -s 0
xfconf-query -c xfce4-screensaver -p /saver/idle-activation/enabled -n -t bool -s true
xfconf-query -c xfce4-screensaver -p /saver/idle-activation/delay -n -t int -s 10
xfconf-query -c xfce4-screensaver -p /lock/enabled -n -t bool -s true
xfconf-query -c xfce4-screensaver -p /lock/saver-activation/enabled -n -t bool -s true
xfconf-query -c xfce4-screensaver -p /lock/saver-activation/delay -n -t int -s 0
xfconf-query -c xfce4-screensaver -p /lock/sleep-activation -n -t bool -s true
xfconf-query -c thunar-volman -p /automount-drives/enabled -n -t bool -s true
xfconf-query -c thunar-volman -p /automount-media/enabled -n -t bool -s true
xfconf-query -c thunar-volman -p /autobrowse/enabled -n -t bool -s false
xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/lock-screen-suspend-hibernate -n -t bool -s true
xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/handle-brightness-keys -n -t bool -s false
xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/logind-handle-lid-switch -n -t bool -s false
xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/lid-action-on-battery -n -t uint -s 1
xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/lid-action-on-ac -n -t uint -s 1
xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/inactivity-on-battery -n -t uint -s 15
xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/blank-on-battery -n -t int -s 5
xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/dpms-on-battery-sleep -n -t uint -s 10
xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/dpms-on-battery-off -n -t uint -s 15
xfconf-query -c thunar -p /last-menubar-visible -n -t bool -s false
xfconf-query -c thunar -p /misc-middle-click-in-tab -n -t bool -s true
xfconf-query -c thunar -p /misc-folders-first -n -t bool -s true
xfconf-query -c thunar -p /misc-show-delete-action -n -t bool -s true
xfconf-query -c thunar -p /misc-date-style -n -t string -s "THUNAR_DATE_STYLE_SHORT"
xfconf-query -c thunar -p /misc-thumbnail-mode -n -t string -s "THUNAR_THUMBNAIL_MODE_ALWAYS"
xfconf-query -c thunar -p /misc-text-beside-icons -n -t bool -s false
xfconf-query -c xfce4-desktop -p /desktop-icons/style -n -t int -s 0
' || warn "Failed to apply desktop XFCE settings."

ok "Module 20 (desktop) complete."
