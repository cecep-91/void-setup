#!/usr/bin/env bash
# Module 50: Gaming stack & optimizations:
# - Steam + Heroic Games Launcher + latest Proton-CachyOS & GE-Proton (fetched dynamically via GitHub API)
# - 32-bit drivers (auto-matches the detected Intel/AMD/NVIDIA GPUs + Mesa/Vulkan/PipeWire)
# - gamescope (Wayland 4:3/custom resolution scaling), GameMode, MangoHud (stealth monochrome), Vulkan-Tools
# - Native Discord (no autostart, optional via INSTALL_DISCORD=0)
# - Sysctl (vm.max_map_count, RAM-scaled min_free_kbytes), PAM limits, watchdog off
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/lib/common.sh"

require_root
require_void
resolve_target_user

log "Module 50: Installing Steam, 32-bit gaming drivers, GameMode & MangoHud..."

GAMING_PKGS=(
    steam steam-udev-rules
    mesa-dri-32bit vulkan-loader-32bit
    libglvnd-32bit libdrm-32bit libgcc-32bit libstdc++-32bit gnutls-32bit
    libpipewire-32bit alsa-pipewire-32bit pipewire-32bit libpulseaudio-32bit
    gamemode libgamemode-32bit
    MangoHud MangoHud-32bit
    gamescope Vulkan-Tools
    libatomic libXScrnSaver
)

# 32-bit Vulkan driver for every detected GPU vendor (both Mesa drivers if detection is impossible)
VENDORS="$(gpu_vendors)"
[ -n "$VENDORS" ] || VENDORS="8086 1002"
for v in $VENDORS; do
    case "$v" in
        8086) GAMING_PKGS+=(mesa-vulkan-intel-32bit) ;;
        1002) GAMING_PKGS+=(mesa-vulkan-radeon-32bit) ;;
    esac
done

# Match the installed NVIDIA driver branch automatically (never mix nvidia580 with nvidia 595!)
if [ "${DRY_RUN}" = "1" ]; then
    GAMING_PKGS+=(nvidia580-libs-32bit)
elif xbps-query nvidia580 >/dev/null 2>&1; then
    GAMING_PKGS+=(nvidia580-libs-32bit)
elif xbps-query nvidia >/dev/null 2>&1; then
    GAMING_PKGS+=(nvidia-libs-32bit)
fi

xbps_install_available "${GAMING_PKGS[@]}"

# 1. Kernel sysctl, BBR module, I/O schedulers, PAM limits, GameMode group & configs
log "Applying gaming sysctl, BBR, I/O schedulers, ulimit, GameMode & MangoHud configs..."
install_file "${REPO_ROOT}/configs/sysctl/99-gaming.conf"             "/etc/sysctl.d/99-gaming.conf"              0644
install_file "${REPO_ROOT}/configs/modprobe/bbr-modules-load.conf"    "/etc/modules-load.d/bbr.conf"              0644
install_file "${REPO_ROOT}/configs/udev/60-schedulers.rules"          "/etc/udev/rules.d/60-schedulers.rules"     0644
install_file "${REPO_ROOT}/configs/limits/99-gaming.conf"             "/etc/security/limits.d/99-gaming.conf"     0644
install_file "${REPO_ROOT}/configs/gamemode/gamemode.ini"             "${TARGET_HOME}/.config/gamemode.ini"       0644
install_file "${REPO_ROOT}/configs/mangohud/MangoHud.conf"            "${TARGET_HOME}/.config/MangoHud/MangoHud.conf" 0644

# vm.min_free_kbytes = 1% of RAM clamped to 64-256 MiB (scales from 4 GB to 64 GB machines)
MEM_KB="$(awk '/^MemTotal:/ {print $2}' /proc/meminfo 2>/dev/null || echo 16000000)"
MIN_FREE_KB=$(( MEM_KB / 100 ))
[ "$MIN_FREE_KB" -lt 65536 ] && MIN_FREE_KB=65536
[ "$MIN_FREE_KB" -gt 262144 ] && MIN_FREE_KB=262144
if [ "${DRY_RUN}" = "1" ]; then
    info "[dry-run] write /etc/sysctl.d/99-gaming-mem.conf (vm.min_free_kbytes = ${MIN_FREE_KB})"
else
    printf '# 1%% of RAM, clamped to 64-256 MiB\nvm.min_free_kbytes = %s\n' "$MIN_FREE_KB" > /etc/sysctl.d/99-gaming-mem.conf
    modprobe tcp_bbr 2>/dev/null || true
    modprobe sch_fq_codel 2>/dev/null || true
    sysctl --system >/dev/null 2>&1 || true
    udevadm control --reload-rules 2>/dev/null || true
    udevadm trigger --subsystem-match=block 2>/dev/null || true
    usermod -aG gamemode "${TARGET_USER}" 2>/dev/null || true
fi

# Disable the 10 ms split-lock #AC trap (Intel 12th gen+) and the hardware watchdog (Intel/AMD)
case "$(cpu_vendor)" in
    intel)
        grub_add_param "split_lock_detect=off"
        grub_add_param "modprobe.blacklist=iTCO_wdt" ;;
    amd)
        grub_add_param "modprobe.blacklist=sp5100_tco" ;;
