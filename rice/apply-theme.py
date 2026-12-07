#!/usr/bin/env python3
"""Single-source-of-truth theme generator for Noir Glass OS (Stealth Monochrome)."""
import argparse
import glob
import json
import os
import re
import subprocess
from pathlib import Path


def write(path: Path, content: str, mode: int | None = None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if mode is not None:
        os.chmod(path, mode)


def detect_net_iface() -> str:
    """Auto-detect primary wireless or wired interface for Conky telemetry."""
    net = Path("/sys/class/net")
    if net.is_dir():
        ifaces = sorted(p.name for p in net.iterdir() if p.name != "lo")
        for prefix in ("wl", "en", "eth"):
            for name in ifaces:
                if name.startswith(prefix):
                    return name
        if ifaces:
            return ifaces[0]
    return "wlp0s20f3"


def generate_xfwm4(theme_dir: Path, t: dict):
    c = t["colors"]
    d = theme_dir / "xfwm4"
    d.mkdir(parents=True, exist_ok=True)
    write(
        d / "themerc",
        f"""active_text_color={c['text_primary']}
inactive_text_color={c['text_muted']}
active_text_shadow_color=#000000
inactive_text_shadow_color=#000000
button_offset=8
button_spacing=6
full_width_title=true
maximized_offset=0
shadow_delta_height=0
shadow_delta_width=0
shadow_delta_x=0
shadow_delta_y=0
shadow_opacity=0
show_app_icon=false
title_horizontal_offset=10
title_shadow_active=false
title_shadow_inactive=false
title_vertical_offset_active=0
title_vertical_offset_inactive=0
""",
    )

    def solid_xpm(name, w, h, bg, bd=None, side=None):
        lines = [f"/* XPM */\nstatic char * {name}_xpm[] = {{"]
        if bd:
            lines += [f'"{w} {h} 2 1",', f'"a c {bg}",', f'"b c {bd}",']
        else:
            lines += [f'"{w} {h} 1 1",', f'"a c {bg}",']
        for y in range(h):
            row = []
            for x in range(w):
                is_b = bool(bd) and (
                    (side == "top" and y == 0)
                    or (side == "bottom" and y == h - 1)
                    or (side == "left" and x == 0)
                    or (side == "right" and x == w - 1)
                    or (side == "tl" and (y == 0 or x == 0))
                    or (side == "tr" and (y == 0 or x == w - 1))
                    or (side == "bl" and (y == h - 1 or x == 0))
                    or (side == "br" and (y == h - 1 or x == w - 1))
                )
                row.append("b" if is_b else "a")
            lines.append(f'"{"".join(row)}"{"," if y < h - 1 else ""}')
        lines.append("};")
        write(d / f"{name}.xpm", "\n".join(lines) + "\n")

    def button_xpm(name, bg, dot, bd_top):
        w, h = 22, 28
        lines = [
            f"/* XPM */\nstatic char * {name}_xpm[] = {{",
            f'"{w} {h} 3 1",',
            f'"a c {bg}",',
            f'"b c {bd_top}",',
            f'"c c {dot}",',
        ]
        cx, cy, r2 = 10.5, 14.0, 22.0
        for y in range(h):
            row = "".join(
                "b" if y == 0 else ("c" if (x - cx) ** 2 + (y - cy) ** 2 <= r2 else "a")
                for x in range(w)
            )
            lines.append(f'"{row}"{"," if y < h - 1 else ""}')
        lines.append("};")
        write(d / f"{name}.xpm", "\n".join(lines) + "\n")

    act_bg, ina_bg = "#121215", "#17171B"
    act_bd, ina_bd = "#26262C", "#1F1F25"
    for st, bg, bd in [("active", act_bg, act_bd), ("inactive", ina_bg, ina_bd)]:
        for i in range(1, 6):
            solid_xpm(f"title-{i}-{st}", 4, 28, bg, bd, "top")
        solid_xpm(f"top-left-{st}", 6, 28, bg, bd, "tl")
        solid_xpm(f"top-right-{st}", 6, 28, bg, bd, "tr")
        solid_xpm(f"left-{st}", 1, 16, bg, bd, "left")
        solid_xpm(f"right-{st}", 1, 16, bg, bd, "right")
        solid_xpm(f"bottom-{st}", 16, 1, bg, bd, "bottom")
        solid_xpm(f"bottom-left-{st}", 3, 3, bg, bd, "bl")
        solid_xpm(f"bottom-right-{st}", 3, 3, bg, bd, "br")

    button_xpm("close-active", act_bg, "#7E7E8A", act_bd)
    button_xpm("close-prelight", act_bg, c["status_danger"], act_bd)
    button_xpm("close-pressed", act_bg, "#D65A5A", act_bd)
    button_xpm("close-inactive", ina_bg, "#3A3A44", ina_bd)

    for btn in [
        "maximize",
        "maximize-toggled",
        "hide",
        "shade",
        "shade-toggled",
        "stick",
        "stick-toggled",
    ]:
        button_xpm(f"{btn}-active", act_bg, "#646470", act_bd)
        button_xpm(f"{btn}-prelight", act_bg, c["accent"], act_bd)
        button_xpm(f"{btn}-pressed", act_bg, "#FFFFFF", act_bd)
        button_xpm(f"{btn}-inactive", ina_bg, "#34343D", ina_bd)


def generate_gtk3_theme(theme_dir: Path, t: dict, base_gresource: str | None, base_css: Path | None = None):
    c = t["colors"]
    g = t["geometry"]
    out = theme_dir / "gtk-3.0"
    out.mkdir(parents=True, exist_ok=True)
    css = ""

    if base_css and base_css.exists():
        css = base_css.read_text(encoding="utf-8")
    elif base_gresource and Path(base_gresource).exists():
        css = subprocess.check_output(
            ["gresource", "extract", base_gresource, "/org/gnome/arc-theme/gtk-main-dark.css"],
            text=True,
        )

    if css:

        def remap_hex(m):
            h = m.group(0)
            r, gr, b = int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)
            if b > r + 40 and b > 140:
                return c["selection_bg"] if b > 200 else c["selection_bg_hover"]
            if b >= r + 4:
                if max(r, gr, b) < 135:
                    lum = max(11, min(46, int((r * 0.25 + gr * 0.30 + b * 0.20) * 0.46)))
                else:
                    lum = int((r + gr + b) / 3)
                return f"#{lum:02x}{lum:02x}{min(255, lum + 2):02x}"
            return h

        def remap_rgba(m):
            r, gr, b, a = int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)
            if b > r + 40 and b > 140:
                return f"rgba(74, 78, 94, {a})"
            if b >= r + 4:
                if max(r, gr, b) < 135:
                    lum = max(11, min(46, int((r * 0.25 + gr * 0.30 + b * 0.20) * 0.46)))
                else:
                    lum = int((r + gr + b) / 3)
                return f"rgba({lum}, {lum}, {min(255, lum + 2)}, {a})"
            return m.group(0)

        css = re.sub(r"#[0-9a-fA-F]{6}\b", remap_hex, css)
        css = re.sub(
            r"rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([0-9.]+)\s*\)",
            remap_rgba,
            css,
        )
        css = re.sub(r"-gtk-icon-source:\s*-gtk-scaled\([^;]*\);", "-gtk-icon-source: none;", css)
        css = re.sub(r"background-image:\s*-gtk-scaled\([^;]*\);", "background-image: none;", css)

    # Append crisp token-driven overrides (vector controls, accessible focus rings, monochrome palette)
    css += f"""
/* =========================================================
   NOIR GLASS — STEALTH MONOCHROME TOKENS
   ========================================================= */
@define-color theme_bg_color {c['bg_surface']};
@define-color theme_fg_color {c['text_primary']};
@define-color theme_base_color {c['bg_canvas']};
@define-color theme_text_color {c['text_primary']};
@define-color theme_selected_bg_color {c['selection_bg']};
@define-color theme_selected_fg_color {c['selection_fg']};
@define-color selected_bg_color {c['selection_bg']};
@define-color selected_fg_color {c['selection_fg']};
@define-color link_color {c['link']};
@define-color borders #26262C;

*:focus {{
    outline-color: {c['accent_border']};
    outline-style: solid;
    outline-width: 1px;
    outline-offset: -1px;
}}

*:link,
button:link,
button:link > label,
button:visited,
button:visited > label {{
    color: {c['link']};
}}
*:link:hover,
button:link:hover > label {{
    color: #FFFFFF;
}}

button, entry, combobox button {{
    border-radius: {g['radius_control']}px;
}}

button:active,
button:checked,
button.suggested-action,
row:selected,
treeview:selected,
treeview.view:selected,
treeview.view:selected:focus,
iconview:selected,
.view:selected,
.view text:selected,
textview text:selected,
textview text selection,
entry selection,
entry selection:focus,
.thunar toolbar entry selection,
.thunar toolbar entry selection:focus,
.thunar .inline-toolbar entry selection,
.thunar .inline-toolbar entry selection:focus,
.primary-toolbar entry selection,
.primary-toolbar entry selection:focus,
headerbar entry selection,
headerbar entry selection:focus,
.osd entry selection,
.osd entry selection:focus,
entry.warning selection,
entry.warning selection:focus,
entry.error selection,
entry.error selection:focus,
entry.search-missing selection,
entry.search-missing selection:focus,
infobar.info selection,
infobar.question selection,
infobar.warning selection,
infobar.error selection,
label selection,
label:selected,
calendar:selected,
*:selected,
selection {{
    background-color: {c['selection_bg']};
    color: {c['selection_fg']};
}}
button.suggested-action:hover,
button:checked:hover {{
    background-color: {c['selection_bg_hover']};
    border-color: {c['selection_bg_hover']};
    color: {c['selection_fg']};
}}
button.suggested-action:active,
button:checked:active {{
    background-color: {c['selection_bg_active']};
    border-color: {c['selection_bg_active']};
    color: {c['selection_fg']};
}}
button:active label,
button:checked label,
button.suggested-action label,
button.suggested-action:hover label,
row:selected label,
.view:selected label {{
    background-color: transparent;
    color: {c['selection_fg']};
}}

menu menuitem:hover,
menu menuitem:selected,
.menu menuitem:hover,
.menu menuitem:selected,
.context-menu menuitem:hover,
.context-menu menuitem:selected,
popover menuitem:hover,
popover menuitem:selected,
menuitem:hover,
menuitem:selected,
menuitem.button.flat:hover,
modelbutton.flat:hover {{
    background-color: {c['accent_soft']};
    color: #FFFFFF;
    border-radius: 8px;
}}
menu menuitem:hover label,
menu menuitem:selected label,
menu menuitem:hover arrow,
.menu menuitem:hover label,
.menu menuitem:selected label,
.context-menu menuitem:hover label,
.context-menu menuitem:selected label,
popover menuitem:hover label,
popover menuitem:selected label,
menuitem:hover label,
menuitem:selected label,
menuitem.button.flat:hover label,
menuitem.button.flat:hover arrow,
modelbutton.flat:hover label,
modelbutton.flat:hover arrow {{
    background-color: transparent;
    color: #FFFFFF;
}}

.thunar toolbar entry,
.thunar .inline-toolbar entry,
.primary-toolbar entry,
headerbar entry {{
    background-color: rgba(28, 28, 34, 0.85);
    border: 1px solid rgba(255, 255, 255, 0.10);
    color: {c['text_primary']};
    border-radius: {g['radius_control']}px;
}}
.thunar toolbar entry:focus,
.thunar .inline-toolbar entry:focus,
.primary-toolbar entry:focus,
headerbar entry:focus {{
    background-color: rgba(34, 34, 42, 0.94);
    border: 1px solid {c['accent']};
    color: {c['text_primary']};
    box-shadow: none;
}}

checkbutton check, treeview.check {{
    -gtk-icon-source: none;
    background-image: none;
    background-color: {c['bg_elevated']};
    border: 1px solid #45454F;
    border-radius: 5px;
    min-width: 15px;
    min-height: 15px;
    color: {c['on_accent']};
}}
checkbutton check:checked, treeview.check:checked {{
    -gtk-icon-source: -gtk-icontheme("object-select-symbolic");
    background-color: {c['accent']};
    border-color: {c['accent']};
    color: {c['on_accent']};
}}
radiobutton radio, treeview.radio {{
    -gtk-icon-source: none;
    background-image: none;
    background-color: {c['bg_elevated']};
    border: 1px solid #45454F;
    border-radius: 999px;
    min-width: 15px;
    min-height: 15px;
}}
radiobutton radio:checked, treeview.radio:checked {{
    background-color: {c['accent']};
    border: 4px solid {c['accent']};
    box-shadow: inset 0 0 0 3px {c['on_accent']};
}}
switch {{
    background-image: none;
    background-color: #24262E;
    border: 1px solid #3A3D4A;
    border-radius: 999px;
    min-width: 34px;
    min-height: 18px;
    padding: 2px;
    color: transparent;
    font-size: 0;
}}
switch:checked {{
    background-color: {c['selection_bg']};
    border-color: {c['selection_bg_hover']};
}}
switch slider {{
    background-image: none;
    background-color: #C8CAD4;
    border: none;
    border-radius: 999px;
    min-width: 14px;
    min-height: 14px;
}}
switch:checked slider {{
    background-color: #FFFFFF;
}}
scale trough {{
    background-color: #2A2A32;
    border-radius: 999px;
    min-height: 5px;
    border: none;
}}
scale highlight {{
    background-color: {c['accent']};
    border-radius: 999px;
    border: none;
}}
scale slider {{
    background-image: none;
    background-color: {c['text_primary']};
    border: 2px solid {c['bg_canvas']};
    border-radius: 999px;
    min-width: 14px;
    min-height: 14px;
}}
scrollbar slider {{
    background-color: #383842;
    border-radius: 999px;
}}
scrollbar slider:hover {{
    background-color: {c['accent']};
}}
"""
    write(out / "gtk.css", css)
    write(out / "gtk-dark.css", css)


