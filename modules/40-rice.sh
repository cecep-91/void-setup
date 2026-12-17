#!/usr/bin/env bash
# Module 40: Noir Glass Stealth Monochrome styling for GNOME 48 Wayland:
# - Inter + Fira Code + Nerd Fonts Symbols + subpixel LCD fontconfig
# - Monochrome grey Papirus-Dark icons + Bibata-Modern-Classic vector cursor + 3 dark 4K wallpapers
# - Native GNOME dark mode, Night Light ready, keyboard shortcuts (Super+Return/E/Q/T/1..4)
# - Fish + Starship + zoxide + eza + bat + Qt5/6 dark palette
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/lib/common.sh"

require_root
require_void
resolve_target_user

log "Module 40: Installing Orchis-Purple-Dark, golden GNOME extensions, fonts, icons, cursor & shell..."

xbps_install \
    fish-shell starship qt5ct qt6ct sassc \
    papirus-icon-theme papirus-folders adwaita-icon-theme \
    font-inter font-firacode nerd-fonts-symbols-ttf noto-fonts-ttf dejavu-fonts-ttf

# Monochrome grey Papirus folders
log "Applying monochrome grey Papirus folder icons..."
run_cmd papirus-folders -C grey --theme Papirus-Dark
run_cmd gtk-update-icon-cache -f /usr/share/icons/Papirus-Dark 2>/dev/null || true

# Crisp Bibata-Modern-Classic vector cursor
if [ "${DRY_RUN}" = "1" ]; then
    info "[dry-run] download Bibata-Modern-Classic cursor to /usr/share/icons/"
elif [ ! -d /usr/share/icons/Bibata-Modern-Classic ]; then
    log "Installing Bibata-Modern-Classic cursor theme..."
    mkdir -p /usr/share/icons
    curl -fsSL -o /tmp/bibata.tar.xz \
        "https://github.com/ful1e5/Bibata_Cursor/releases/latest/download/Bibata-Modern-Classic.tar.xz"
    tar -xf /tmp/bibata.tar.xz -C /usr/share/icons/
    rm -f /tmp/bibata.tar.xz
fi

# Default wallpaper (bundled from golden host for clean contrast against pitch-black Orchis) + curated extras
log "Installing default wallpaper and dark 4K extras in /usr/share/backgrounds/..."
if [ "${DRY_RUN}" = "1" ]; then
    info "[dry-run] install assets/wallpaper.jpg -> /usr/share/backgrounds/noir-default.jpg"
