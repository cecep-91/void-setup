# Void Noir Glass — Minimal GNOME Wayland Edition

Production-ready, modular Void Linux (`glibc x86_64`) installer combining **minimal GNOME 48 Wayland (`gnome-core` + `gdm`)**, **0 W hybrid NVIDIA `D3cold` sleep**, **low-latency Wi-Fi**, **full-performance PipeWire audio**, **universal thermal & battery management**, and **Steam/Heroic/UE5 gaming optimizations** — with zero desktop bloat.

## Screenshots

| Clean Desktop & Floating Pill Panel | Blurred Overview & Pinned Dock |
| :---: | :---: |
| ![Desktop](assets/desktop.png) | ![Overview](assets/desktop-overview.png) |

![Terminal, Fastfetch & noir-doctor Health Check](assets/apps-workspace.png)

---

## Quick Start

```sh
# 1. Full fresh install (bare-metal or QEMU/KVM VM — works from TTY or live session)
sudo ./install.sh --all

# 2. Intel/AMD-only machine (skip NVIDIA module)
sudo ./install.sh --skip nvidia

# 3. Clean migration from an older XFCE void-noir-glass install -> GNOME Wayland
#    (purges all XFCE/LightDM/X11 rice packages, orphan deps, configs, scripts & logs first)
sudo ./install.sh --migrate-from-xfce --only base,desktop,rice

# 4. Preview every command safely without modifying the system
./install.sh --all --dry-run
```

### CLI Options

| Flag | Description |
| :--- | :--- |
| `--all` | Run all 6 modules in order (`repos`, `base`, `desktop`, `nvidia`, `rice`, `gaming`). |
| `--only <list>` | Comma-separated modules to run (e.g. `--only desktop,rice`). |
| `--skip <list>` | Comma-separated modules to skip (e.g. `--skip nvidia`). |
| `--migrate-from-xfce` | Runs `scripts/purge-xfce.sh` before selected modules to strip all XFCE/LightDM/X11 rice packages, orphans, configs, scripts, and logs. |
| `--user <name>` | Target non-root user (default: `$SUDO_USER` or first `UID >= 1000` user). |
| `--mirror <url>` | Void mirror base URL (default: `https://repo-fastly.voidlinux.org`). |
| `--nvidia-pkg <pkg>` | NVIDIA driver branch (default: `nvidia`, latest R620+; pass `nvidia580` for Pascal/Maxwell). |
| `--no-discord` | Skip Discord inside `gaming`. |
| `--no-ssh-hardening` | Skip key-only SSH drop-in inside `base`. |
| `--dry-run` | Print every action without modifying the system. |

---

## Repository Structure