esac
grub_add_param "nowatchdog"
grub_commit

# Transparent Hugepages: background-deferred allocation to cut TLB misses without compaction stalls
if [ "${DRY_RUN}" != "1" ]; then
    [ -w /sys/kernel/mm/transparent_hugepage/enabled ] && echo always > /sys/kernel/mm/transparent_hugepage/enabled || true
    [ -w /sys/kernel/mm/transparent_hugepage/defrag ] && echo defer+madvise > /sys/kernel/mm/transparent_hugepage/defrag || true
    if [ -f /etc/rc.local ] && ! grep -q 'transparent_hugepage/defrag' /etc/rc.local; then
        printf '\n# Gaming THP: always + background-deferred defrag (no compaction stutters)\necho always > /sys/kernel/mm/transparent_hugepage/enabled 2>/dev/null || true\necho defer+madvise > /sys/kernel/mm/transparent_hugepage/defrag 2>/dev/null || true\n' >> /etc/rc.local
    fi
fi

# 2. Ensure ownership on GameMode & MangoHud user configs
if [ "${DRY_RUN}" != "1" ]; then
    chown -R "${TARGET_USER}:${TARGET_USER}" \
        "${TARGET_HOME}/.config/gamemode.ini" \
        "${TARGET_HOME}/.config/MangoHud"
fi

# 3. Native official Discord (no autostart!)
if [ "${INSTALL_DISCORD}" = "1" ]; then
    log "Installing native official Discord into /opt/discord (autostart disabled)..."
    if [ "${DRY_RUN}" = "1" ]; then
        info "[dry-run] download Discord Linux tarball -> /opt/discord, /usr/local/bin/discord, discord.desktop (no autostart)"
    else
        if [ ! -x /opt/discord/discord ]; then
            mkdir -p /opt /tmp/discord-dl
            curl -fSL "https://discord.com/api/download?platform=linux&format=tar.gz" -o /tmp/discord-dl/discord.tar.gz
            rm -rf /opt/discord
            tar -xzf /tmp/discord-dl/discord.tar.gz -C /tmp/discord-dl/
            mv /tmp/discord-dl/Discord /opt/discord
            rm -rf /tmp/discord-dl
            chmod -R a+rX /opt/discord
        fi

        cat <<'EOF' > /usr/local/bin/discord
#!/bin/sh
exec /opt/discord/discord --enable-gpu-rasterization --enable-zero-copy "$@"
EOF
        chmod 755 /usr/local/bin/discord

        cat <<'EOF' > /usr/share/applications/discord.desktop
[Desktop Entry]
Name=Discord
StartupWMClass=discord
Comment=All-in-one voice and text chat for gamers
GenericName=Internet Messenger
Exec=/usr/local/bin/discord --url -- %u
Icon=discord
Type=Application
Categories=Network;InstantMessaging;
MimeType=x-scheme-handler/discord;
Path=/opt/discord
EOF
        update-desktop-database /usr/share/applications 2>/dev/null || true

        # Disable auto-startup & host update lock
        mkdir -p "${TARGET_HOME}/.config/discord"
        python3 -c '
import json, pathlib, sys
p = pathlib.Path(sys.argv[1])
d = json.loads(p.read_text()) if p.exists() else {}
d["SKIP_HOST_UPDATE"] = True
d["OPEN_ON_STARTUP"] = False
d["MINIMIZE_TO_TRAY"] = True
p.write_text(json.dumps(d, indent=2) + "\n")
' "${TARGET_HOME}/.config/discord/settings.json"
        chown -R "${TARGET_USER}:${TARGET_USER}" "${TARGET_HOME}/.config/discord"

        # Pre-bootstrap client binary if not yet bootstrapped
        if [ ! -x "${TARGET_HOME}/.config/discord/Discord" ] && [ -x /opt/discord/updater_bootstrap ]; then
            log "Bootstrapping Discord client binary (headless)..."
            su -s /bin/sh - "${TARGET_USER}" -c "/opt/discord/updater_bootstrap --no-gui '${TARGET_HOME}/.config/discord' stable https://updates.discord.com/" || true
        fi
    fi
else
    info "Skipping Discord installation (--no-discord)."
fi

# 4. Heroic Games Launcher (latest release from GitHub API -> /opt/heroic)
log "Ensuring latest Heroic Games Launcher is installed in /opt/heroic..."
if [ "${DRY_RUN}" = "1" ]; then
    info "[dry-run] fetch latest Heroic-*-linux-x64.tar.xz -> /opt/heroic, /usr/local/bin/heroic, heroic.desktop"
else
    HEROIC_INFO="$(/usr/bin/python3 - <<'PY'
import json, urllib.request
req = urllib.request.Request(
    "https://api.github.com/repos/Heroic-Games-Launcher/HeroicGamesLauncher/releases/latest",
    headers={"User-Agent": "void-noir-glass/1.0"},
)
with urllib.request.urlopen(req, timeout=20) as r:
    data = json.loads(r.read().decode("utf-8"))