else
    mkdir -p /usr/share/backgrounds
    if [ -f "${REPO_ROOT}/assets/wallpaper.jpg" ]; then
        install -Dm0644 "${REPO_ROOT}/assets/wallpaper.jpg" /usr/share/backgrounds/noir-default.jpg
    fi
    [ -s /usr/share/backgrounds/noir-minimal-5k.jpg ] || \
        curl -fsSL -o /usr/share/backgrounds/noir-minimal-5k.jpg "https://w.wallhaven.cc/full/md/wallhaven-mdjrqy.jpg"
    [ -s /usr/share/backgrounds/noir-anime-4k.jpg ] || \
        curl -fsSL -o /usr/share/backgrounds/noir-anime-4k.jpg   "https://w.wallhaven.cc/full/zm/wallhaven-zmkwmv.jpg"
    chmod 644 /usr/share/backgrounds/*
fi

# Orchis dark themes (all dark accents, default Orchis-Purple-Dark: floating pill panel, Void logo, macOS buttons, primary & submenu)
log "Installing Orchis dark themes (-t all -s standard -i void -c dark --tweaks primary macos submenu)..."
if [ "${DRY_RUN}" = "1" ]; then
    info "[dry-run] install Orchis dark themes -> /usr/share/themes/Orchis*-Dark + ~/.config/gtk-4.0 links (Orchis-Purple-Dark)"
else
    if [ ! -f /usr/share/themes/Orchis-Purple-Dark/.void-noir-standard ]; then
        rm -rf /tmp/orchis-dl /usr/share/themes/Orchis*
        mkdir -p /tmp/orchis-dl /usr/share/themes
        curl -fsSL "https://github.com/vinceliuice/Orchis-theme/archive/refs/heads/master.tar.gz" \
            | tar -xzf - -C /tmp/orchis-dl --strip-components=1
        bash /tmp/orchis-dl/install.sh -d /usr/share/themes -t all -s standard -i void -c dark --tweaks primary macos submenu >/dev/null
        rm -rf /tmp/orchis-dl
        touch /usr/share/themes/Orchis-Purple-Dark/.void-noir-standard
        chmod -R a+rX /usr/share/themes/Orchis*
    fi
    rm -f "${TARGET_HOME}/.config/gtk-3.0/settings.ini" "${TARGET_HOME}/.config/gtk-4.0/settings.ini"
    if [ -d /usr/share/themes/Orchis-Purple-Dark/gtk-4.0 ]; then
        mkdir -p "${TARGET_HOME}/.config/gtk-4.0"
        ln -sfn /usr/share/themes/Orchis-Purple-Dark/gtk-4.0/assets       "${TARGET_HOME}/.config/gtk-4.0/assets"
        ln -sfn /usr/share/themes/Orchis-Purple-Dark/gtk-4.0/gtk.css      "${TARGET_HOME}/.config/gtk-4.0/gtk.css"
        ln -sfn /usr/share/themes/Orchis-Purple-Dark/gtk-4.0/gtk-dark.css "${TARGET_HOME}/.config/gtk-4.0/gtk-dark.css"
    fi
fi

# Golden set of 6 GNOME extensions (installed headlessly via extensions.gnome.org API — zero periodic timer wakeups)
log "Installing golden GNOME extensions (headless-safe)..."
if [ "${DRY_RUN}" = "1" ]; then
    info "[dry-run] download & compile schemas for 5 EGO extensions + enable system user-theme"
else
    SHELL_MAJOR="$(gnome-shell --version 2>/dev/null | awk '{print int($3)}' || echo 48)"
    [ -n "$SHELL_MAJOR" ] && [ "$SHELL_MAJOR" -gt 0 ] 2>/dev/null || SHELL_MAJOR=48
    EXT_BASE="${TARGET_HOME}/.local/share/gnome-shell/extensions"
    mkdir -p "$EXT_BASE"

    /usr/bin/python3 - "$SHELL_MAJOR" "$EXT_BASE" <<'PY'
import io, json, shutil, subprocess, sys, urllib.parse, urllib.request, zipfile
from pathlib import Path

shell_ver, ext_base = sys.argv[1], Path(sys.argv[2])
uuids = [
    "AlphabeticalAppGrid@stuarthayhurst",
    "appindicatorsupport@rgcjonas.gmail.com",
    "blur-my-shell@aunetx",
    "caffeine@patapon.info",
    "clipboard-indicator@tudmotu.com",
]

for uuid in uuids:
    dest = ext_base / uuid
    if not (dest / "metadata.json").is_file():
        info_url = f"https://extensions.gnome.org/extension-info/?uuid={urllib.parse.quote(uuid)}&shell_version={shell_ver}"
        req = urllib.request.Request(info_url, headers={"User-Agent": "void-noir-glass/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            meta = json.loads(resp.read().decode("utf-8"))
        dl_path = meta.get("download_url")
        if not dl_path:
            raise RuntimeError(f"No download_url for {uuid} on GNOME Shell {shell_ver}")
        dl_url = "https://extensions.gnome.org" + dl_path
        req_zip = urllib.request.Request(dl_url, headers={"User-Agent": "void-noir-glass/1.0"})
        with urllib.request.urlopen(req_zip, timeout=60) as resp:
            data = resp.read()
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            zf.extractall(dest)
        print(f"    installed {uuid} (v{meta.get('version', '?')})")
    schemas = dest / "schemas"
    if schemas.is_dir():
        subprocess.run(["glib-compile-schemas", str(schemas)], check=True)
PY
    chown "${TARGET_USER}:${TARGET_USER}" "${TARGET_HOME}/.local" "${TARGET_HOME}/.local/share"
    chown -R "${TARGET_USER}:${TARGET_USER}" "${TARGET_HOME}/.local/share/gnome-shell"
fi

# User configs: fontconfig, fish, starship, bash fallback, Qt5/6 dark
if [ "${DRY_RUN}" = "1" ]; then
    info "[dry-run] write fontconfig, fish, starship, qt5ct/qt6ct & environment.d configs"
else
    mkdir -p \
        "${TARGET_HOME}/.config/fontconfig" \
        "${TARGET_HOME}/.config/fish" \
        "${TARGET_HOME}/.config/environment.d" \
        "${TARGET_HOME}/.config/qt5ct" \
        "${TARGET_HOME}/.config/qt6ct" \
        "${TARGET_HOME}/Pictures/Wallpapers"

    cat <<'EOF' > "${TARGET_HOME}/.config/fontconfig/fonts.conf"
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
<fontconfig>
  <match target="font">
    <edit name="antialias" mode="assign"><bool>true</bool></edit>
    <edit name="hinting" mode="assign"><bool>true</bool></edit>
    <edit name="hintstyle" mode="assign"><const>hintslight</const></edit>
    <edit name="rgba" mode="assign"><const>rgb</const></edit>
    <edit name="lcdfilter" mode="assign"><const>lcddefault</const></edit>
  </match>
  <alias>
    <family>sans-serif</family>
    <prefer><family>Inter</family><family>Noto Sans</family></prefer>
  </alias>
  <alias>
    <family>monospace</family>
    <prefer><family>Fira Code</family><family>Symbols Nerd Font Mono</family><family>Noto Sans Mono</family></prefer>
  </alias>
</fontconfig>
EOF

    cat <<'EOF' > "${TARGET_HOME}/.config/starship.toml"
add_newline = false
format = "$directory$git_branch$git_status$character"

[directory]
style = "bold #F3F3F5"
truncation_length = 3
truncate_to_repo = true

[git_branch]
symbol = " "
style = "#A6A6B0"
format = "[$symbol$branch]($style) "

[git_status]
style = "#E4E4EA"
format = "([$all_status$ahead_behind]($style) )"

[character]
success_symbol = "[❯](bold #E4E4EA) "
error_symbol = "[❯](bold #F27474) "
EOF

    cat <<'EOF' > "${TARGET_HOME}/.config/fish/config.fish"
set -g fish_greeting ""
set -gx BAT_THEME ansi
fish_add_path ~/.local/bin
if status is-interactive
    command -q starship; and starship init fish | source
    command -q zoxide; and zoxide init fish | source
    command -q eza; and alias ll 'eza -la --icons --group-directories-first'
end
EOF

    cat <<'EOF' > "${TARGET_HOME}/.config/environment.d/10-noir-glass.conf"
QT_QPA_PLATFORMTHEME=qt6ct
BAT_THEME=ansi
EOF

    for qtver in qt5ct qt6ct; do
        cat <<'EOF' > "${TARGET_HOME}/.config/${qtver}/${qtver}.conf"
[Appearance]
icon_theme=Papirus-Dark
style=Fusion

[Fonts]
fixed="Fira Code,10.5,-1,5,50,0,0,0,0,0"
general="Inter,10,-1,5,50,0,0,0,0,0"
EOF
    done

    touch "${TARGET_HOME}/.bashrc"
    grep -q 'starship init bash' "${TARGET_HOME}/.bashrc" || \
        printf '\neval "$(starship init bash)"\n' >> "${TARGET_HOME}/.bashrc"
    grep -q 'zoxide init bash' "${TARGET_HOME}/.bashrc" || \
        printf 'command -v zoxide >/dev/null 2>&1 && eval "$(zoxide init bash)"\n' >> "${TARGET_HOME}/.bashrc"
    if [ -x /usr/bin/fish ]; then
        chsh -s /usr/bin/fish "${TARGET_USER}"
    fi

    chown -R "${TARGET_USER}:${TARGET_USER}" \
        "${TARGET_HOME}/.config" "${TARGET_HOME}/.bashrc" "${TARGET_HOME}/Pictures"
fi

# Apply native GNOME dark appearance, typography, wallpaper & keyboard ergonomics
log "Applying GNOME dark theme, Inter/Fira Code fonts, wallpaper & shortcuts..."
run_user_dbus "$(cat <<'GSETTINGS'
# Dark mode, Orchis-Purple-Dark, typography, icons & cursor
gsettings set org.gnome.desktop.interface color-scheme 'prefer-dark'
gsettings set org.gnome.desktop.interface gtk-theme 'Orchis-Purple-Dark'
gsettings set org.gnome.desktop.interface accent-color 'purple' 2>/dev/null || true
gsettings set org.gnome.desktop.interface font-name 'Inter 10'
gsettings set org.gnome.desktop.interface document-font-name 'Inter 10'
gsettings set org.gnome.desktop.interface monospace-font-name 'Fira Code 10.5'
gsettings set org.gnome.desktop.interface font-antialiasing 'rgba'
gsettings set org.gnome.desktop.interface font-hinting 'slight'
gsettings set org.gnome.desktop.interface icon-theme 'Papirus-Dark'
gsettings set org.gnome.desktop.interface cursor-theme 'Bibata-Modern-Classic'
gsettings set org.gnome.desktop.interface cursor-size 22
gsettings set org.gnome.desktop.interface clock-format '24h'
gsettings set org.gnome.desktop.interface clock-show-weekday true
gsettings set org.gnome.desktop.interface clock-show-date true
gsettings set org.gnome.desktop.interface show-battery-percentage true

# Enable golden 6 extensions + pinned dock apps + load portable golden settings via dconf
gsettings set org.gnome.shell disable-user-extensions false
gsettings set org.gnome.shell enabled-extensions "['AlphabeticalAppGrid@stuarthayhurst', 'appindicatorsupport@rgcjonas.gmail.com', 'blur-my-shell@aunetx', 'caffeine@patapon.info', 'clipboard-indicator@tudmotu.com', 'user-theme@gnome-shell-extensions.gcampax.github.com']"
gsettings set org.gnome.shell favorite-apps "['org.gnome.Nautilus.desktop', 'org.gnome.Terminal.desktop', 'firefox.desktop', 'steam.desktop', 'discord.desktop', 'heroic.desktop']"

# Default wallpaper (light + dark + lock screen)
WALL='file:///usr/share/backgrounds/noir-default.jpg'
gsettings set org.gnome.desktop.background picture-uri "$WALL"
gsettings set org.gnome.desktop.background picture-uri-dark "$WALL"
gsettings set org.gnome.desktop.background picture-options 'zoom'
gsettings set org.gnome.desktop.screensaver picture-uri "$WALL"

# GNOME Terminal: inherit system Orchis dark theme colors
dconf write /org/gnome/terminal/legacy/profiles:/:b1dcc9dd-5262-4d8d-a863-c897e6d979b9/use-theme-colors "true"

# Clean window buttons & keyboard ergonomics
gsettings set org.gnome.desktop.wm.preferences button-layout 'appmenu:minimize,maximize,close'
gsettings set org.gnome.desktop.wm.keybindings close "['<Alt>F4']"
gsettings set org.gnome.desktop.wm.keybindings show-desktop "['<Super>d']"
gsettings set org.gnome.shell.keybindings show-screenshot-ui "['Print', '<Super>q']"
for i in 1 2 3 4; do
    gsettings set org.gnome.shell.keybindings "switch-to-application-${i}" "[]"
    gsettings set org.gnome.desktop.wm.keybindings "switch-to-workspace-${i}" "['<Super>${i}']"
    gsettings set org.gnome.desktop.wm.keybindings "move-to-workspace-${i}" "['<Super><Shift>${i}']"
done

# Custom shortcuts: Super+Return / Ctrl+Alt+T (GNOME Terminal), Super+E (Nautilus), Super+T (Thermal Profile)
BASE="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings"
gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings \
    "['${BASE}/custom0/', '${BASE}/custom1/', '${BASE}/custom2/', '${BASE}/custom3/']"

set_kb() {
    local idx="$1" name="$2" cmd="$3" bind="$4"
    local p="org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:${BASE}/custom${idx}/"
    gsettings set "$p" name "$name"
    gsettings set "$p" command "$cmd"
    gsettings set "$p" binding "$bind"
}
set_kb 0 "Terminal"        "gnome-terminal"                      "<Super>Return"
set_kb 1 "Terminal (Alt)"  "gnome-terminal"                      "<Primary><Alt>t"
set_kb 2 "Files"           "nautilus"                            "<Super>e"
set_kb 3 "Thermal Profile" "/usr/local/bin/thermal-profile menu" "<Super>t"
GSETTINGS
)" || warn "Failed to apply GNOME rice gsettings."

# Load full portable golden extension settings (Blur my Shell, Caffeine, Clipboard Indicator, User Themes)
if [ -f "${REPO_ROOT}/configs/gnome/extensions.dconf" ]; then
    EXT_DCONF_PAYLOAD="$(cat "${REPO_ROOT}/configs/gnome/extensions.dconf")"
    run_user_dbus "dconf load /org/gnome/shell/extensions/ <<'DCONF'
${EXT_DCONF_PAYLOAD}
DCONF" || warn "Failed to load GNOME extension dconf settings."
fi

ok "Module 40 (rice) complete."