```text
void-noir-glass/
├── install.sh                               # Main orchestrator CLI (--all, --only, --skip, --migrate-from-xfce, --dry-run)
├── lib/common.sh                            # Logging, xbps/runit/GRUB wrappers, live-or-headless D-Bus gsettings (run_user_dbus)
├── modules/
│   ├── 00-repos.sh                          # Nonfree/multilib repos + Fastly CDN mirrors
│   ├── 10-base.sh                           # Core services, PipeWire, low-latency Wi-Fi, TLP, zram 100%, earlyoom, irqbalance, UFW
│   ├── 20-desktop.sh                        # Minimal GNOME 48 Wayland (gnome-core, GDM, GNOME Terminal, Nautilus, Firefox, mpv, exFAT, idle daemon trim)
│   ├── 30-nvidia-hybrid.sh                  # Hybrid NVIDIA (latest nvidia R620+), RTD3 0W D3cold, iGPU desktop pin, prime-run, dracut/GRUB
│   ├── 40-rice.sh                           # Orchis-Purple-Dark floating panel, 6 golden GNOME extensions + settings, fonts, Fish/Starship, wallpaper
│   └── 50-gaming.sh                         # Steam, Heroic, latest Proton-CachyOS & GE-Proton, 32-bit drivers, gamescope, GameMode, MangoHud, Discord, sysctl
├── configs/
│   ├── dracut/nvidia.conf                   # Omit nouveau & early NVIDIA modules from initramfs
│   ├── elogind/20-thermal-profile.sh        # Re-apply saved CPU/GPU thermal limits after resume
│   ├── gamemode/gamemode.ini                # GameMode renice (+10), I/O priority 0, governor hints
│   ├── gnome/extensions.dconf               # Portable golden dconf settings (Blur my Shell, Caffeine, Clipboard, User Themes)
│   ├── limits/99-gaming.conf                # PAM ulimits: nofile=524288, memlock=2GiB, nice -10 (@gamemode/@wheel)
│   ├── mangohud/MangoHud.conf               # Monochrome MangoHud overlay (Right Shift + F12)
│   ├── modprobe/
│   │   ├── bbr-modules-load.conf            # Load tcp_bbr and sch_fq_codel at boot
│   │   ├── iwlwifi-perf.conf                # Intel Wi-Fi: power_save=0, uapsd_disable=1, iwlmvm power_scheme=1
│   │   ├── no-beep.conf                     # Blacklist pcspkr & snd_pcsp hardware beeps
│   │   └── nvidia-hybrid.conf               # Nouveau blacklist + DynamicPowerManagement=0x02 (0 W D3cold) + nvidia_drm.modeset=1
│   ├── mpv/mpv.conf                         # VA-API hardware decode on iGPU (keeps dGPU asleep)
│   ├── networkmanager/
│   │   ├── dns.conf                         # Native resolv.conf handling (dns=default)
│   │   └── 20-wifi-perf.conf                # Disable Wi-Fi powersave & MAC scan thrashing
│   ├── pipewire/51-disable-suspension.conf  # Zero idle suspend delay on alsa_input.* (mic) and alsa_output.* (DAC)
│   ├── ssh/99-hardening.conf                # Guarded key-only SSH auth (only if authorized_keys exists)
│   ├── sudoers/
│   │   ├── battery-limit                    # Passwordless wheel allowlist for 80%/100% battery ceiling
│   │   └── thermal-profile                  # Passwordless wheel allowlist for thermal-profile subcommands
│   ├── sysctl/
│   │   ├── 90-desktop.conf                  # zram-tuned swappiness=100, vfs_cache_pressure=50, 256/64M dirty writeback, fq_codel+BBR
│   │   └── 99-gaming.conf                   # vm.max_map_count (CS2/Proton) & kernel watchdogs off
│   ├── tlp/
│   │   ├── 01-wifi.conf                     # Disable Wi-Fi powersave & NIC PCIe runtime PM
│   │   ├── 02-bluetooth.conf                # Keep Bluetooth radio off at boot (toggle on in GNOME Quick Settings)
│   │   ├── 03-nvidia-rtd3.conf              # RUNTIME_PM_ON_AC/BAT=auto for 0W D3cold NVIDIA sleep
│   │   └── 04-audio-perf.conf               # USB audio exclusion + HDA runtime PM paired with 82-audio-perf.rules
│   └── udev/
│       ├── 60-schedulers.rules              # Low-latency I/O schedulers: kyber (NVMe/SSD), bfq (HDD/SD)
│       ├── 80-nvidia-pm.rules               # Dynamic PCI runtime PM for NVIDIA VGA/3D/HDMI audio
│       ├── 81-net-pm.rules                  # Pin PCIe Wi-Fi & Ethernet controllers to power/control=on
│       └── 82-audio-perf.rules              # Pin non-NVIDIA HDA controllers & codecs to power/control=on (never blocks dGPU D3cold)
└── scripts/
    ├── battery-limit                        # Universal 80% desk / 100% travel battery charge-threshold CLI
    ├── noir-doctor                          # One-shot OS health audit (services, /boot, PipeWire, Wi-Fi, NVIDIA D3cold, GNOME)
    ├── noir-update                          # Safe Void updater + automatic vkpurge /boot kernel pruning + cache cleanup
    ├── prime-run                            # NVIDIA PRIME offload + 12 GiB persistent shader cache + NVAPI
    ├── purge-xfce.sh                        # Clean XFCE/LightDM/X11-rice package, orphan, config, script & log remover
    └── thermal-profile                      # CPU RAPL/TCC/EPP + ACPI platform + NVIDIA clock limiter (CLI + Zenity GUI)
```

---

## Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| `Super` | GNOME Overview (apps, open windows, search, workspaces) |
| `Super + Enter` or `Ctrl + Alt + T` | Open `GNOME Terminal` (`z <dir>` jumps via `zoxide`, `ll` via `eza`) |
| `Super + E` | Open `Nautilus` Files (`Space` triggers `sushi` QuickLook preview) |
| `Super + T` | Open Thermal Profile picker (`balanced` / `cool-game` / `quiet` / `stock`) |
| `Super + L` | Lock screen immediately |
| `Alt + F4` | Close active window |
| `Super + Q` / `Print` | Native GNOME interactive screenshot & screen recorder |
| `Super + D` | Show / hide desktop |
| `Super + Left / Right / Up` | Snap left / snap right / maximize |
| `Super + 1..4` / `Super + Shift + 1..4` | Switch workspace 1–4 / Move active window to workspace 1–4 |
| `Right Shift + F12` | Toggle MangoHud overlay inside games |

---

## Operational Commands

```sh
sudo noir-update       # Upgrade Void packages + prune old /boot kernels (keeps 1 fallback) + clean cache
noir-doctor            # Audit services, /boot, PipeWire, Wi-Fi latency, NVIDIA D3cold & GNOME stack
thermal-profile status # Inspect live temps, RAPL limits & D3cold GPU state (never wakes sleeping GPU)
battery-limit 80       # Cap battery charge at 80% for plugged-in desk use (100 to restore)
```

### Gaming Launch Options
- **NVIDIA PRIME + 12 GiB persistent shader cache:** `prime-run %command%`
- **4:3 stretched on Wayland (CS2):** `gamescope -w 1440 -h 1080 -W 1920 -H 1080 -r 144 -f -S stretch -- prime-run %command%`
- **UE5 / Non-Steam games (Heroic):** use `Proton-CachyOS` with `__GL_SHADER_DISK_CACHE_SKIP_CLEANUP=1`, `__GL_SHADER_DISK_CACHE_SIZE=12884901888`, `PROTON_ENABLE_NVAPI=1`, `PROTON_HIDE_NVIDIA_GPU=0`.

---

## Credits & Upstream Projects

This installer integrates and configures several upstream open-source themes, icons, cursors, fonts, and GNOME Shell extensions (installed directly from their upstream releases/repositories, not re-hosted):

- **GTK / libadwaita / GNOME Shell Theme:** [Orchis-theme](https://github.com/vinceliuice/Orchis-theme) (`Orchis-Purple-Dark`) by vinceliuice (GPL-3.0)
- **Icons:** [Papirus Icon Theme](https://github.com/PapirusDevelopmentTeam/papirus-icon-theme) & [papirus-folders](https://github.com/PapirusDevelopmentTeam/papirus-folders) by Papirus Development Team (GPL-3.0)
- **Cursor:** [Bibata Cursor](https://github.com/ful1e5/Bibata_Cursor) (`Bibata-Modern-Classic`) by Abdulkaiz Khatri (GPL-3.0)
- **GNOME Shell Extensions:**
  - [Alphabetical App Grid](https://github.com/stuarthayhurst/alphabetical-grid-extension) by Stuart Hayhurst
  - [AppIndicator and KStatusNotifierItem Support](https://github.com/ubuntu/gnome-shell-extension-appindicator) by Ubuntu / Jonas Kuemmerlin
  - [Blur my Shell](https://github.com/aunetx/blur-my-shell) by Aurélien Hamy (aunetx)
  - [Caffeine](https://github.com/eonpatapon/gnome-shell-extension-caffeine) by Jean-Philippe Braun (eonpatapon)
  - [Clipboard Indicator](https://github.com/Tudmotu/gnome-shell-extension-clipboard-indicator) by Tudmotu
  - [User Themes](https://gitlab.gnome.org/GNOME/gnome-shell-extensions) by the GNOME Project
- **Fonts & Shell:** [Inter](https://github.com/rsms/inter), [Fira Code](https://github.com/tonsky/FiraCode), [Nerd Fonts](https://github.com/ryanoasis/nerd-fonts), and [Starship](https://github.com/starship/starship)
- **Base OS & Gaming Tools:** [Void Linux](https://voidlinux.org/), [TLP](https://linrunner.de/tlp/), [PipeWire](https://pipewire.org/), [Heroic Games Launcher](https://github.com/Heroic-Games-Launcher/HeroicGamesLauncher), [Proton-CachyOS](https://github.com/CachyOS/proton-cachyos), [GE-Proton](https://github.com/GloriousEggroll/proton-ge-custom), [MangoHud](https://github.com/flightlessmango/MangoHud), [GameMode](https://github.com/FeralInteractive/gamemode), and [gamescope](https://github.com/ValveSoftware/gamescope)
