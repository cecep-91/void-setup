#!/bin/sh
# Screenshot capture (region|window|full|delay) -> ~/Pictures/Screenshots + clipboard + clickable toast
mode="${1:-region}"
mkdir -p "$HOME/Pictures/Screenshots"
f="$HOME/Pictures/Screenshots/$(date +%Y-%m-%d_%H-%M-%S).png"

case "$mode" in
    region) maim -s "$f" ;;
    window) maim -i "$(xdotool getactivewindow)" "$f" ;;
    full)   maim "$f" ;;
    delay)  maim -d 3 "$f" ;;
    *)      printf 'usage: %s [region|window|full|delay]\n' "$0" >&2; exit 2 ;;
esac || exit 0

[ -s "$f" ] || exit 0
xclip -selection clipboard -t image/png < "$f"
(
    act=$(notify-send -a "Screenshot" -i "$f" -A "open=Open" "Screenshot saved" "$(basename "$f") copied to clipboard" 2>/dev/null || true)
    [ "$act" = "open" ] && nohup ristretto "$f" >/dev/null 2>&1 </dev/null &
) >/dev/null 2>&1 </dev/null &