def generate_user_configs(home: Path, t: dict, system_root: Path):
    c = t["colors"]
    g = t["geometry"]
    ty = t["typography"]
    a = t["assets"]
    cfg = home / ".config"

    # 1. GTK3 user overrides (Top bar capsules, Calendar popup, Thunar frosted glass, Alt-Tab)
    write(
        cfg / "gtk-3.0" / "settings.ini",
        f"""[Settings]
gtk-theme-name={t['name']}
gtk-icon-theme-name={a['icon_theme']}
gtk-cursor-theme-name={a['cursor_theme']}
gtk-cursor-theme-size={a['cursor_size']}
gtk-font-name={ty['sans']} {ty['ui_size']}
gtk-application-prefer-dark-theme=1
gtk-xft-antialias=1
gtk-xft-hinting=1
gtk-xft-hintstyle=hintslight
gtk-xft-rgba=rgb
""",
    )

    write(
        cfg / "gtk-3.0" / "gtk.css",
        f"""/* =========================================================
   NOIR GLASS — SHELL, TOP BAR, THUNAR, CALENDAR & OVERLAYS
   ========================================================= */
.xfce4-panel,
.xfce4-panel.background {{
    background-color: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    color: {c['text_primary']};
}}

/* Floating dark glass capsules (32px pill inside 42px panel -> exact 5px top == 5px bottom margin) */
#launcher-1 button,
#docklike-plugin,
#clock-button {{
    background-color: {c['bg_glass']};
    border: 1px solid {c['border_glass']};
    border-radius: {g['radius_pill']}px;
    margin-top: 5px;
    margin-bottom: 5px;
    box-shadow: none;
}}

#launcher-1 button {{
    margin-left: 16px;
    margin-right: 6px;
    padding: 0 10px;
}}
#launcher-1 button:hover {{
    background-color: rgba(34, 34, 42, 0.86);
    border-color: {c['accent_border']};
}}

#docklike-plugin {{
    padding: 0 8px;
    margin-right: 6px;
}}
#docklike-plugin button {{
    background-color: transparent;
    border: none;
    box-shadow: none;
    border-radius: {g['radius_pill']}px;
    padding: 2px 6px;
    margin: 2px 2px;
    transition: background-color 150ms ease;
}}
#docklike-plugin button:hover {{
    background-color: {c['accent_soft']};
}}

/* Monochrome Workspace Capsule (1 2 3 4) */
#pager-4 button {{
    background-color: {c['bg_glass']};
    border-top: 1px solid {c['border_glass']};
    border-bottom: 1px solid {c['border_glass']};
    border-left: none;
    border-right: none;
    border-radius: 0;
    box-shadow: none;
    min-width: 28px;
    min-height: 0;
    padding: 0 8px;
    margin: 5px 0;
    color: {c['text_secondary']};
    font-weight: 600;
    font-size: 9pt;
    transition: background-color 150ms ease, color 150ms ease;
}}
#pager-4 button:first-child {{
    border-top-left-radius: {g['radius_pill']}px;
    border-bottom-left-radius: {g['radius_pill']}px;
    border-left: 1px solid {c['border_glass']};
    padding-left: 12px;
}}
#pager-4 button:last-child {{
    border-top-right-radius: {g['radius_pill']}px;
    border-bottom-right-radius: {g['radius_pill']}px;
    border-right: 1px solid {c['border_glass']};
    padding-right: 12px;
}}
#pager-4 button:hover {{
    background-color: rgba(42, 42, 50, 0.86);
    color: #FFFFFF;
}}
#pager-4 button:checked {{
    background-color: rgba(255, 255, 255, 0.22);
    color: #FFFFFF;
    font-weight: 700;
}}

/* Dead-Center Date & Time Pill */
#clock-button {{
    padding: 0 18px;
    font-weight: 600;
    font-feature-settings: "tnum";
}}
.xfce4-panel #clock-button:hover,
.xfce4-panel #clock-button:checked,
.xfce4-panel #clock-button:active {{
    background-color: rgba(34, 34, 42, 0.90);
    border-color: {c['accent_border']};
    color: {c['text_primary']};
}}
.xfce4-panel #clock-button:checked label,
.xfce4-panel #clock-button:active label {{
    background-color: transparent;
    color: {c['text_primary']};
}}

/* =========================================================
   RIGHT UNIFIED GLASS ISLAND
   Seamless 32px glass pill (y=5..37 inside 42px panel -> exact 5px top == 5px bottom);
   Layout: [Clipboard] [App + Blueman + NM Wi-Fi Tray...] | [DND] [Night Light] [Volume] [Battery] [Power]
   100% deterministic divider on #genmon-14 (DND), zero :first-child hacks,
   identical 26px rounded pill hover on EVERY icon, uniform 6px spacing (3px each side).
   ========================================================= */
#systray-6,
#systray-6 > frame,
#systray-6 > frame > border,
#systray-6 > box > * {{
    border: none;
    background: transparent;
    box-shadow: none;
    padding: 0;
    margin: 0;
}}

/* Systray sits at native y=0..42 (margin: 0) so ALL current & incoming
   tray icons (SNI + legacy XEmbed) auto-center at exact y=21! */
#systray-6 > box {{
    background-color: transparent;
    background-image: linear-gradient(
        to bottom,
        rgba(255, 255, 255, 0.18) 0px,
        rgba(255, 255, 255, 0.18) 1px,
        rgba(14, 16, 22, 0.78) 1px,
        rgba(14, 16, 22, 0.78) 31px,
        rgba(255, 255, 255, 0.18) 31px,
        rgba(255, 255, 255, 0.18) 32px
    );
    background-size: 100% 32px;
    background-position: 0px 5px;
    background-repeat: no-repeat;
    border: none;
    box-shadow: none;
    margin: 0;
    padding: 0;
}}

/* Universal 26x26 circular tray buttons (Steam, Discord, nm-applet, blueman, and EVERY incoming tray app) */
#systray-6 button,
#sn-button {{
    background-color: transparent;
    border: none;
    box-shadow: none;
    border-radius: {g['radius_pill']}px;
    min-height: 26px;
    min-width: 26px;
    padding: 0;
    margin: 8px 3px;
    transition: background-color 150ms ease;
}}
#systray-6 socket:hover,
#systray-6 widget:hover {{
    background-color: {c['accent_soft']};
    border-radius: {g['radius_pill']}px;
}}

/* Unbroken y=5..37 glass capsule on panel control shells */
#xfce4-clipman-plugin,
#genmon-14 .genmon_plugin,
.genmon_plugin,
#pulseaudio-button,
#xfce4-power-manager-plugin,
#launcher-10 button {{
    background-color: {c['bg_glass']};
    border-top: 1px solid {c['border_glass']};
    border-bottom: 1px solid {c['border_glass']};
    border-left: none;
    border-right: none;
    border-radius: 0;
    box-shadow: none;
    margin-top: 5px;
    margin-bottom: 5px;
    margin-left: 0;
    margin-right: 0;
    padding: 0 3px;
    min-height: 0;
    min-width: 0;
    color: {c['text_primary']};
}}

/* Smooth native rounded left cap on Clipman */
#xfce4-clipman-plugin {{
    border-top-left-radius: {g['radius_pill']}px;
    border-bottom-left-radius: {g['radius_pill']}px;
    border-left: 1px solid {c['border_glass']};
    padding-left: 5px;
    padding-right: 3px;
}}

/* Permanent crisp 1px x 14px vertical divider right before DND (#genmon-14 only) */
.genmon_plugin {{
    padding: 0;
}}
#genmon-14 .genmon_plugin {{
    background-image: linear-gradient(rgba(255, 255, 255, 0.34), rgba(255, 255, 255, 0.34));
    background-size: 1px 14px;
    background-position: 7px center;
    background-repeat: no-repeat;
    padding-left: 13px;
    padding-right: 2px;
}}
.genmon_imagebox {{
    background: transparent;
    border: none;
    padding: 0;
    margin: 0;
}}
.genmon_imagebutton {{
    background-color: transparent;
    border: none;
    box-shadow: none;
    border-radius: {g['radius_pill']}px;
    min-width: 26px;
    min-height: 26px;
    padding: 0;
    margin: 2px 2px;
    color: {c['text_primary']};
    transition: background-color 150ms ease, color 150ms ease;
}}
#genmon-14 button {{
    margin: 2px 0;
}}

/* Smooth native rounded right cap on Power launcher */
#launcher-10 button {{
    border-top-right-radius: {g['radius_pill']}px;
    border-bottom-right-radius: {g['radius_pill']}px;
    border-right: 1px solid {c['border_glass']};
    padding-left: 3px;
    padding-right: 5px;
    margin-right: 16px;
}}

/* Exact 26x26 inner circle hover targets for Clipman, Volume & Power; 26px stadium pill for Battery */
#xfce4-clipman-plugin > image,
#launcher-10 button > image {{
    border-radius: {g['radius_pill']}px;
    min-width: 26px;
    min-height: 26px;
    padding: 0;
    margin: 2px 0;
    background-color: transparent;
    transition: background-color 150ms ease, color 150ms ease;
}}
/* xfce4-pulseaudio-plugin 0.5.1 flips to a vertical [mic / speaker] stack when
   panel size > 2 * icon-size + 4. bar_icon_size (20) keeps it horizontal at 42 px,
   so the recording indicator sits beside the speaker instead of below it. */
#pulseaudio-button > box {{
    background-color: transparent;
    border-radius: {g['radius_pill']}px;
    min-width: 26px;
    min-height: 26px;
    padding: 0 3px;
    margin: 2px 0;
    transition: background-color 150ms ease, color 150ms ease;
}}
#pulseaudio-button > box > image,
#pulseaudio-button > image {{
    padding: 0;
    margin: 0;
    background-color: transparent;
}}
#pulseaudio-button image.recording-indicator {{
    color: {c['status_danger']};
}}
#xfce4-power-manager-plugin > box {{
    border-radius: {g['radius_pill']}px;
    min-height: 26px;
    padding: 0 7px;
    margin: 2px 0;
    background-color: transparent;
    transition: background-color 150ms ease, color 150ms ease;
}}

/* Keep outer glass shell UNCHANGED on hover/checked/active */
.xfce4-panel #xfce4-clipman-plugin:hover,
.xfce4-panel #xfce4-clipman-plugin:checked,
.xfce4-panel #xfce4-clipman-plugin:active,
.xfce4-panel #pulseaudio-button:hover,
.xfce4-panel #pulseaudio-button:checked,
.xfce4-panel #pulseaudio-button:active,
.xfce4-panel #xfce4-power-manager-plugin:hover,
.xfce4-panel #xfce4-power-manager-plugin:checked,
.xfce4-panel #xfce4-power-manager-plugin:active,
.xfce4-panel #launcher-10 button:hover,
.xfce4-panel #launcher-10 button:checked,
.xfce4-panel #launcher-10 button:active {{
    background-color: {c['bg_glass']};
    color: #FFFFFF;
}}

/* Identical sleek 26px rounded pill hover highlight across ALL icons on the Right Island */
.xfce4-panel #systray-6 button:hover,
.xfce4-panel #systray-6 button:active,
.xfce4-panel #systray-6 button:checked,
.xfce4-panel #sn-button:hover,
.xfce4-panel #sn-button:active,
.xfce4-panel #sn-button:checked,
.xfce4-panel #genmon-14 button:hover,
.xfce4-panel #genmon-14 button:active,
.xfce4-panel #genmon-14 button:checked,
.xfce4-panel .genmon_imagebutton:hover,
.xfce4-panel .genmon_imagebutton:active,
.xfce4-panel .genmon_imagebutton:checked,
.xfce4-panel #xfce4-clipman-plugin:hover > image,
.xfce4-panel #xfce4-clipman-plugin:checked > image,
.xfce4-panel #xfce4-clipman-plugin:active > image,
.xfce4-panel #pulseaudio-button:hover > box,
.xfce4-panel #pulseaudio-button:checked > box,
.xfce4-panel #pulseaudio-button:active > box,
.xfce4-panel #xfce4-power-manager-plugin:hover > box,
.xfce4-panel #xfce4-power-manager-plugin:checked > box,
.xfce4-panel #xfce4-power-manager-plugin:active > box,
.xfce4-panel #launcher-10 button:hover > image,
.xfce4-panel #launcher-10 button:checked > image,
.xfce4-panel #launcher-10 button:active > image {{
    background-color: {c['accent_soft']};
    color: #FFFFFF;
}}
.xfce4-panel #pulseaudio-button:checked > box > label,
.xfce4-panel #pulseaudio-button:hover > box > label,
.xfce4-panel #xfce4-power-manager-plugin:checked > box > label,
.xfce4-panel #xfce4-power-manager-plugin:hover > box > label {{
    background-color: transparent;
    color: #FFFFFF;
}}

/* Modern Frosted Calendar Popup (flush border matches undecorated GtkWindow) */
calendar {{
    background-color: {c['bg_glass_strong']};
    color: {c['text_primary']};
    border: 1px solid {c['border_glass']};
    border-radius: 0;
    padding: 4px 6px;
    font-family: "{ty['sans']}";
    font-size: 11pt;
    min-width: 316px;
    min-height: 248px;
}}
calendar.header {{
    background-color: rgba(255, 255, 255, 0.05);
    border: none;
    border-bottom: 1px solid {c['border_subtle']};
    border-radius: 0;
    color: {c['text_primary']};
    font-weight: 700;
    padding: 6px 8px;
}}
calendar.button {{
    color: {c['text_primary']};
    border-radius: 8px;
    padding: 4px 8px;
}}
calendar.button:hover {{
    background-color: {c['accent_soft']};
    color: #FFFFFF;
}}
calendar.highlight {{
    color: {c['text_secondary']};
    font-weight: 600;
}}
calendar:selected {{
    background-color: {c['accent']};
    color: {c['on_accent']};
    border-radius: 8px;
    font-weight: 700;
}}
calendar:indeterminate {{
    color: #4E4E58;
}}

/* Menus, Context Submenus & Volume Popup (transparent CSD wrapper so corners clip cleanly) */
window.csd.popup,
window.csd.popup.background,
.csd.popup {{
    background-color: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
}}
.csd.popup decoration,
window.csd.popup decoration {{
    border-radius: 12px;
    border: none;
    background-color: transparent;
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.45);
}}
menu, .menu, .context-menu {{
    margin: 0;
    padding: 5px;
    background-color: {c['bg_glass_strong']};
    border: 1px solid {c['border_glass']};
    border-radius: 0;
    color: {c['text_primary']};
}}
.csd menu, .csd .menu, .csd .context-menu,
popover, popover.background {{
    background-color: {c['bg_glass_strong']};
    border: 1px solid {c['border_glass']};
    border-radius: 12px;
    color: {c['text_primary']};
}}
popover, popover.background {{
    padding: 5px;
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.45);
}}
menu menuitem:hover,
menu menuitem:selected,
.menu menuitem:hover,
.menu menuitem:selected,
.context-menu menuitem:hover,
.context-menu menuitem:selected,
popover menuitem:hover,
popover menuitem:selected {{
    background-color: {c['accent_soft']};
    color: #FFFFFF;
    border-radius: 8px;
}}
menu menuitem:hover label,
menu menuitem:selected label,
.menu menuitem:hover label,
.menu menuitem:selected label,
.context-menu menuitem:hover label,
.context-menu menuitem:selected label,
popover menuitem:hover label,
popover menuitem:selected label {{
    background-color: transparent;
    color: #FFFFFF;
}}

/* Translucent Thunar File Manager */
window.thunar {{
    background-color: rgba(14, 14, 18, 0.92);
}}
window.thunar menubar,
window.thunar toolbar,
window.thunar .location-bar,
window.thunar statusbar {{
    background-color: rgba(16, 16, 20, 0.88);
    border-color: {c['border_subtle']};
}}
window.thunar paned,
window.thunar .standard-view,
window.thunar scrolledwindow,
window.thunar viewport,
window.thunar treeview.view,
window.thunar iconview.view {{
    background-color: transparent;
}}
window.thunar .sidebar,
window.thunar .shortcuts-pane {{
    background-color: rgba(10, 10, 13, 0.86);
    border-right: 1px solid {c['border_subtle']};
}}
window.thunar treeview.view:selected,
window.thunar iconview.view:selected {{
    background-color: {c['accent_hover']};
    border-radius: {g['radius_control']}px;
    color: #FFFFFF;
}}

/* Sleek Frosted Glass Alt-Tab Dock (macOS / Noir Glass OS style) */
XfwmTabwinWidget {{
    -XfwmTabwinWidget-icon-size: 64;
    -XfwmTabwinWidget-listview-icon-size: 32;
}}
#xfwm-tabwin {{
    background-color: rgba(14, 14, 18, 0.84);
    border: 1px solid {c['border_glass']};
    border-radius: {g['radius_window']}px;
    box-shadow: none;
    padding: 16px 20px 14px 20px;
    color: {c['text_primary']};
}}
#xfwm-tabwin button {{
    background-color: transparent;
    background-image: none;
    border: 1px solid transparent;
    border-radius: 12px;
    box-shadow: none;
    padding: 12px 14px;
    margin: 4px 6px;
    color: {c['text_secondary']};
    transition: background-color 120ms ease, border-color 120ms ease;
}}
#xfwm-tabwin button label {{
    background-color: transparent;
    color: {c['text_secondary']};
    font-size: 9pt;
    margin-top: 6px;
}}
#xfwm-tabwin button:hover {{
    background-color: rgba(228, 228, 234, 0.10);
    border-color: rgba(255, 255, 255, 0.16);
    color: #FFFFFF;
}}
#xfwm-tabwin button:selected,
#xfwm-tabwin button:checked,
#xfwm-tabwin button:focus {{
    background-color: rgba(228, 228, 234, 0.16);
    border: 1px solid {c['accent_border']};
    border-radius: 12px;
    color: #FFFFFF;
    outline: none;
}}
#xfwm-tabwin button:selected label,
#xfwm-tabwin button:checked label,
#xfwm-tabwin button:focus label,
#xfwm-tabwin button:hover label {{
    background-color: transparent;
    color: #FFFFFF;
    font-weight: 600;
}}
#xfwm-tabwin > box > label {{
    color: {c['text_primary']};
    font-weight: 600;
    font-size: 10pt;
    margin-top: 10px;
    padding: 2px 8px;
}}

/* Clean inner padding for xfce4-terminal (VTE3) */
vte-terminal {{
    padding: 12px 16px;
}}
""",
    )

    # 2. GTK4 / Libadwaita
    write(
        cfg / "gtk-4.0" / "settings.ini",
        f"""[Settings]
gtk-application-prefer-dark-theme=1
gtk-font-name={ty['sans']} {ty['ui_size']}
gtk-icon-theme-name={a['icon_theme']}
gtk-cursor-theme-name={a['cursor_theme']}
gtk-cursor-theme-size={a['cursor_size']}
""",
    )
    write(
        cfg / "gtk-4.0" / "gtk.css",
        f""":root {{
    --accent-color: {c['link']};
    --accent-bg-color: {c['selection_bg']};
    --accent-fg-color: {c['selection_fg']};
    --window-bg-color: {c['bg_surface']};
    --window-fg-color: {c['text_primary']};
    --view-bg-color: {c['bg_canvas']};
    --view-fg-color: {c['text_primary']};
    --headerbar-bg-color: {c['bg_surface']};
    --headerbar-fg-color: {c['text_primary']};
    --dialog-bg-color: #141418;
    --dialog-fg-color: {c['text_primary']};
    --card-bg-color: {c['bg_elevated']};
    --card-fg-color: {c['text_primary']};
    --popover-bg-color: #16161B;
    --popover-fg-color: {c['text_primary']};
}}

@define-color accent_color {c['link']};
@define-color accent_bg_color {c['selection_bg']};
@define-color accent_fg_color {c['selection_fg']};
@define-color window_bg_color {c['bg_surface']};
@define-color window_fg_color {c['text_primary']};
@define-color view_bg_color {c['bg_canvas']};
@define-color view_fg_color {c['text_primary']};
@define-color headerbar_bg_color {c['bg_surface']};
@define-color headerbar_fg_color {c['text_primary']};
@define-color dialog_bg_color #141418;
@define-color dialog_fg_color {c['text_primary']};
@define-color card_bg_color {c['bg_elevated']};
@define-color card_fg_color {c['text_primary']};
@define-color popover_bg_color #16161B;
@define-color popover_fg_color {c['text_primary']};

selection,
label selection,
entry selection,
textview text selection {{
    background-color: {c['selection_bg']};
    color: {c['selection_fg']};
}}

window.dialog,
window.messagedialog,
dialog,
alertdialog {{
    background-color: #141418;
    color: {c['text_primary']};
}}

/* Remove GTK4 CSD outer shadow buffer so the XFWM4 compositor renders unified shadow & 12px corners */
window.csd,
window.csd:backdrop {{
    box-shadow: none;
    margin: 0;
}}
""",
    )

    # 3. Qt5 / Qt6 Monochrome Palette (graphite selection #4A4E5E + crisp white text)
    qt_palette = f"""[ColorScheme]
active_colors=#fff3f3f5, #ff1a1a1f, #ff25252c, #ff1f1f25, #ff0b0b0d, #ff16161b, #fff3f3f5, #ffffffff, #fff3f3f5, #ff0b0b0d, #ff121215, #ff08080a, #ff4a4e5e, #ffffffff, #ffd8d8e2, #ffa6a6b0, #ff16161b, #ff000000, #ff1a1a1f, #fff3f3f5, #80f3f3f5
disabled_colors=#ff6e6e78, #ff16161b, #ff202026, #ff1a1a1f, #ff0b0b0d, #ff141418, #ff6e6e78, #ffffffff, #ff6e6e78, #ff0b0b0d, #ff121215, #ff08080a, #ff2a2a32, #ff6e6e78, #ff888892, #ff6e6e78, #ff141418, #ff000000, #ff1a1a1f, #ff6e6e78, #806e6e78
inactive_colors=#ffe0e0e6, #ff1a1a1f, #ff25252c, #ff1f1f25, #ff0b0b0d, #ff16161b, #ffe0e0e6, #ffffffff, #ffe0e0e6, #ff0b0b0d, #ff121215, #ff08080a, #ff323540, #fff3f3f5, #ffd8d8e2, #ffa6a6b0, #ff16161b, #ff000000, #ff1a1a1f, #fff3f3f5, #80f3f3f5
"""
    for qtver in ("qt5ct", "qt6ct"):
        write(cfg / qtver / "colors" / "noir-glass.conf", qt_palette)
        write(
            cfg / qtver / f"{qtver}.conf",
            f"""[Appearance]
color_scheme_path={home}/.config/{qtver}/colors/noir-glass.conf
custom_palette=true
icon_theme={a['icon_theme']}
style=Fusion

[Fonts]
fixed="{ty['mono']},{int(ty['mono_size'])},-1,5,50,0,0,0,0,0"
general="{ty['sans']},{ty['ui_size']},-1,5,50,0,0,0,0,0"
""",
        )

    # 4. Centered Dark-Glass Rofi Launcher + Power Menu (rendered natively via XFWM4 compositor)
    write(
        cfg / "rofi" / "config.rasi",
        f"""configuration {{
    modi: "drun,window";
    show-icons: true;
    icon-theme: "{a['icon_theme']}";
    font: "{ty['sans']} 10.5";
    drun-display-format: "{{name}}";
    display-drun: "Apps";
    display-window: "Windows";
    location: 0;
    disable-history: false;
    sidebar-mode: false;
    click-to-exit: true;
    hover-select: true;
    me-select-entry: "";
    me-accept-entry: "MousePrimary";
    kb-cancel: "Escape,Control+g,Control+bracketleft,Alt+F1";
}}
@theme "{home}/.config/rofi/noir-glass.rasi"
""",
    )
    write(
        cfg / "rofi" / "noir-glass.rasi",
        f"""* {{
    bg:          #0E1016D1;
    bg-alt:      #FFFFFF14;
    fg:          {c['text_primary']};
    fg-muted:    {c['text_secondary']};
    accent:      {c['selection_bg']};
    on-accent:   {c['selection_fg']};
    border-col:  #FFFFFF2E;
    border-sub:  #FFFFFF1A;
    background-color: transparent;
    text-color: @fg;
}}

window {{
    width: 640px;
    background-color: @bg;
    border: 1px;
    border-color: @border-col;
    border-radius: {g['radius_card']}px;
    padding: 18px;
}}

mainbox {{
    spacing: 14px;
    children: [ inputbar, listview ];
}}

inputbar {{
    background-color: @bg-alt;
    border: 1px;
    border-color: @border-sub;
    border-radius: 10px;
    padding: 10px 14px;
    spacing: 10px;
    children: [ prompt, entry ];
}}

prompt {{
    text-color: @fg-muted;
    font: "{ty['sans']} SemiBold 10";
}}

entry {{
    placeholder: "Search applications...";
    placeholder-color: #6E6E78;
    text-color: @fg;
}}

listview {{
    columns: 2;
    lines: 6;
    spacing: 6px;
    fixed-height: true;
    scrollbar: false;
    border: 0px;
}}

element {{
    padding: 10px 12px;
    spacing: 12px;
    border-radius: 10px;
    orientation: horizontal;
    background-color: transparent;
    text-color: @fg;
}}

element normal.normal,
element alternate.normal {{
    background-color: transparent;
    text-color: @fg;
}}

element normal.active,
element alternate.active {{
    background-color: @bg-alt;
    text-color: @fg;
}}

element selected.normal,
element selected.active {{
    background-color: @accent;
    text-color: @on-accent;
}}

element-icon {{
    size: 28px;
    vertical-align: 0.5;
    background-color: transparent;
}}

element-text {{
    vertical-align: 0.5;
    text-color: inherit;
    background-color: transparent;
}}
""",
    )
    write(
        home / ".local" / "bin" / "noir-power-menu.py",
        f"""#!/usr/bin/python3
# Native GTK3 top-right frosted Power Popover (0 ms open, toggle-on-reclick, Esc/click-outside close).
import os
import signal
import subprocess
import sys
from pathlib import Path

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk  # noqa: E402

WIDTH = 228
PIDFILE = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "noir-power-menu.pid"

if PIDFILE.exists():
    try:
        old = int(PIDFILE.read_text().strip())
        if old != os.getpid():
            os.kill(old, signal.SIGTERM)
            sys.exit(0)
    except (ValueError, ProcessLookupError, PermissionError):
        pass
PIDFILE.write_text(str(os.getpid()))

CSS = b\"\"\"
window {{
    background-color: transparent;
}}
#noir-popover {{
    background-color: rgba(14, 16, 22, 0.92);
    border: 1px solid rgba(255, 255, 255, 0.20);
    border-radius: {g['radius_card']}px;
    padding: 8px;
}}
button.power-row {{
    background: transparent;
    border: none;
    box-shadow: none;
    border-radius: 9px;
    padding: 9px 12px;
    color: {c['text_primary']};
    font-family: "{ty['sans']}";
    font-size: 10pt;
}}
button.power-row:hover,
button.power-row:focus {{
    background-color: rgba(228, 228, 234, 0.16);
    outline: none;
}}
button.power-row.danger:hover,
button.power-row.danger:focus {{
    background-color: rgba(242, 116, 116, 0.22);
    color: #FF9E9E;
}}
label.hint {{
    color: {c['text_muted']};
    font-size: 8.5pt;
}}
separator.power-sep {{
    background-color: rgba(255, 255, 255, 0.10);
    min-height: 1px;
    margin: 4px 6px;
}}
\"\"\"

ACTIONS = [
    ("Lock",      "L", "system-lock-screen-symbolic",  False, ["sh", "-c", "xflock4 || XDG_SEAT_PATH=/org/freedesktop/DisplayManager/Seat0 dm-tool lock"]),
    ("Suspend",   "S", "weather-clear-night-symbolic", False, ["sh", "-c", "(xflock4 || XDG_SEAT_PATH=/org/freedesktop/DisplayManager/Seat0 dm-tool lock) >/dev/null 2>&1; sleep 0.3; loginctl suspend"]),
    ("Log Out",   "O", "system-log-out-symbolic",      False, ["xfce4-session-logout", "--logout", "--fast"]),
    None,
    ("Reboot",    "R", "system-reboot-symbolic",       False, ["loginctl", "reboot"]),
    ("Shut Down", "U", "system-shutdown-symbolic",     True,  ["loginctl", "poweroff"]),
]


def cleanup(*_):
    PIDFILE.unlink(missing_ok=True)
    Gtk.main_quit()


def run_action(cmd):
    PIDFILE.unlink(missing_ok=True)
    subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    Gtk.main_quit()


def main():
    signal.signal(signal.SIGTERM, cleanup)
    signal.signal(signal.SIGINT, cleanup)

    prov = Gtk.CssProvider()
    prov.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    win = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
    win.set_title("Power")
    win.set_decorated(False)
    win.set_resizable(False)
    win.set_skip_taskbar_hint(True)
    win.set_skip_pager_hint(True)
    win.set_keep_above(True)
    win.set_type_hint(Gdk.WindowTypeHint.DIALOG)
    win.set_size_request(WIDTH, -1)

    scr = win.get_screen()
    vis = scr.get_rgba_visual()
    if vis:
        win.set_visual(vis)
    win.set_app_paintable(True)

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    box.set_name("noir-popover")
    win.add(box)

    keymap = {{}}
    for item in ACTIONS:
        if item is None:
            sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
            sep.get_style_context().add_class("power-sep")
            box.pack_start(sep, False, False, 0)
            continue
        title, key, icon_name, danger, cmd = item
        keymap[key.lower()] = cmd
        btn = Gtk.Button()
        btn.get_style_context().add_class("power-row")
        if danger:
            btn.get_style_context().add_class("danger")
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        row.pack_start(Gtk.Image.new_from_icon_name(icon_name, Gtk.IconSize.MENU), False, False, 0)
        lbl = Gtk.Label(label=title, xalign=0.0)
        row.pack_start(lbl, True, True, 0)
        hint = Gtk.Label(label=key)
        hint.get_style_context().add_class("hint")
        row.pack_end(hint, False, False, 0)
        btn.add(row)
        btn.connect("clicked", lambda _b, c=cmd: run_action(c))
        box.pack_start(btn, False, False, 0)

    disp = Gdk.Display.get_default()
    seat = disp.get_default_seat()
    ptr = seat.get_pointer() if seat else None
    mon = None
    if ptr:
        _, px, py = ptr.get_position()
        mon = disp.get_monitor_at_point(px, py)
    mon = mon or disp.get_primary_monitor() or disp.get_monitor(0)
    geom = mon.get_geometry()
    target_x = geom.x + geom.width - WIDTH - 16
    target_y = geom.y + 48

    armed = {{"ok": False}}
    win.connect("realize", lambda w: w.move(target_x, target_y))
    win.connect("focus-in-event", lambda *_: armed.__setitem__("ok", True) or False)
    win.connect("focus-out-event", lambda *_: cleanup() if armed["ok"] else False)
    win.connect("destroy", cleanup)

    def on_key(_w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            cleanup()
            return True
        ch = chr(Gdk.keyval_to_lower(ev.keyval)) if 32 <= ev.keyval < 127 else ""
        if ch in keymap:
            run_action(keymap[ch])
            return True
        return False

    win.connect("key-press-event", on_key)
    win.move(target_x, target_y)
    win.show_all()
    win.present()
    Gtk.main()


if __name__ == "__main__":
    main()
""",
        mode=0o755,
    )

    # 6. Dunst Frosted Monochrome Notifications + OSD
    write(
        cfg / "dunst" / "dunstrc",
        f"""[global]
    follow = mouse
    width = 340
    height = (0, 120)
    origin = top-right
    offset = (16, 54)
    notification_limit = 4
    indicate_hidden = yes
    sort = yes
    stack_duplicates = true
    hide_duplicate_count = false
    show_indicators = yes
    word_wrap = yes
    ellipsize = end
    show_age_threshold = 60
    progress_bar = true
    progress_bar_height = 6
    progress_bar_corner_radius = 4
    progress_bar_frame_width = 0
    padding = 14
    horizontal_padding = 16
    text_icon_padding = 14
    frame_width = 1
    frame_color = "#3A3A46"
    gap_size = 8
    separator_color = frame
    corner_radius = {g['radius_card']}
    font = {ty['sans']} 9.5
    line_height = 3
    format = "<b>%s</b>\\n%b"
    icon_theme = {a['icon_theme']}
    enable_recursive_icon_lookup = true
    max_icon_size = 36
    mouse_left_click = do_action, close_current
    mouse_right_click = close_current
    mouse_middle_click = close_all

[urgency_low]
    background = "#0E1016DD"
    foreground = "{c['text_secondary']}"
    highlight = "{c['accent']}"
    timeout = 4

[urgency_normal]
    background = "#0E1016E0"
    foreground = "{c['text_primary']}"
    highlight = "{c['accent']}"
    timeout = 5

[urgency_critical]
    background = "#1A1216DB"
    foreground = "{c['text_primary']}"
    frame_color = "{c['status_danger']}"
    highlight = "{c['status_danger']}"
    timeout = 0
""",
    )

    # 7. Starship Prompt + Fish Shell (Minimal Stealth Monochrome)
    write(
        cfg / "starship.toml",
        """add_newline = false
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
""",
    )
    write(
        cfg / "fish" / "config.fish",
        """set -g fish_greeting ""
set -gx BAT_THEME ansi
fish_add_path ~/.local/bin
if status is-interactive
    command -q starship; and starship init fish | source
    command -q zoxide; and zoxide init fish | source
    command -q eza; and alias ll 'eza -la --icons --group-directories-first'
end
""",
    )
    write(
        cfg / "fontconfig" / "fonts.conf",
        f"""<?xml version="1.0"?>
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
    <prefer><family>{ty['sans']}</family><family>Noto Sans</family></prefer>
  </alias>
  <alias>
    <family>monospace</family>
    <prefer><family>{ty['mono']}</family><family>Symbols Nerd Font Mono</family><family>Noto Sans Mono</family></prefer>
  </alias>
</fontconfig>
""",
    )

    # 8. Asymmetric Bento Glass HUD + Frameless Wide Audio Spectrum (Conky + Cava, 0 Picom)
    write(
        cfg / "cava" / "raw.conf",
        """[general]
framerate = 25
bars = 64
autosens = 1
sleep_timer = 3
lower_cutoff_freq = 40
higher_cutoff_freq = 14000

[input]
method = pipewire
source = auto

[output]
method = raw
raw_target = /dev/stdout
data_format = ascii
ascii_max_range = 100
bar_delimiter = 59
frame_delimiter = 10

[smoothing]
monstercat = 1
waves = 0
noise_reduction = 70
""",
    )

    net_iface = detect_net_iface()
    write(
        cfg / "conky" / "card.lua",
        f"""require "cairo"
pcall(require, "cairo_xlib")

local NET_IFACE = "{net_iface}"
local HOME = "{home}"

-- Live default-route interface (tracks Wi-Fi <-> Ethernet switches; read from /proc, no forks)
local net_cache = {{ t = 0, v = NET_IFACE }}
local function get_net_iface()
    local now = os.time()
    if now - net_cache.t < 10 then return net_cache.v end
    net_cache.t = now
    local f = io.open("/proc/net/route", "r")
    if f then
        f:read("*l")
        for line in f:lines() do
            local iface, dest = line:match("^(%S+)%s+(%S+)")
            if dest == "00000000" then net_cache.v = iface; break end
        end
        f:close()
    end
    return net_cache.v
end

local N_BARS = 64
local peaks = {{}}
local last_vals = {{}}
for i = 1, N_BARS do peaks[i] = 0; last_vals[i] = 0 end

local CPU_PTS = 32
local cpu_hist = {{}}
for i = 1, CPU_PTS do cpu_hist[i] = 0 end

-- Lightweight cached shell pollers (avoids spawning processes every frame)
local cache = {{}}
local function cached_cmd(key, ttl, cmd, fallback)
    local now = os.time()
    local c = cache[key]
    if c and (now - c.t) < ttl then return c.v end
    local f = io.popen(cmd)
    local v = fallback
    if f then
        local s = f:read("*l")
        f:close()
        if s and #s > 0 then v = s end
    end
    cache[key] = {{ t = now, v = v }}
    return v
end

local function trim(s)
    return (s or ""):gsub("^%s+", ""):gsub("%s+$", "")
end

local function rounded_rect(cr, x, y, w, h, r)
    local pi = math.pi
    r = math.min(r, w / 2, h / 2)
    cairo_new_sub_path(cr)
    cairo_arc(cr, x + w - r, y + r, r, -pi/2, 0)
    cairo_arc(cr, x + w - r, y + h - r, r, 0, pi/2)
    cairo_arc(cr, x + r, y + h - r, r, pi/2, pi)
    cairo_arc(cr, x + r, y + r, r, pi, 3*pi/2)
    cairo_close_path(cr)
end

local function draw_bento_tile(cr, x, y, w, h, r)
    -- Soft feathered ambient shadow (floating depth without Picom)
    for _, s in ipairs({{{{4.5, 0.04}}, {{2.5, 0.07}}, {{1.2, 0.11}}}}) do
        rounded_rect(cr, x - s[1] * 0.4, y + s[1] * 0.75, w + s[1] * 0.8, h + s[1] * 0.5, r + s[1] * 0.4)
        cairo_set_source_rgba(cr, 0.0, 0.0, 0.0, s[2])
        cairo_fill(cr)
    end

    -- Airy cool-obsidian translucent glass fill (unified layer 0 below 78% panels / 82% menus)
    rounded_rect(cr, x, y, w, h, r)
    local bg = cairo_pattern_create_linear(x, y, x + w * 0.25, y + h)
    cairo_pattern_add_color_stop_rgba(bg, 0.0, 0.047, 0.055, 0.078, 0.36)
    cairo_pattern_add_color_stop_rgba(bg, 1.0, 0.031, 0.039, 0.062, 0.48)
    cairo_set_source(cr, bg)
    cairo_fill_preserve(cr)
    cairo_pattern_destroy(bg)

    -- Subtle upper glass sheen
    cairo_save(cr)
    cairo_clip_preserve(cr)
    local sheen = cairo_pattern_create_linear(x, y, x, y + h * 0.45)
    cairo_pattern_add_color_stop_rgba(sheen, 0.0, 1.0, 1.0, 1.0, 0.075)
    cairo_pattern_add_color_stop_rgba(sheen, 1.0, 1.0, 1.0, 1.0, 0.0)
    cairo_set_source(cr, sheen)
    cairo_rectangle(cr, x, y, w, h * 0.45)
    cairo_fill(cr)
    cairo_pattern_destroy(sheen)
    cairo_restore(cr)

    -- Crisp directional specular rim border
    local rim = cairo_pattern_create_linear(x, y, x, y + h)
    cairo_pattern_add_color_stop_rgba(rim, 0.0, 1.0, 1.0, 1.0, 0.28)
    cairo_pattern_add_color_stop_rgba(rim, 0.45, 1.0, 1.0, 1.0, 0.12)
    cairo_pattern_add_color_stop_rgba(rim, 1.0, 1.0, 1.0, 1.0, 0.07)
    cairo_set_source(cr, rim)
    cairo_set_line_width(cr, 1.0)
    cairo_stroke(cr)
    cairo_pattern_destroy(rim)
end

local function draw_text(cr, x, y, text, size, bold, r, g, b, a, align)
    cairo_select_font_face(cr, "Inter", CAIRO_FONT_SLANT_NORMAL, bold and CAIRO_FONT_WEIGHT_BOLD or CAIRO_FONT_WEIGHT_NORMAL)
    cairo_set_font_size(cr, size)
    local ext = cairo_text_extents_t:create()
    cairo_text_extents(cr, text, ext)
    local tx = x
    if align == "right" then
        tx = x - ext.width - ext.x_bearing
    elseif align == "center" then
        tx = x - (ext.width / 2) - ext.x_bearing
    end
    -- Micro dark legibility shadow for ultra-transparent glass over bright clouds
    cairo_move_to(cr, tx, y + 1.0)
    cairo_set_source_rgba(cr, 0.0, 0.0, 0.0, math.min(0.55, a * 0.65))
    cairo_show_text(cr, text)
    cairo_move_to(cr, tx, y)
    cairo_set_source_rgba(cr, r, g, b, a)
    cairo_show_text(cr, text)
    return ext.width
end

local function draw_pill_bar(cr, x, y, w, h, pct, r1, g1, b1)
    pct = math.max(0, math.min(100, pct or 0))
    local rad = h / 2
    rounded_rect(cr, x, y, w, h, rad)
    cairo_set_source_rgba(cr, 1.0, 1.0, 1.0, 0.12)
    cairo_fill(cr)
    local fw = (pct / 100.0) * w
    if fw > 0.5 then
        rounded_rect(cr, x, y, math.max(h, fw), h, rad)
        cairo_set_source_rgba(cr, r1 or 0.94, g1 or 0.95, b1 or 0.98, 0.92)
        cairo_fill(cr)
    end
end

local function draw_arc_gauge(cr, cx, cy, rad, lw, pct, r, g, b, a)
    local a0 = math.rad(135)
    local span = math.rad(270)
    cairo_set_line_cap(cr, CAIRO_LINE_CAP_ROUND)
    cairo_set_line_width(cr, lw)
    cairo_new_path(cr)
    cairo_arc(cr, cx, cy, rad, a0, a0 + span)
    cairo_set_source_rgba(cr, 1.0, 1.0, 1.0, 0.12)
    cairo_stroke(cr)

    local p = math.max(0.02, math.min(1.0, (pct or 0) / 100.0))
    cairo_new_path(cr)
    cairo_arc(cr, cx, cy, rad, a0, a0 + span * p)
    cairo_set_source_rgba(cr, r, g, b, a)
    cairo_stroke(cr)
end

function conky_draw_bento_hud()
    if conky_window == nil then return end
    local cs = cairo_xlib_surface_create(conky_window.display, conky_window.drawable, conky_window.visual, conky_window.width, conky_window.height)
    local cr = cairo_create(cs)

    local cpu = tonumber(conky_parse("${{cpu cpu0}}")) or 0
    local mem_pct = tonumber(conky_parse("${{memperc}}")) or 0
    local dsk_pct = tonumber(conky_parse("${{fs_used_perc /}}")) or 0
    local mem_used = trim(conky_parse("${{mem}}")):gsub("iB", ""):gsub("B$", "")
    local mem_max  = trim(conky_parse("${{memmax}}")):gsub("iB", ""):gsub("B$", "")
    local dsk_used = trim(conky_parse("${{fs_used /}}")):gsub("iB", "")
    local dsk_max  = trim(conky_parse("${{fs_size /}}")):gsub("iB", "")
    local up_short = trim(conky_parse("${{uptime_short}}"))
    local net_dn   = trim(conky_parse("${{downspeed " .. get_net_iface() .. "}}")):gsub("iB", "")
    local net_up   = trim(conky_parse("${{upspeed " .. get_net_iface() .. "}}")):gsub("iB", "")

    local temp = cached_cmd("temp", 4, HOME .. "/.config/conky/cpu_temp.sh", "--")
    local gpu  = cached_cmd("gpu", 5, HOME .. "/.config/conky/gpu_status.sh", "NVIDIA D3")
    local temp_num = temp:gsub("°C", ""):gsub("[^0-9%-]", "")
    if #temp_num == 0 then temp_num = "--" end

    table.remove(cpu_hist, 1)
    cpu_hist[CPU_PTS] = math.max(0, math.min(100, cpu))

    -- =================================================================
    -- TILE 1: HERO DUAL-RING GAUGE (Top-Left of Bento, 176 x 174)
    -- =================================================================
    local t1x, t1y, t1w, t1h = 12, 12, 176, 174
    draw_bento_tile(cr, t1x, t1y, t1w, t1h, 20)
    draw_text(cr, t1x + 16, t1y + 25, "PULSE", 10.5, true, 1, 1, 1, 0.58, "left")
    draw_text(cr, t1x + t1w - 16, t1y + 25, up_short, 10.5, false, 1, 1, 1, 0.66, "right")

    local cx, cy = t1x + t1w / 2, t1y + 98
    draw_arc_gauge(cr, cx, cy, 47, 6.2, cpu, 0.96, 0.97, 1.00, 0.95)
    draw_arc_gauge(cr, cx, cy, 36, 4.6, mem_pct, 0.66, 0.72, 0.84, 0.88)

    draw_text(cr, cx, cy + 9, temp_num .. "°", 27.0, true, 1, 1, 1, 0.97, "center")
    draw_text(cr, cx, cy + 25, "TEMP", 9.0, true, 1, 1, 1, 0.50, "center")

    -- Clean bottom micro-legend (safe clearance even at 100%)
    cairo_arc(cr, t1x + 16, t1y + 156, 2.8, 0, 2 * math.pi)
    cairo_set_source_rgba(cr, 0.96, 0.97, 1.00, 0.95); cairo_fill(cr)
    draw_text(cr, t1x + 24, t1y + 160, string.format("CPU %d%%", cpu), 10.5, false, 1, 1, 1, 0.86, "left")

    cairo_arc(cr, t1x + 98, t1y + 156, 2.8, 0, 2 * math.pi)
    cairo_set_source_rgba(cr, 0.66, 0.72, 0.84, 0.90); cairo_fill(cr)
    draw_text(cr, t1x + 106, t1y + 160, string.format("MEM %d%%", mem_pct), 10.5, false, 1, 1, 1, 0.76, "left")

    -- =================================================================
    -- TILE 2: MEMORY & STORAGE (Top-Right Upper, 208 x 81)
    -- =================================================================
    local t2x, t2y, t2w, t2h = 200, 12, 208, 81
    draw_bento_tile(cr, t2x, t2y, t2w, t2h, 18)
    draw_text(cr, t2x + 16, t2y + 25, "RAM", 10.0, true, 1, 1, 1, 0.58, "left")
    draw_text(cr, t2x + t2w - 16, t2y + 25, mem_used .. " / " .. mem_max, 11.5, false, 1, 1, 1, 0.92, "right")
    draw_pill_bar(cr, t2x + 16, t2y + 33, t2w - 32, 4.6, mem_pct, 0.72, 0.78, 0.90)

    draw_text(cr, t2x + 16, t2y + 60, "DISK", 10.0, true, 1, 1, 1, 0.58, "left")
    draw_text(cr, t2x + t2w - 16, t2y + 60, dsk_used .. " / " .. dsk_max, 11.5, false, 1, 1, 1, 0.92, "right")
    draw_pill_bar(cr, t2x + 16, t2y + 68, t2w - 32, 4.6, dsk_pct, 0.94, 0.95, 0.98)

    -- =================================================================
    -- TILE 3: GPU & NETWORK (Top-Right Lower, 208 x 81)
    -- =================================================================
    local t3x, t3y, t3w, t3h = 200, 105, 208, 81
    draw_bento_tile(cr, t3x, t3y, t3w, t3h, 18)
    local is_sleep = not (gpu:find("%d+%%") or gpu:find("Active"))
    cairo_arc(cr, t3x + 20, t3y + 25, 3.6, 0, 2 * math.pi)
    if is_sleep then
        cairo_set_source_rgba(cr, 0.52, 0.84, 0.66, 0.90)
    else
        cairo_set_source_rgba(cr, 0.98, 0.80, 0.48, 0.95)
    end
    cairo_fill(cr)
    draw_text(cr, t3x + 30, t3y + 29, "GPU", 10.0, true, 1, 1, 1, 0.58, "left")
    local gpu_short = gpu:gsub("NVIDIA ", ""):gsub("Sleeping %(D3%)", "D3 SLEEP"):gsub("Idle", "IDLE")
    draw_text(cr, t3x + t3w - 16, t3y + 29, gpu_short, 11.5, true, 1, 1, 1, 0.94, "right")

    -- Subtle inner hairline
    cairo_set_source_rgba(cr, 1, 1, 1, 0.10)
    cairo_set_line_width(cr, 0.9)
    cairo_move_to(cr, t3x + 16, t3y + 43); cairo_line_to(cr, t3x + t3w - 16, t3y + 43); cairo_stroke(cr)

    -- Vector down/up arrows + speeds
    local ny = t3y + 65
    cairo_set_line_width(cr, 1.4); cairo_set_line_cap(cr, CAIRO_LINE_CAP_ROUND)
    cairo_set_source_rgba(cr, 1, 1, 1, 0.66)
    cairo_move_to(cr, t3x + 20, ny - 8); cairo_line_to(cr, t3x + 20, ny - 1.5)
    cairo_move_to(cr, t3x + 17, ny - 4.5); cairo_line_to(cr, t3x + 20, ny - 1.5); cairo_line_to(cr, t3x + 23, ny - 4.5)
    cairo_stroke(cr)
    draw_text(cr, t3x + 29, ny, net_dn, 11.5, false, 1, 1, 1, 0.90, "left")

    local ux = t3x + 116
    cairo_set_source_rgba(cr, 1, 1, 1, 0.54)
    cairo_move_to(cr, ux, ny - 1.5); cairo_line_to(cr, ux, ny - 8)
    cairo_move_to(cr, ux - 3, ny - 4.5); cairo_line_to(cr, ux, ny - 8); cairo_line_to(cr, ux + 3, ny - 4.5)
    cairo_stroke(cr)
    draw_text(cr, ux + 9, ny, net_up, 11.5, false, 1, 1, 1, 0.74, "left")

    -- =================================================================
    -- TILE 4: WIDE BOTTOM STRIP — CPU WAVEFORM + TOP PROCESSES (396 x 126)
    -- =================================================================
    local t4x, t4y, t4w, t4h = 12, 198, 396, 126
    draw_bento_tile(cr, t4x, t4y, t4w, t4h, 20)

    -- Left: smooth frameless CPU area waveform
    draw_text(cr, t4x + 18, t4y + 26, "CPU WAVE", 10.0, true, 1, 1, 1, 0.58, "left")
    draw_text(cr, t4x + 198, t4y + 26, string.format("%d%%", cpu), 12.5, true, 1, 1, 1, 0.95, "right")

    local gx, gy, gw, gh = t4x + 18, t4y + 40, 180, 68
    local step = gw / (CPU_PTS - 1)
    local base = gy + gh
    local span = gh - 6
    local vmax = 25
    for i = 1, CPU_PTS do if cpu_hist[i] > vmax then vmax = cpu_hist[i] end end

    -- Subtle baseline
    cairo_set_source_rgba(cr, 1, 1, 1, 0.10)
    cairo_set_line_width(cr, 0.8)
    cairo_move_to(cr, gx, base); cairo_line_to(cr, gx + gw, base); cairo_stroke(cr)

    -- Area gradient fill
    cairo_new_path(cr)
    cairo_move_to(cr, gx, base)
    for i = 1, CPU_PTS do
        local px = gx + (i - 1) * step
        local py = base - (cpu_hist[i] / vmax) * span
        cairo_line_to(cr, px, py)
    end
    cairo_line_to(cr, gx + gw, base)
    cairo_close_path(cr)
    local area = cairo_pattern_create_linear(gx, gy, gx, base)
    cairo_pattern_add_color_stop_rgba(area, 0.0, 0.94, 0.96, 1.0, 0.32)
    cairo_pattern_add_color_stop_rgba(area, 1.0, 0.94, 0.96, 1.0, 0.00)
    cairo_set_source(cr, area)
    cairo_fill(cr)
    cairo_pattern_destroy(area)

    -- Crisp wave stroke
    cairo_new_path(cr)
    for i = 1, CPU_PTS do
        local px = gx + (i - 1) * step
        local py = base - (cpu_hist[i] / vmax) * span
        if i == 1 then cairo_move_to(cr, px, py) else cairo_line_to(cr, px, py) end
    end
    cairo_set_source_rgba(cr, 0.96, 0.97, 1.0, 0.95)
    cairo_set_line_width(cr, 1.8)
    cairo_stroke(cr)

    -- Glowing live endpoint dot
    local lx, ly = gx + gw, base - (cpu_hist[CPU_PTS] / vmax) * span
    cairo_arc(cr, lx, ly, 5.2, 0, 2 * math.pi)
    cairo_set_source_rgba(cr, 1, 1, 1, 0.24); cairo_fill(cr)
    cairo_arc(cr, lx, ly, 2.6, 0, 2 * math.pi)
    cairo_set_source_rgba(cr, 1, 1, 1, 0.98); cairo_fill(cr)

    -- Vertical subtle divider
    cairo_set_source_rgba(cr, 1, 1, 1, 0.11)
    cairo_set_line_width(cr, 0.9)
    cairo_move_to(cr, t4x + 214, t4y + 16); cairo_line_to(cr, t4x + 214, t4y + t4h - 16); cairo_stroke(cr)

    -- Right: Top 3 compact processes
    draw_text(cr, t4x + 230, t4y + 26, "TOP", 10.0, true, 1, 1, 1, 0.58, "left")
    draw_text(cr, t4x + t4w - 18, t4y + 26, "CPU", 10.0, true, 1, 1, 1, 0.46, "right")
    for i = 1, 3 do
        local pname = trim(conky_parse("${{top name " .. i .. "}}")):sub(1, 13)
        local pcpu  = trim(conky_parse("${{top cpu " .. i .. "}}")) .. "%"
        local ry = t4y + 32 + i * 24
        draw_text(cr, t4x + 230, ry, pname, 11.5, false, 1, 1, 1, i == 1 and 0.94 or 0.76, "left")
        draw_text(cr, t4x + t4w - 18, ry, pcpu, 11.0, false, 1, 1, 1, i == 1 and 0.90 or 0.60, "right")
    end

    cairo_destroy(cr)
    cairo_surface_destroy(cs)
end

-- Exact two-tone white-monochrome official fastfetch Void Linux ASCII art
-- (c=1 soft translucent white crescents, c=2 crisp luminous white 'void' wordmark)
local VOID_ASCII = {{
    {{{{1, "                __.;=====;.__"}}}},
    {{{{1, "            _.=+==++=++=+=+===;."}}}},
    {{{{1, "             -=+++=+===+=+=+++++=_"}}}},
    {{{{1, "        .     -=:``     `--==+=++==."}}}},
    {{{{1, "       _vi,    `            --+=++++:"}}}},
    {{{{1, "      .uvnvi.       _._       -==+==+."}}}},
    {{{{1, "     .vvnvnI`    .;==|==;.     :|=||=|."}}}},
    {{{{2, "+QmQQm"}}, {{1, "pvvnv;"}}, {{2, " _yYsyQQWUUQQQm #QmQ#"}}, {{1, ":"}}, {{2, "QQQWUV$QQm."}}}},
    {{{{2, " -QQWQW"}}, {{1, "pvvo"}}, {{2, "wZ?.wQQQE"}}, {{1, "==<"}}, {{2, "QWWQ/QWQW.QQWW"}}, {{1, "(: "}}, {{2, "jQWQE"}}}},
    {{{{2, "  -$QQQQmmU'  jQQQ"}}, {{1, "@+=<"}}, {{2, "QWQQ)mQQQ.mQQQC"}}, {{1, "+;"}}, {{2, "jWQQ@'"}}}},
    {{{{2, "   -$WQ8Y"}}, {{1, "nI:"}}, {{2, "   QWQQwgQQWV"}}, {{1, "`"}}, {{2, "mWQQ.jQWQQgyyWW@!"}}}},
    {{{{1, "     -1vvnvv.     `~+++`        ++|+++"}}}},
    {{{{1, "      +vnvnnv,                 `-|==="}}}},
    {{{{1, "       +vnvnvns.           .      :=-"}}}},
    {{{{1, "        -Invnvvnsi..___..=sv=.     `"}}}},
    {{{{1, "          +Invnvnvnnnnnnnnvvnn;."}}}},
    {{{{1, "            ~|Invnvnvvnvvvnnv}}+" .. "`"}}}},
    {{{{1, "               -~|{{*l}}*|~"}}}},
}}

function conky_draw_void_identity()
    if conky_window == nil then return end
    local cs = cairo_xlib_surface_create(conky_window.display, conky_window.drawable, conky_window.visual, conky_window.width, conky_window.height)
    local cr = cairo_create(cs)

    cairo_select_font_face(cr, "Fira Code", CAIRO_FONT_SLANT_NORMAL, CAIRO_FONT_WEIGHT_BOLD)
    cairo_set_font_size(cr, 13.0)
    local ext_ch = cairo_text_extents_t:create()
    cairo_text_extents(cr, "M", ext_ch)
    local cw_mono = ext_ch.x_advance
    local ox, oy, lh = 2, 14, 14.5

    for row, segs in ipairs(VOID_ASCII) do
        local x = ox
        local y = oy + (row - 1) * lh
        for _, seg in ipairs(segs) do
            local col, txt = seg[1], seg[2]
            -- Crisp shadow keeps pure-white ASCII legible even over bright clouds
            cairo_move_to(cr, x, y + 1.5)
            cairo_set_source_rgba(cr, 0, 0, 0, 0.62)
            cairo_show_text(cr, txt)
            cairo_move_to(cr, x, y)
            if col == 1 then
                cairo_set_source_rgba(cr, 1.0, 1.0, 1.0, 0.76)
            else
                cairo_set_source_rgba(cr, 1.0, 1.0, 1.0, 0.98)
            end
            cairo_show_text(cr, txt)
            x = x + #txt * cw_mono
        end
    end

    cairo_destroy(cr)
    cairo_surface_destroy(cs)
end

function conky_draw_spectrum()
    if conky_window == nil then return end
    local cs = cairo_xlib_surface_create(conky_window.display, conky_window.drawable, conky_window.visual, conky_window.width, conky_window.height)
    local cr = cairo_create(cs)
    local cw, ch = conky_window.width, conky_window.height

    -- Read 64-band Cava frame
    local f = io.open("/dev/shm/cava_bars", "r")
    if f then
        local line = f:read("*l")
        f:close()
        if line and #line > 0 then
            local idx = 0
            for num in string.gmatch(line, "%d+") do
                idx = idx + 1
                if idx <= N_BARS then last_vals[idx] = tonumber(num) or 0 end
            end
        end
    end

    -- Floating compact glass media pill ONLY when playing/paused (zero dead box when idle!)
    local status = cached_cmd("mstat", 2, HOME .. "/.config/conky/music_info.sh status", "IDLE")
    if status == "PLAYING" or status == "PAUSED" then
        local track = cached_cmd("mtrack", 2, HOME .. "/.config/conky/music_info.sh line", "")
        if #track > 0 then
            cairo_select_font_face(cr, "Inter", CAIRO_FONT_SLANT_NORMAL, CAIRO_FONT_WEIGHT_BOLD)
            cairo_set_font_size(cr, 10.0)
            local ext = cairo_text_extents_t:create()
            cairo_text_extents(cr, track, ext)
            local pw = math.min(cw - 16, ext.width + 40)
            draw_bento_tile(cr, 6, 6, pw, 26, 13)
            -- Vector play/pause glyph
            cairo_set_source_rgba(cr, 1, 1, 1, 0.90)
            if status == "PLAYING" then
                cairo_move_to(cr, 18, 14.5); cairo_line_to(cr, 25, 19.0); cairo_line_to(cr, 18, 23.5); cairo_close_path(cr); cairo_fill(cr)
            else
                cairo_rectangle(cr, 18, 14.5, 2.2, 9); cairo_rectangle(cr, 22, 14.5, 2.2, 9); cairo_fill(cr)
            end
            draw_text(cr, 32, 22.5, track, 10.0, true, 1, 1, 1, 0.92, "left")
        end
    end

    -- Frameless 64-bar wide mirrored audio equalizer (no box!)
    local pad_x = 6
    local area_w = cw - pad_x * 2
    local gap = math.max(1.5, math.min(5.5, (area_w / N_BARS) * 0.52))
    local base_y, max_h = ch - 26, 68
    local bar_w = math.max(1.5, (area_w - gap * (N_BARS - 1)) / N_BARS)

    -- Tapered luminous horizon hairline
    local hline = cairo_pattern_create_linear(pad_x, base_y, cw - pad_x, base_y)
    cairo_pattern_add_color_stop_rgba(hline, 0.0, 1, 1, 1, 0.0)
    cairo_pattern_add_color_stop_rgba(hline, 0.08, 1, 1, 1, 0.22)
    cairo_pattern_add_color_stop_rgba(hline, 0.92, 1, 1, 1, 0.22)
    cairo_pattern_add_color_stop_rgba(hline, 1.0, 1, 1, 1, 0.0)
    cairo_set_source(cr, hline)
    cairo_set_line_width(cr, 1.0)
    cairo_move_to(cr, pad_x, base_y + 1.5); cairo_line_to(cr, cw - pad_x, base_y + 1.5); cairo_stroke(cr)
    cairo_pattern_destroy(hline)

    for i = 1, N_BARS do
        local v = math.min(100, math.max(0, last_vals[i] or 0))
        local bh = (v > 0) and math.max(3.5, (v / 100.0) * max_h) or 2.5
        if bh > peaks[i] then peaks[i] = bh else peaks[i] = math.max(2.5, peaks[i] - 1.5) end
        local bx = pad_x + (i - 1) * (bar_w + gap)
        local by = base_y - bh

        -- Primary upward bar
        local pat = cairo_pattern_create_linear(bx, base_y, bx, base_y - max_h)
        if v > 0 then
            cairo_pattern_add_color_stop_rgba(pat, 0.0, 0.72, 0.76, 0.86, 0.45)
            cairo_pattern_add_color_stop_rgba(pat, 0.5, 0.92, 0.94, 0.98, 0.82)
            cairo_pattern_add_color_stop_rgba(pat, 1.0, 1.00, 1.00, 1.00, 0.96)
        else
            cairo_pattern_add_color_stop_rgba(pat, 0.0, 1, 1, 1, 0.26)
            cairo_pattern_add_color_stop_rgba(pat, 1.0, 1, 1, 1, 0.26)
        end
        cairo_set_source(cr, pat)
        rounded_rect(cr, bx, by, bar_w, bh, math.min(bar_w / 2, bh / 2))
        cairo_fill(cr)
        cairo_pattern_destroy(pat)

        -- Subtle mirrored reflection below horizon
        if bh > 3.5 then
            local rh = math.min(18, bh * 0.28)
            local ref = cairo_pattern_create_linear(bx, base_y + 3, bx, base_y + 3 + rh)
            cairo_pattern_add_color_stop_rgba(ref, 0.0, 0.90, 0.93, 0.98, 0.22)
            cairo_pattern_add_color_stop_rgba(ref, 1.0, 0.90, 0.93, 0.98, 0.00)
            cairo_set_source(cr, ref)
            rounded_rect(cr, bx, base_y + 3, bar_w, rh, math.min(bar_w / 2, rh / 2))
            cairo_fill(cr)
            cairo_pattern_destroy(ref)
        end

        -- Floating gravity peak cap
        if peaks[i] > 5.0 then
            cairo_set_source_rgba(cr, 1, 1, 1, 0.88)
            rounded_rect(cr, bx, base_y - peaks[i] - 3.5, bar_w, 1.6, 0.8)
            cairo_fill(cr)
        end
    end

    cairo_destroy(cr)
    cairo_surface_destroy(cs)
end
""",
    )

    write(
        cfg / "conky" / "telemetry.conf",
        f"""conky.config = {{
    alignment = "bottom_right",
    background = true,
    double_buffer = true,
    update_interval = 2.0,
    use_xft = true,
    font = "{ty['sans']}:size=8",
    border_inner_margin = 0,
    border_outer_margin = 0,
    gap_x = 4,
    gap_y = 6,
    minimum_width = 420,
    maximum_width = 420,
    minimum_height = 336,
    own_window = true,
    own_window_type = "desktop",
    own_window_class = "Conky",
    own_window_transparent = true,
    own_window_argb_visual = true,
    own_window_argb_value = 0,
    own_window_hints = "undecorated,below,sticky,skip_taskbar,skip_pager",
    draw_shades = false,
    draw_outline = false,
    draw_borders = false,
    lua_load = "{home}/.config/conky/card.lua",
    lua_draw_hook_pre = "draw_bento_hud",
}};

conky.text = [[]];
""",
    )

    write(
        cfg / "conky" / "void_ascii.conf",
        f"""conky.config = {{
    alignment = "top_left",
    background = true,
    double_buffer = true,
    update_interval = 3600.0,
    use_xft = true,
    font = "{ty['mono']}:size=8",
    border_inner_margin = 0,
    border_outer_margin = 0,
    gap_x = 14,
    gap_y = 58,
    minimum_width = 390,
    maximum_width = 390,
    minimum_height = 274,
    own_window = true,
    own_window_type = "desktop",
    own_window_class = "Conky",
    own_window_transparent = true,
    own_window_argb_visual = true,
    own_window_argb_value = 0,
    own_window_hints = "undecorated,below,sticky,skip_taskbar,skip_pager",
    draw_shades = false,
    draw_outline = false,
    draw_borders = false,
    lua_load = "{home}/.config/conky/card.lua",
    lua_draw_hook_pre = "draw_void_identity",
}};

conky.text = [[]];
""",
    )

    write(
        cfg / "conky" / "spectrum.conf",
        f"""conky.config = {{
    alignment = "bottom_left",
    background = true,
    double_buffer = true,
    update_interval = 0.05,
    use_xft = true,
    font = "{ty['sans']}:size=8",
    border_inner_margin = 0,
    border_outer_margin = 0,
    gap_x = 10,
    gap_y = 18,
    minimum_width = 680,
    maximum_width = 680,
    minimum_height = 128,
    own_window = true,
    own_window_type = "desktop",
    own_window_class = "Conky",
    own_window_transparent = true,
    own_window_argb_visual = true,
    own_window_argb_value = 0,
    own_window_hints = "undecorated,below,sticky,skip_taskbar,skip_pager",
    draw_shades = false,
    draw_outline = false,
    draw_borders = false,
    lua_load = "{home}/.config/conky/card.lua",
    lua_draw_hook_pre = "draw_spectrum",
}};

conky.text = [[]];
""",
    )

    write(
        cfg / "conky" / "gpu_status.sh",
        """#!/bin/sh
# GPU status. A discrete NVIDIA GPU in D3cold is never woken up just to be polled.
NV_DEV=""
for d in /sys/bus/pci/devices/*; do
    [ "$(cat "$d/vendor" 2>/dev/null)" = "0x10de" ] || continue
    case "$(cat "$d/class" 2>/dev/null)" in
        0x030000|0x030200) NV_DEV="$d"; break ;;
    esac
done
if [ -z "$NV_DEV" ]; then
    for d in /sys/bus/pci/devices/*; do
        case "$(cat "$d/class" 2>/dev/null)" in 0x03*) ;; *) continue ;; esac
        case "$(cat "$d/vendor" 2>/dev/null)" in
            0x8086) echo "Intel iGPU"; exit 0 ;;
            0x1002) echo "AMD GPU"; exit 0 ;;
            0x1af4) echo "VirtIO GPU"; exit 0 ;;
            0x1b36|0x1234) echo "VM GPU"; exit 0 ;;
        esac
    done
    echo "Integrated GPU"; exit 0
fi
[ "$(cat "$NV_DEV/power/runtime_status" 2>/dev/null)" = "suspended" ] && { echo "NVIDIA Sleeping (D3)"; exit 0; }
if command -v lsof >/dev/null 2>&1; then
    busy=$(lsof -t /dev/nvidia0 /dev/dri/renderD129 2>/dev/null | xargs -r ps -o comm= -p 2>/dev/null | grep -vE '^(Xorg|nvidia-smi)$' | head -n1)
    [ -z "$busy" ] && { echo "NVIDIA Idle"; exit 0; }
fi
out=$(nvidia-smi --query-gpu=utilization.gpu,temperature.gpu,memory.used --format=csv,noheader,nounits 2>/dev/null | head -n1)
if [ -n "$out" ]; then
    u=$(echo "$out" | cut -d, -f1 | tr -d " ")
    t=$(echo "$out" | cut -d, -f2 | tr -d " ")
    m=$(echo "$out" | cut -d, -f3 | tr -d " ")
    if [ "${m:-0}" -ge 1000 ] 2>/dev/null; then
        ms=$(awk -v m="$m" 'BEGIN{printf "%.1fG", m/1024}')
    else
        ms="${m}M"
    fi
    echo "NVIDIA ${u}% · ${t}° · ${ms}"
else
    echo "NVIDIA Active"
fi
""",
        mode=0o755,
    )
    write(
        cfg / "conky" / "cpu_temp.sh",
        """#!/bin/sh
# CPU package temperature: Intel (x86_pkg_temp / coretemp), AMD (k10temp / zenpower), generic fallback
for z in /sys/class/thermal/thermal_zone*; do
    [ "$(cat "$z/type" 2>/dev/null)" = "x86_pkg_temp" ] && { awk '{printf "%.0f°C", $1/1000}' "$z/temp"; exit 0; }
done
for h in /sys/class/hwmon/hwmon*; do
    case "$(cat "$h/name" 2>/dev/null)" in
        coretemp|k10temp|zenpower) [ -f "$h/temp1_input" ] && { awk '{printf "%.0f°C", $1/1000}' "$h/temp1_input"; exit 0; } ;;
    esac
done
[ -r /sys/class/thermal/thermal_zone0/temp ] && { awk '{printf "%.0f°C", $1/1000}' /sys/class/thermal/thermal_zone0/temp; exit 0; }
echo "--°C"
""",
        mode=0o755,
    )
    write(
        cfg / "conky" / "music_info.sh",
        """#!/bin/sh
st=$(playerctl status 2>/dev/null)
if [ "$1" = "status" ]; then
    case "$st" in
        Playing) echo "PLAYING" ;;
        Paused)  echo "PAUSED" ;;
        *)       echo "IDLE" ;;
    esac
    exit 0
fi
[ -z "$st" ] && { echo "Audio Spectrum"; exit 0; }
trunc() {
    awk -v n="$2" '{ if (length($0) > n) printf "%s…", substr($0, 1, n - 1); else printf "%s", $0 }' <<EOF
$1
EOF
}
raw_title=$(playerctl metadata title 2>/dev/null)
raw_artist=$(playerctl metadata artist 2>/dev/null | sed 's/ - Topic$//')
title=$(trunc "$raw_title" 42)
artist=$(trunc "$raw_artist" 24)
if [ -n "$title" ] && [ -n "$artist" ]; then
    printf '%s  ·  %s\\n' "$title" "$artist"
elif [ -n "$title" ]; then
    printf '%s\\n' "$title"
else
    echo "Audio Spectrum"
fi
""",
        mode=0o755,
    )
    write(
        cfg / "conky" / "cava_feeder.sh",
        """#!/bin/sh
# Zero-Python, zero-fork-per-frame Cava ASCII pipe into tmpfs
RAW_CONF="$HOME/.config/cava/raw.conf"
DST="/dev/shm/cava_bars"
printf '0\\n' > "$DST"

while true; do
    cava -p "$RAW_CONF" 2>/dev/null | while IFS= read -r line; do
        [ -n "$line" ] && printf '%s\\n' "$line" > "$DST"
    done
    sleep 2
done
""",
        mode=0o755,
    )
    write(
        cfg / "conky" / "start.sh",
        f"""#!/bin/sh
export XDG_RUNTIME_DIR="${{XDG_RUNTIME_DIR:-/run/user/$(id -u)}}"
SPEC_CONF="{home}/.config/conky/spectrum.conf"
SCR_W=$(xrandr --current 2>/dev/null | sed -n 's/.*current \\([0-9]*\\) x [0-9]*.*/\\1/p' | head -n1)
if [ -n "$SCR_W" ] && [ "$SCR_W" -gt 0 ] 2>/dev/null; then
    SPEC_W=$(( SCR_W - 460 ))
    [ "$SPEC_W" -gt 680 ] && SPEC_W=680
    [ "$SPEC_W" -lt 320 ] && SPEC_W=320
    sed -i -E "s/^([[:space:]]*(minimum|maximum)_width[[:space:]]*=).*/\\1 $SPEC_W,/" "$SPEC_CONF" 2>/dev/null || true
fi
pkill -u "$(id -u)" -x conky 2>/dev/null || true
pkill -u "$(id -u)" -f '[c]ava_feeder.sh' 2>/dev/null || true
pkill -u "$(id -u)" -x cava 2>/dev/null || true
sleep 0.3
nohup {home}/.config/conky/cava_feeder.sh >/dev/null 2>&1 </dev/null &
sleep 0.2
conky -q -c {home}/.config/conky/telemetry.conf  >/dev/null 2>&1 </dev/null &
conky -q -c {home}/.config/conky/void_ascii.conf >/dev/null 2>&1 </dev/null &
conky -q -c "$SPEC_CONF" >/dev/null 2>&1 </dev/null &
""",
        mode=0o755,
    )

    # 8. Firefox: leave Firefox's own built-in theme untouched (clean up any legacy CSS overlays)
    ff_globs = (
        glob.glob(str(home / ".config" / "mozilla" / "firefox" / "*.*"))
        + glob.glob(str(home / ".mozilla" / "firefox" / "*.*"))
    )
    for prof in ff_globs:
        p = Path(prof)
        if p.is_dir():
            for rel in ("chrome/userChrome.css", "chrome/userContent.css", "user.js"):
                target = p / rel
                if target.exists():
                    target.unlink()

    # 11. XFCE Default Helpers, Docklike Pins & Session Environment
    write(
        cfg / "xfce4" / "panel" / "docklike-2.rc",
        f"""[user]
pinned=thunar;xfce4-terminal;firefox;
inactiveIndicatorStyle=1
forceIconSize=true
iconSize={g['dock_icon_size']}
""",
    )
    write(
        cfg / "xfce4" / "panel" / "launcher-10" / "power-menu.desktop",
        f"""[Desktop Entry]
Name=Power
Comment=Lock, Suspend, Log Out, Reboot, Shut Down
Exec={home}/.local/bin/noir-power-menu.py
Icon=system-shutdown-symbolic
Terminal=false
Type=Application
""",
    )
    write(
        cfg / "xfce4" / "helpers.rc",
        "TerminalEmulator=xfce4-terminal\nWebBrowser=firefox\nFileManager=thunar\n",
    )
    write(
        home / ".xprofile",
        "export QT_QPA_PLATFORMTHEME=qt5ct\nexport XCURSOR_THEME=Bibata-Modern-Classic\nexport XCURSOR_SIZE=22\nexport NO_AT_BRIDGE=1\nexport BAT_THEME=ansi\nxset -b 2>/dev/null || true\nxset r rate 230 35 2>/dev/null || true\n",
    )
    # Hide standalone clipman & unused accessibility/compositor daemons (nm-applet & blueman-applet run natively!)
    write(
        cfg / "autostart" / "xfce4-clipman-plugin-autostart.desktop",
        """[Desktop Entry]
Type=Application
Name=Clipman
Hidden=true
""",
    )
    write(
        cfg / "autostart" / "at-spi-dbus-bus.desktop",
        """[Desktop Entry]
Type=Application
Name=AT-SPI D-Bus Bus
Hidden=true
""",
    )
    write(
        cfg / "autostart" / "picom.desktop",
        """[Desktop Entry]
Type=Application
Name=Picom
Hidden=true
""",
    )
    write(
        cfg / "autostart" / "conky-widgets.desktop",
        f"""[Desktop Entry]
Type=Application
Name=Noir Glass Widgets
Exec={home}/.config/conky/start.sh
Hidden=false
X-GNOME-Autostart-enabled=true
""",
    )
    write(
        home / ".local" / "bin" / "nightlight-status.sh",
        f"""#!/bin/sh
# Zero-daemon X11 Night Light (sct 4200K) indicator for xfce4-genmon.
if [ -e "{home}/.config/noir-glass/nightlight-on" ]; then
    ICON="night-light-symbolic"
    TOOL="Night Light: ON (4200K) · click or Super+G"
else
    ICON="night-light-disabled-symbolic"
    TOOL="Night Light: OFF (6500K) · click or Super+G"
fi
printf '<icon>%s</icon>\\n<iconclick>%s/.local/bin/nightlight-toggle.sh</iconclick>\\n<tool>%s</tool>\\n' "$ICON" "{home}" "$TOOL"
""",
        mode=0o755,
    )
    write(
        home / ".local" / "bin" / "nightlight-toggle.sh",
        f"""#!/bin/sh
# Instant 1-ms Night Light toggle via sct (0 MB resident RAM).
FLAG="{home}/.config/noir-glass/nightlight-on"
mkdir -p "{home}/.config/noir-glass"
if [ -e "$FLAG" ]; then
    rm -f "$FLAG"
    sct >/dev/null 2>&1 || true
    notify-send -a "Night Light" -u low -t 1400 -h string:x-dunst-stack-tag:osd -i "night-light-disabled-symbolic" "Night Light  Off (6500K)" 2>/dev/null || true
else
    : > "$FLAG"
    sct 4200 >/dev/null 2>&1 || true
    notify-send -a "Night Light" -u low -t 1400 -h string:x-dunst-stack-tag:osd -i "night-light-symbolic" "Night Light  On (4200K)" 2>/dev/null || true
fi
xfce4-panel --plugin-event=genmon-15:refresh:bool:true 2>/dev/null || true
""",
        mode=0o755,
    )
    write(
        home / ".local" / "bin" / "dnd-status.sh",
        f"""#!/bin/sh
# Dunst Do-Not-Disturb indicator for xfce4-genmon.
if [ "$(dunstctl is-paused 2>/dev/null)" = "true" ]; then
    WAIT=$(dunstctl count waiting 2>/dev/null || echo 0)
    ICON="notifications-disabled-symbolic"
    TOOL="Do Not Disturb: ON ($WAIT waiting) · click or Super+N"
else
    ICON="notifications-symbolic"
    TOOL="Notifications: Active · click or Super+N for DND"
fi
printf '<icon>%s</icon>\\n<iconclick>%s/.local/bin/dnd-toggle.sh</iconclick>\\n<tool>%s</tool>\\n' "$ICON" "{home}" "$TOOL"
""",
        mode=0o755,
    )
    write(
        home / ".local" / "bin" / "dnd-toggle.sh",
        """#!/bin/sh
# Toggle Dunst Do-Not-Disturb and refresh panel pill immediately.
dunstctl set-paused toggle 2>/dev/null || true
xfce4-panel --plugin-event=genmon-14:refresh:bool:true 2>/dev/null || true
""",
        mode=0o755,
    )
    write(
        home / ".local" / "bin" / "noir-osd.sh",
        """#!/bin/sh
# Unified monochrome Dunst progress-bar OSD for volume (5% step, 100% cap), mic mute & brightness.
osd() {
    notify-send -a "OSD" -u low -t 1500 \
        -h string:x-dunst-stack-tag:osd -h "int:value:$1" -i "$2" "$3" 2>/dev/null || true
}

vol_show() {
    out=$(wpctl get-volume @DEFAULT_AUDIO_SINK@ 2>/dev/null) || return
    pct=$(printf '%s' "$out" | awk '{printf "%d", $2 * 100 + 0.5}')
    case "$out" in
        *MUTED*) osd 0 "audio-volume-muted-symbolic" "Volume  Muted" ;;
        *)
            if [ "$pct" -ge 66 ]; then ic="audio-volume-high-symbolic"
            elif [ "$pct" -ge 33 ]; then ic="audio-volume-medium-symbolic"
            elif [ "$pct" -gt 0 ]; then ic="audio-volume-low-symbolic"
            else ic="audio-volume-muted-symbolic"
            fi
            osd "$pct" "$ic" "Volume  ${pct}%"
            ;;
    esac
}

case "${1:-}" in
    vol-up)
        wpctl set-mute @DEFAULT_AUDIO_SINK@ 0 2>/dev/null
        wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+ 2>/dev/null
        vol_show
        ;;
    vol-down)
        wpctl set-mute @DEFAULT_AUDIO_SINK@ 0 2>/dev/null
        wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%- 2>/dev/null
        vol_show
        ;;
    vol-mute)
        wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle 2>/dev/null
        vol_show
        ;;
    mic-mute)
        wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle 2>/dev/null
        out=$(wpctl get-volume @DEFAULT_AUDIO_SOURCE@ 2>/dev/null || true)
        case "$out" in
            *MUTED*) osd 0 "microphone-sensitivity-muted-symbolic" "Microphone  Muted" ;;
            *)       osd 100 "microphone-sensitivity-high-symbolic" "Microphone  Live" ;;
        esac
        ;;
    bright-up|bright-down)
        [ "$1" = "bright-up" ] && brightnessctl -q set 5%+ 2>/dev/null || brightnessctl -q set 5%- 2>/dev/null
        pct=$(brightnessctl -m 2>/dev/null | head -n1 | cut -d, -f4 | tr -d '%')
        [ -n "$pct" ] && osd "$pct" "display-brightness-symbolic" "Brightness  ${pct}%"
        ;;
    media-play|media-next|media-prev|media-stop)
        case "$1" in
            media-play) playerctl play-pause 2>/dev/null || exit 0 ;;
            media-next) playerctl next 2>/dev/null || exit 0 ;;
            media-prev) playerctl previous 2>/dev/null || exit 0 ;;
            media-stop) playerctl stop 2>/dev/null || exit 0 ;;
        esac
        sleep 0.12
        st=$(playerctl status 2>/dev/null || echo "Stopped")
        title=$(playerctl metadata title 2>/dev/null | cut -c1-44)
        artist=$(playerctl metadata artist 2>/dev/null | sed 's/ - Topic$//' | cut -c1-28)
        ic="media-playback-start-symbolic"
        [ "$st" = "Paused" ] && ic="media-playback-pause-symbolic"
        [ "$st" = "Stopped" ] && ic="media-playback-stop-symbolic"
        notify-send -a "Media" -u low -t 1800 -h string:x-dunst-stack-tag:osd -i "$ic" \
            "Media · $st" "${title:-Playback}${artist:+ — $artist}" 2>/dev/null || true
        ;;
    *)
        printf 'usage: %s {vol-up|vol-down|vol-mute|mic-mute|bright-up|bright-down|media-play|media-next|media-prev|media-stop}\\n' "$0" >&2
        exit 2
        ;;
esac
""",
        mode=0o755,
    )
    write(
        home / ".local" / "bin" / "noir-set-wallpaper.sh",
        f"""#!/bin/sh
# Apply wallpaper across every output/workspace, save choice, and sync LightDM greeter.
[ -n "${{1:-}}" ] && [ -f "$1" ] || exit 1
IMG=$(realpath -e -- "$1" 2>/dev/null) || exit 1

mkdir -p "{home}/.config/noir-glass"
printf '%s\\n' "$IMG" > "{home}/.config/noir-glass/current-wallpaper"

MONS="monitor0"
for o in $(xrandr --query 2>/dev/null | awk '/ connected/{{print $1}}'); do MONS="$MONS monitor${{o}}"; done
for m in $MONS; do
    for w in 0 1 2 3; do
        xfconf-query -c xfce4-desktop -p "/backdrop/screen0/${{m}}/workspace${{w}}/last-image" -n -t string -s "$IMG" 2>/dev/null || true
        xfconf-query -c xfce4-desktop -p "/backdrop/screen0/${{m}}/workspace${{w}}/image-style" -n -t int -s 5 2>/dev/null || true
    done
done
xfdesktop --reload 2>/dev/null || true

# Best-effort LightDM greeter sync via validated wheel sudoers helper
sudo -n /usr/local/bin/noir-set-greeter-bg "$IMG" >/dev/null 2>&1 || true
notify-send -a "Wallpaper" -i "$IMG" "Wallpaper updated" "$(basename "$IMG")" 2>/dev/null || true
""",
        mode=0o755,
    )
    write(
        cfg / "rofi" / "wallpaper-menu.sh",
        f"""#!/bin/sh
# Visual Noir Glass Rofi wallpaper thumbnail grid (/usr/share/backgrounds + ~/Pictures/Wallpapers).
FILES=$(find /usr/share/backgrounds "{home}/Pictures/Wallpapers" -maxdepth 2 -type f \\
    ! -name '.*' \\( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.webp' \\) 2>/dev/null | sort)
if [ -z "$FILES" ]; then
    notify-send -a "Wallpaper" "No wallpapers found" "Add images to ~/Pictures/Wallpapers" 2>/dev/null || true
    exit 0
fi

IDX=$(printf '%s\\n' "$FILES" | awk -F/ '{{printf "%s\\0icon\\x1f%s\\n", $NF, $0}}' | \\
    rofi -dmenu -i -show-icons -format i -p "Wallpaper" \\
    -theme-str 'window {{ width: 780px; }} listview {{ columns: 3; lines: 2; spacing: 10px; }} element {{ orientation: vertical; padding: 10px; spacing: 8px; }} element-icon {{ size: 160px; }} element-text {{ horizontal-align: 0.5; }} entry {{ placeholder: "Search wallpapers..."; }}')
[ -n "$IDX" ] || exit 0

CHOSEN=$(printf '%s\\n' "$FILES" | sed -n "$(( IDX + 1 ))p")
[ -n "$CHOSEN" ] && exec "{home}/.local/bin/noir-set-wallpaper.sh" "$CHOSEN"
""",
        mode=0o755,
    )
    write(
        cfg / "rofi" / "screenshot-menu.sh",
        f"""#!/bin/sh
# Frosted Noir Glass 4-mode screenshot picker (Print key).
CHOSEN=$(printf 'Region\\nActive Window\\nFullscreen\\nFullscreen (3s Delay)' | \\
    rofi -dmenu -i -p "Screenshot" \\
    -theme-str 'window {{ width: 320px; }} listview {{ columns: 1; lines: 4; }} entry {{ placeholder: "Capture mode..."; }}')
[ -n "$CHOSEN" ] || exit 0
# Let Rofi unmap before capturing fullscreen/window
sleep 0.25
case "$CHOSEN" in
    "Region")                 exec "{home}/.local/bin/screenshot-region.sh" region ;;
    "Active Window")          exec "{home}/.local/bin/screenshot-region.sh" window ;;
    "Fullscreen")             exec "{home}/.local/bin/screenshot-region.sh" full ;;
    "Fullscreen (3s Delay)")  exec "{home}/.local/bin/screenshot-region.sh" delay ;;
esac
""",
        mode=0o755,
    )
    write(
        home / ".local" / "bin" / "noir-find-here.sh",
        """#!/bin/sh
# Fast interactive folder search for Thunar (fd + fzf + bat preview, Ctrl+G switches to ripgrep).
if command -v fd >/dev/null 2>&1; then
    LIST_CMD="fd --hidden --follow --exclude .git"
else
    LIST_CMD="find . -maxdepth 6 -not -path '*/.git/*'"
fi
PREV='f={}; f=${f%%:*}; if [ -d "$f" ]; then ls -la "$f" 2>/dev/null; elif command -v bat >/dev/null 2>&1; then bat --style=numbers --color=always --line-range :200 "$f" 2>/dev/null; else head -n 80 "$f" 2>/dev/null; fi'

SEL=$($LIST_CMD 2>/dev/null | fzf \
    --prompt="Find > " \
    --preview="$PREV" \
    --preview-window="right:55%:wrap" \
    --header="Enter: open  |  Ctrl+G: grep contents  |  Ctrl+F: filenames" \
    --bind "ctrl-g:change-prompt(Grep > )+reload(rg --line-number --no-heading --smart-case --color=never '' 2>/dev/null || true)" \
    --bind "ctrl-f:change-prompt(Find > )+reload($LIST_CMD 2>/dev/null)")
[ -n "$SEL" ] || exit 0

TARGET="$SEL"
[ -e "$TARGET" ] || TARGET="${SEL%%:*}"
[ -e "$TARGET" ] && nohup xdg-open "$TARGET" >/dev/null 2>&1 </dev/null &
sleep 0.2
""",
        mode=0o755,
    )
    write(
        home / ".local" / "bin" / "noir-color-pick.sh",
        """#!/bin/sh
# Live magnified X11 eyedropper -> copies #RRGGBB to clipboard + Dunst toast.
HEX=$(xcolor 2>/dev/null) || exit 0
[ -n "$HEX" ] || exit 0
printf '%s' "$HEX" | xclip -selection clipboard
notify-send -a "Color Picker" "Color copied" "$HEX" 2>/dev/null || true
""",
        mode=0o755,
    )
    write(
        home / ".local" / "bin" / "noir-window-op.sh",
        r"""#!/bin/sh
# Spatial window actions: center (76%x80% focus), smart-down (Win11 unmaximize->minimize),
# next-monitor / prev-monitor (Win+Shift+Left/Right), and toggle-desktop (3-finger swipe down).
if [ "${1:-}" = "toggle-desktop" ]; then
    if xprop -root _NET_SHOWING_DESKTOP 2>/dev/null | grep -q '= 1'; then
        wmctrl -k off
    else
        wmctrl -k on
    fi
    exit 0
fi

WID=$(xdotool getactivewindow 2>/dev/null) || exit 0
[ -n "$WID" ] || exit 0
STATE=$(xprop -id "$WID" _NET_WM_STATE 2>/dev/null || true)

case "${1:-}" in
    smart-down)
        case "$STATE" in
            *_NET_WM_STATE_MAXIMIZED*) wmctrl -ir "$WID" -b remove,maximized_vert,maximized_horz ;;
            *)                         xdotool windowminimize "$WID" ;;
        esac
        ;;
    center)
        wmctrl -ir "$WID" -b remove,maximized_vert,maximized_horz 2>/dev/null || true
        eval "$(xdotool getwindowgeometry --shell "$WID" 2>/dev/null)" || exit 0
        CX=$(( X + WIDTH / 2 )); CY=$(( Y + HEIGHT / 2 ))
        MON=$(xrandr --query 2>/dev/null | awk -v cx="$CX" -v cy="$CY" '
            / connected/ {
                for (i = 3; i <= NF; i++) if ($i ~ /^[0-9]+x[0-9]+\+[0-9]+\+[0-9]+$/) {
                    split($i, g, /[x+]/); mw=g[1]; mh=g[2]; mx=g[3]; my=g[4]
                    if (!first) { fw=mw; fh=mh; fx=mx; fy=my; first=1 }
                    if (cx >= mx && cx < mx + mw && cy >= my && cy < my + mh) { print mw, mh, mx, my; found=1; exit }
                }
            }
            END { if (!found && first) print fw, fh, fx, fy }
        ')
        [ -n "$MON" ] || MON="1920 1080 0 0"
        set -- $MON; MW=$1; MH=$2; MX=$3; MY=$4
        NW=$(( MW * 76 / 100 )); NH=$(( MH * 80 / 100 ))
        NX=$(( MX + (MW - NW) / 2 )); NY=$(( MY + (MH - NH) / 2 + 12 ))
        wmctrl -ir "$WID" -e "0,$NX,$NY,$NW,$NH"
        ;;
    next-monitor|prev-monitor)
        MONS=$(xrandr --query 2>/dev/null | awk '
            / connected/ {
                for (i = 3; i <= NF; i++) if ($i ~ /^[0-9]+x[0-9]+\+[0-9]+\+[0-9]+$/) {
                    split($i, g, /[x+]/); printf "%d %d %d %d\n", g[1], g[2], g[3], g[4]; break
                }
            }
        ')
        CNT=$(printf '%s\n' "$MONS" | sed '/^$/d' | wc -l)
        [ "$CNT" -gt 1 ] || exit 0
        eval "$(xdotool getwindowgeometry --shell "$WID" 2>/dev/null)" || exit 0
        CX=$(( X + WIDTH / 2 )); CY=$(( Y + HEIGHT / 2 ))
        CUR=$(printf '%s\n' "$MONS" | awk -v cx="$CX" -v cy="$CY" '
            NF==4 { if (cx >= $3 && cx < $3+$1 && cy >= $4 && cy < $4+$2) { print NR; exit } }
        ')
        [ -n "$CUR" ] || CUR=1
        if [ "$1" = "next-monitor" ]; then
            TGT=$(( CUR % CNT + 1 ))
        else
            TGT=$(( (CUR - 2 + CNT) % CNT + 1 ))
        fi
        set -- $(printf '%s\n' "$MONS" | sed -n "${TGT}p")
        TW=$1; TH=$2; TX=$3; TY=$4
        WAS_MAX=0
        case "$STATE" in *_NET_WM_STATE_MAXIMIZED*) WAS_MAX=1 ;; esac
        [ "$WAS_MAX" = 1 ] && wmctrl -ir "$WID" -b remove,maximized_vert,maximized_horz
        NW=$(( WIDTH > TW - 32 ? TW * 80 / 100 : WIDTH ))
        NH=$(( HEIGHT > TH - 64 ? TH * 80 / 100 : HEIGHT ))
        NX=$(( TX + (TW - NW) / 2 )); NY=$(( TY + (TH - NH) / 2 + 12 ))
        wmctrl -ir "$WID" -e "0,$NX,$NY,$NW,$NH"
        [ "$WAS_MAX" = 1 ] && wmctrl -ir "$WID" -b add,maximized_vert,maximized_horz
        ;;
    *)
        printf 'usage: %s {center|smart-down|next-monitor|prev-monitor|toggle-desktop}\n' "$0" >&2
        exit 2
        ;;
esac
""",
        mode=0o755,
    )
    write(
        cfg / "rofi" / "window-menu.sh",
        """#!/bin/sh
# Instant open-window switcher across all workspaces (Alt+Space / Super+Space).
exec rofi -show window -theme-str 'window { width: 620px; } listview { columns: 1; lines: 8; } entry { placeholder: "Switch to open window..."; }'
""",
        mode=0o755,
    )
    write(
        cfg / "rofi" / "file-search.sh",
        """#!/bin/sh
# Zero-indexer Spotlight file/folder launcher using fd (Super+F, 0 MB idle RAM).
if command -v fd >/dev/null 2>&1; then
    LIST=$(fd --hidden --follow --max-depth 6 \
        --exclude .git --exclude .cache --exclude node_modules \
        --exclude '.local/share/Steam' --exclude .mozilla --exclude .cargo \
        . "$HOME" 2>/dev/null | sed "s|^$HOME/||")
else
    LIST=$(find "$HOME" -maxdepth 5 -not -path '*/.*' 2>/dev/null | sed "s|^$HOME/||")
fi
REL=$(printf '%s\\n' "$LIST" | rofi -dmenu -i -p "Files" \
    -theme-str 'window { width: 680px; } listview { columns: 1; lines: 9; } entry { placeholder: "Jump to file or folder in ~..."; }')
[ -n "$REL" ] && [ -e "$HOME/$REL" ] && nohup xdg-open "$HOME/$REL" >/dev/null 2>&1 </dev/null &
""",
        mode=0o755,
    )
    write(
        cfg / "rofi" / "calc-menu.sh",
        """#!/bin/sh
# Inline Spotlight/KRunner math, unit & currency calculator -> Enter copies result (Super+=).
exec rofi -show calc -modi calc -no-show-match -no-sort \
    -calc-command "printf '%s' '{result}' | xclip -selection clipboard && notify-send -a Calculator 'Result copied' '{result}'" \
    -theme-str 'window { width: 520px; } listview { columns: 1; lines: 5; } entry { placeholder: "Calculate (e.g. 1450*0.85, 100 usd to idr)..."; }'
""",
        mode=0o755,
    )
    write(
        cfg / "rofi" / "emoji-menu.sh",
        """#!/bin/sh
# Universal Emoji & symbol picker -> copies to clipboard (Super+.).
exec rofi -show emoji -modi emoji \
    -theme-str 'window { width: 560px; } listview { columns: 2; lines: 7; } entry { placeholder: "Search emoji..."; }'
""",
        mode=0o755,
    )
    write(
        cfg / "libinput-gestures.conf",
        f"""# macOS / GNOME natural multi-finger touchpad gestures
gesture swipe left 3 xdotool set_desktop --relative -- 1
gesture swipe right 3 xdotool set_desktop --relative -- -1
gesture swipe up 3 skippy-xd
gesture swipe down 3 {home}/.local/bin/noir-window-op.sh toggle-desktop
gesture swipe left 4 xdotool key alt+Right
gesture swipe right 4 xdotool key alt+Left
""",
    )
    write(
        home / ".local" / "bin" / "start-gestures.sh",
        """#!/bin/sh
# Start libinput-gestures ONLY when physical touchpad hardware exists (0 processes on desktops/VMs).
grep -qi 'touchpad' /proc/bus/input/devices 2>/dev/null || exit 0
command -v libinput-gestures >/dev/null 2>&1 || exit 0
pkill -u "$(id -u)" -f '[l]ibinput-gestures' 2>/dev/null || true
nohup libinput-gestures >/dev/null 2>&1 </dev/null &
""",
        mode=0o755,
    )
    write(
        cfg / "autostart" / "libinput-gestures.desktop",
        f"""[Desktop Entry]
Type=Application
Name=Noir Glass Touchpad Gestures
Exec={home}/.local/bin/start-gestures.sh
Hidden=false
X-GNOME-Autostart-enabled=true
""",
    )
    write(
        cfg / "Thunar" / "uca.xml",
        f"""<?xml version="1.0" encoding="UTF-8"?>
<actions>
<action>
	<icon>utilities-terminal</icon>
	<name>Open Terminal Here</name>
	<submenu></submenu>
	<unique-id>1700000000000001-1</unique-id>
	<command>xfce4-terminal --working-directory=%f</command>
	<description>Open translucent terminal in this folder</description>
	<range></range>
	<patterns>*</patterns>
	<startup-notify/>
	<directories/>
</action>
<action>
	<icon>system-search</icon>
	<name>Find in Folder</name>
	<submenu></submenu>
	<unique-id>1700000000000002-2</unique-id>
	<command>xfce4-terminal -T &quot;Find in Folder&quot; --working-directory=%f -x {home}/.local/bin/noir-find-here.sh</command>
	<description>Fuzzy-find filenames or grep contents (fd/rg + fzf)</description>
	<range></range>
	<patterns>*</patterns>
	<directories/>
</action>
<action>
	<icon>drive-harddisk</icon>
	<name>Disk Usage (ncdu)</name>
	<submenu></submenu>
	<unique-id>1700000000000003-3</unique-id>
	<command>xfce4-terminal -T &quot;Disk Usage&quot; -x ncdu %f</command>
	<description>Inspect folder disk usage in terminal</description>
	<range></range>
	<patterns>*</patterns>
	<directories/>
</action>
<action>
	<icon>edit-copy</icon>
	<name>Copy Path</name>
	<submenu></submenu>
	<unique-id>1700000000000004-4</unique-id>
	<command>sh -c &apos;printf &quot;%s&quot; &quot;$1&quot; | xclip -selection clipboard &amp;&amp; notify-send -a &quot;Thunar&quot; &quot;Path copied&quot; &quot;$1&quot;&apos; _ %f</command>
	<description>Copy full file or folder path to clipboard</description>
	<range></range>
	<patterns>*</patterns>
	<directories/>
	<audio-files/>
	<image-files/>
	<other-files/>
	<text-files/>
	<video-files/>
</action>
<action>
	<icon>preferences-desktop-wallpaper</icon>
	<name>Set as Wallpaper</name>
	<submenu></submenu>
	<unique-id>1700000000000005-5</unique-id>
	<command>{home}/.local/bin/noir-set-wallpaper.sh %f</command>
	<description>Apply image to desktop and LightDM greeter</description>
	<range></range>
	<patterns>*</patterns>
	<image-files/>
</action>
<action>
	<icon>security-high</icon>
	<name>SHA256 Checksum</name>
	<submenu></submenu>
	<unique-id>1700000000000006-6</unique-id>
	<command>sh -c &apos;h=$(sha256sum &quot;$1&quot; | awk &quot;{{print \\$1}}&quot;); printf &quot;%s&quot; &quot;$h&quot; | xclip -selection clipboard; notify-send -a &quot;SHA256&quot; &quot;$(basename &quot;$1&quot;)&quot; &quot;$h (copied)&quot;&apos; _ %f</command>
	<description>Compute SHA256 digest and copy to clipboard</description>
	<range></range>
	<patterns>*</patterns>
	<audio-files/>
	<image-files/>
	<other-files/>
	<text-files/>
	<video-files/>
</action>
<action>
	<icon>system-file-manager</icon>
	<name>Open Folder as Root</name>
	<submenu></submenu>
	<unique-id>1700000000000007-7</unique-id>
	<command>pkexec thunar %f</command>
	<description>Open folder with elevated privileges</description>
	<range></range>
	<patterns>*</patterns>
	<directories/>
</action>
<action>
	<icon>accessories-text-editor</icon>
	<name>Edit as Root</name>
	<submenu></submenu>
	<unique-id>1700000000000008-8</unique-id>
	<command>pkexec mousepad %f</command>
	<description>Edit text or config file with elevated privileges</description>
	<range></range>
	<patterns>*</patterns>
	<text-files/>
</action>
</actions>
""",
    )
    write(
        cfg / "mimeapps.list",
        """[Default Applications]
inode/directory=thunar.desktop
x-scheme-handler/http=firefox.desktop
x-scheme-handler/https=firefox.desktop
text/html=firefox.desktop
application/pdf=firefox.desktop
text/plain=org.xfce.mousepad.desktop
application/json=org.xfce.mousepad.desktop
application/x-shellscript=org.xfce.mousepad.desktop
image/png=org.xfce.ristretto.desktop
image/jpeg=org.xfce.ristretto.desktop
image/webp=org.xfce.ristretto.desktop
image/gif=org.xfce.ristretto.desktop
video/mp4=mpv.desktop
video/x-matroska=mpv.desktop
video/webm=mpv.desktop
audio/mpeg=mpv.desktop
audio/flac=mpv.desktop
audio/ogg=mpv.desktop
application/zip=xarchiver.desktop
application/x-7z-compressed=xarchiver.desktop
application/vnd.rar=xarchiver.desktop
application/x-rar=xarchiver.desktop
application/gzip=xarchiver.desktop
application/x-tar=xarchiver.desktop
application/x-compressed-tar=xarchiver.desktop
application/x-xz-compressed-tar=xarchiver.desktop
application/x-bzip-compressed-tar=xarchiver.desktop
application/zstd=xarchiver.desktop
application/x-zstd-compressed-tar=xarchiver.desktop
""",
    )
    write(
        home / ".local" / "bin" / "noir-glass-display-sync.sh",
        f"""#!/bin/sh
# Sync resolution-dependent panel anchors and per-output wallpapers on login & display resize.
command -v xrandr >/dev/null 2>&1 || exit 0
command -v xfconf-query >/dev/null 2>&1 || exit 0

WALLPAPER="{a['wallpapers']['primary']['file']}"
if [ -r "{home}/.config/noir-glass/current-wallpaper" ]; then
    SAVED=$(head -n1 "{home}/.config/noir-glass/current-wallpaper" 2>/dev/null || true)
    [ -n "$SAVED" ] && [ -f "$SAVED" ] && WALLPAPER="$SAVED"
fi
SCR_W=$(xrandr --current 2>/dev/null | sed -n 's/.*current \\([0-9]*\\) x [0-9]*.*/\\1/p' | head -n1)
if [ -n "$SCR_W" ] && [ "$SCR_W" -gt 0 ] 2>/dev/null; then
    MID_POS="p=9;x=$(( SCR_W / 2 ));y=0"
    RIGHT_POS="p=2;x=$(( SCR_W - 1 ));y=0"
    CUR_MID=$(xfconf-query -c xfce4-panel -p /panels/panel-2/position 2>/dev/null || true)
    CUR_RIGHT=$(xfconf-query -c xfce4-panel -p /panels/panel-3/position 2>/dev/null || true)
    [ "$CUR_MID" = "$MID_POS" ] || xfconf-query -c xfce4-panel -p /panels/panel-2/position -n -t string -s "$MID_POS" 2>/dev/null || true
    [ "$CUR_RIGHT" = "$RIGHT_POS" ] || xfconf-query -c xfce4-panel -p /panels/panel-3/position -n -t string -s "$RIGHT_POS" 2>/dev/null || true
fi

RELOAD=0
for o in $(xrandr --query 2>/dev/null | awk '/ connected/{{print $1}}'); do
    CUR_IMG=$(xfconf-query -c xfce4-desktop -p "/backdrop/screen0/monitor${{o}}/workspace0/last-image" 2>/dev/null || true)
    if [ -z "$CUR_IMG" ]; then
        for w in 0 1 2 3; do
            xfconf-query -c xfce4-desktop -p "/backdrop/screen0/monitor${{o}}/workspace${{w}}/last-image" -n -t string -s "$WALLPAPER" 2>/dev/null || true
            xfconf-query -c xfce4-desktop -p "/backdrop/screen0/monitor${{o}}/workspace${{w}}/image-style" -n -t int -s 5 2>/dev/null || true
        done
        RELOAD=1
    fi
done
xfconf-query -c xfce4-desktop -p /desktop-icons/style -n -t int -s 0 2>/dev/null || true
[ "$RELOAD" = 1 ] && xfdesktop --reload 2>/dev/null || true
[ -e "{home}/.config/noir-glass/nightlight-on" ] && command -v sct >/dev/null 2>&1 && sct 4200 >/dev/null 2>&1 || true
""",
        mode=0o755,
    )
    write(
        cfg / "autostart" / "noir-glass-display-sync.desktop",
        f"""[Desktop Entry]
Type=Application
Name=Noir Glass Display Sync
Exec={home}/.local/bin/noir-glass-display-sync.sh
Hidden=false
X-GNOME-Autostart-enabled=true
""",
    )
    write(
        home / ".local" / "bin" / "auto-compositor.sh",
        """#!/bin/sh
# Event-driven XFWM4 compositor + DND toggle (0% idle CPU): disables compositing & pauses Dunst
# while a fullscreen game has focus, restoring both on Alt+Tab/Super+D/exit, plus layout re-sync on resize.
# shortcut: fullscreen windows with _NET_WM_BYPASS_COMPOSITOR=1 or a known game WM_CLASS; add patterns below if a game misses both.
PIDFILE="${XDG_RUNTIME_DIR:-/tmp}/auto-compositor.pid"
DND_FLAG="${XDG_RUNTIME_DIR:-/tmp}/auto-compositor.dnd"
if [ -r "$PIDFILE" ] && [ "$(cat "$PIDFILE")" != "$$" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    exit 0
fi
echo $$ > "$PIDFILE"
restore_dnd() {
    if [ -e "$DND_FLAG" ]; then
        rm -f "$DND_FLAG"
        dunstctl set-paused false 2>/dev/null || true
        xfce4-panel --plugin-event=genmon-14:refresh:bool:true 2>/dev/null || true
    fi
}
cleanup() {
    pkill -P $$ -x xprop 2>/dev/null
    xfconf-query -c xfwm4 -p /general/use_compositing -s true 2>/dev/null
    restore_dnd
    rm -f "$PIDFILE"
}
trap cleanup EXIT
trap 'exit 0' INT TERM HUP
pkill -u "$(id -u)" -f '[x]prop -spy -root _NET_ACTIVE_WINDOW' 2>/dev/null || true

STATE=$(xfconf-query -c xfwm4 -p /general/use_compositing 2>/dev/null || echo "true")
CUR_WID=""
SHOW_DESK="0"
LAST_GEOM=""

xprop -spy -root _NET_ACTIVE_WINDOW _NET_CLIENT_LIST_STACKING _NET_SHOWING_DESKTOP _NET_DESKTOP_GEOMETRY 2>/dev/null | while IFS= read -r line; do
    case "$line" in
        _NET_DESKTOP_GEOMETRY*)
            NEW_GEOM=${line#*= }
            if [ -n "$LAST_GEOM" ] && [ "$NEW_GEOM" != "$LAST_GEOM" ]; then
                "$HOME/.local/bin/noir-glass-display-sync.sh" >/dev/null 2>&1 &
                "$HOME/.config/conky/start.sh" >/dev/null 2>&1 &
            fi
            LAST_GEOM="$NEW_GEOM"
            continue
            ;;
        _NET_ACTIVE_WINDOW*)
            CUR_WID=$(printf '%s' "$line" | sed -n 's/.*# \\(0x[0-9a-fA-F]*\\).*/\\1/p')
            ;;
        _NET_SHOWING_DESKTOP*)
            SHOW_DESK=$(printf '%s' "$line" | awk '{print $NF}')
            ;;
    esac
    WANT="true"
    if [ "$SHOW_DESK" != "1" ] && [ -n "$CUR_WID" ] && [ "$CUR_WID" != "0x0" ]; then
        PROPS=$(xprop -id "$CUR_WID" _NET_WM_STATE _NET_WM_BYPASS_COMPOSITOR WM_CLASS 2>/dev/null) || PROPS=""
        case "$PROPS" in
            *_NET_WM_STATE_HIDDEN*) ;;
            *_NET_WM_STATE_FULLSCREEN*)
                case "$PROPS" in
                    *"_NET_WM_BYPASS_COMPOSITOR(CARDINAL) = 1"*|*'"steam_app_'*|*'"cs2"'*|*'"dota2"'*|*'"hl2_linux"'*|*'"gamescope"'*|*'.exe"'*)
                        WANT="false"
                        ;;
                esac
                ;;
        esac
    fi
    if [ "$WANT" != "$STATE" ]; then
        xfconf-query -c xfwm4 -p /general/use_compositing -s "$WANT" 2>/dev/null
        if [ "$WANT" = "false" ]; then
            if [ "$(dunstctl is-paused 2>/dev/null)" = "false" ]; then
                dunstctl set-paused true 2>/dev/null && : > "$DND_FLAG"
                xfce4-panel --plugin-event=genmon-14:refresh:bool:true 2>/dev/null || true
            fi
        else
            restore_dnd
        fi
        STATE="$WANT"
    fi
done
""",
        mode=0o755,
    )
    write(
        cfg / "autostart" / "auto-compositor.desktop",
        f"""[Desktop Entry]
Type=Application
Name=Auto Compositor Toggle
Exec={home}/.local/bin/auto-compositor.sh
Hidden=false
X-GNOME-Autostart-enabled=true
""",
    )
    write(
        cfg / "autostart" / "dunst.desktop",
        """[Desktop Entry]
Type=Application
Name=Dunst Notifications
Exec=dunst
Hidden=false
X-GNOME-Autostart-enabled=true
""",
    )
    write(
        cfg / "autostart" / "xcape.desktop",
        """[Desktop Entry]
Type=Application
Name=Xcape Super Tap
Exec=xcape -e "Super_L=Alt_L|F1"
Hidden=false
X-GNOME-Autostart-enabled=true
""",
    )

    # 12. LightDM Greeter (1:1 continuity)
    if system_root:
        write(
            system_root / "etc" / "lightdm" / "lightdm-gtk-greeter.conf",
            f"""[greeter]
background = {a['wallpapers']['primary']['file']}
user-background = false
theme-name = {t['name']}
icon-theme-name = {a['icon_theme']}
cursor-theme-name = {a['cursor_theme']}
cursor-theme-size = {a['cursor_size']}
font-name = {ty['sans']} {ty['ui_size']}
xft-antialias = true
xft-dpi = 96
xft-hintstyle = hintslight
xft-rgba = rgb
indicators = ~host;~spacer;~clock;~spacer;~power
clock-format = %a, %b %d   %H:%M
position = 50%,center 50%,center
default-user-image = #avatar-default-symbolic
hide-user-image = false
""",
        )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tokens", required=True)
    ap.add_argument("--home", required=True)
    ap.add_argument("--system-root", default="/")
    ap.add_argument("--base-gresource", default="/usr/share/themes/Arc-Dark/gtk-3.0/gtk.gresource")
    args = ap.parse_args()

    t = json.loads(Path(args.tokens).read_text(encoding="utf-8"))
    home = Path(args.home)
    sys_root = Path(args.system_root)

    user_theme = home / ".themes" / t["name"]
    cached_base = Path(args.tokens).parent / "base-dark.css"
    generate_xfwm4(user_theme, t)
    generate_gtk3_theme(user_theme, t, args.base_gresource, cached_base)
    generate_user_configs(home, t, sys_root)
    print(f"Generated Noir Glass OS ({t['preset']}) into {home} and {sys_root}")


if __name__ == "__main__":
    main()