tag = data.get("tag_name", "")
url = next((a["browser_download_url"] for a in data.get("assets", []) if a["name"].endswith("-linux-x64.tar.xz")), "")
if tag and url:
    print(f"{tag}|{url}")
PY
)" || true
    if [ -n "$HEROIC_INFO" ]; then
        HEROIC_TAG="${HEROIC_INFO%%|*}"
        HEROIC_URL="${HEROIC_INFO#*|}"
        CUR_TAG="$(cat /opt/heroic/.version 2>/dev/null || true)"
        if [ ! -x /opt/heroic/heroic ] || [ "$CUR_TAG" != "$HEROIC_TAG" ]; then
            info "Downloading Heroic ${HEROIC_TAG}..."
            rm -rf /tmp/heroic-dl
            mkdir -p /tmp/heroic-dl /opt/heroic
            curl -fSL "$HEROIC_URL" -o /tmp/heroic-dl/heroic.tar.xz
            rm -rf /opt/heroic/*
            tar -xJf /tmp/heroic-dl/heroic.tar.xz -C /opt/heroic --strip-components=1
            printf '%s\n' "$HEROIC_TAG" > /opt/heroic/.version
            chmod -R a+rX /opt/heroic
            rm -rf /tmp/heroic-dl
        fi
        ln -sfn /opt/heroic/heroic /usr/local/bin/heroic
        if [ -f /opt/heroic/resources/app.asar.unpacked/build/icon.png ]; then
            install -Dm0644 /opt/heroic/resources/app.asar.unpacked/build/icon.png /usr/share/icons/hicolor/512x512/apps/heroic.png
        fi
        cat <<'EOF' > /usr/share/applications/heroic.desktop
[Desktop Entry]
Name=Heroic Games Launcher
Comment=Native Games Launcher for Epic, GOG, Amazon, and Sideloaded Games
Exec=/usr/local/bin/heroic %U
Icon=heroic
Terminal=false
Type=Application
Categories=Game;
MimeType=x-scheme-handler/heroic;
StartupWMClass=Heroic
EOF
        update-desktop-database /usr/share/applications 2>/dev/null || true
    else
        warn "Could not query latest Heroic release from GitHub — skipping."
    fi
fi

# 5. Latest Proton-CachyOS (auto x86_64_v3 on AVX2/BMI2/FMA CPUs) & GE-Proton -> Steam/Heroic compatibilitytools.d
log "Ensuring latest Proton-CachyOS and GE-Proton are installed in Steam compatibilitytools.d..."
if [ "${DRY_RUN}" = "1" ]; then
    info "[dry-run] fetch latest CachyOS/proton-cachyos & GloriousEggroll/proton-ge-custom -> ${TARGET_HOME}/.local/share/Steam/compatibilitytools.d/"
else
    COMPAT_DIR="${TARGET_HOME}/.local/share/Steam/compatibilitytools.d"
    mkdir -p "$COMPAT_DIR"
    /usr/bin/python3 - "$COMPAT_DIR" <<'PY'
import json, pathlib, subprocess, sys, tempfile, urllib.request

compat = pathlib.Path(sys.argv[1])
cpuinfo = pathlib.Path("/proc/cpuinfo").read_text(errors="ignore")
flags = set(cpuinfo.split())
use_v3 = {"avx2", "bmi2", "fma"}.issubset(flags)

def latest_asset(repo, matcher):
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/releases/latest",
        headers={"User-Agent": "void-noir-glass/1.0"},
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode("utf-8"))
    for a in data.get("assets", []):
        if matcher(a["name"]):
            return a["name"], a["browser_download_url"]
    return None, None

targets = [
    ("CachyOS/proton-cachyos", lambda n: (
        n.endswith("-x86_64_v3.tar.xz") if use_v3 else n.endswith("-x86_64.tar.xz")
    ) and "-llvm" not in n),
    ("GloriousEggroll/proton-ge-custom", lambda n: (
        n.endswith(".tar.gz") and "aarch64" not in n and "arm64" not in n
    )),
]

for repo, matcher in targets:
    try:
        name, url = latest_asset(repo, matcher)
    except Exception as e:
        print(f"    [!] Failed to query {repo}: {e}")
        continue
    if not name or not url:
        print(f"    [!] No matching asset in {repo}")
        continue
    stem = name.removesuffix(".tar.xz").removesuffix(".tar.gz")
    if (compat / stem).is_dir():
        print(f"    already installed: {stem}")
        continue
    print(f"    downloading {name}...")
    with tempfile.TemporaryDirectory(prefix="proton-dl-") as td:
        arc = pathlib.Path(td) / name
        subprocess.run(["curl", "-fSL", url, "-o", str(arc)], check=True)
        subprocess.run(["tar", "-xf", str(arc), "-C", str(compat)], check=True)
    print(f"    installed: {stem}")
PY
    chown "${TARGET_USER}:${TARGET_USER}" "${TARGET_HOME}/.local" "${TARGET_HOME}/.local/share"
    chown -R "${TARGET_USER}:${TARGET_USER}" "${TARGET_HOME}/.local/share/Steam"
fi

ok "Module 50 (gaming) complete."
