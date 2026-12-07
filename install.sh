#!/bin/bash
# macOS-style keys for GNOME on Debian 13 (and Ubuntu 24.04-26.10): keyd, app
# rules, Zed keymap, browser extension build, and keyd's GNOME extension.
# Run as your normal user (uses sudo). Safe to re-run: the config files it
# overwrites are backed up as *.bak-<timestamp>, removed GNOME shortcuts go to a
# restore script.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TS=$(date +%Y%m%d-%H%M%S)

if [ "$(id -u)" -eq 0 ]; then
  echo "Run install.sh as your normal user, not with sudo or as root (it calls sudo itself)." >&2
  exit 1
fi
if ! command -v sudo >/dev/null || ! sudo -v; then
  echo "install.sh needs sudo. On Debian with a root password, run" >&2
  echo "  su - -c 'apt-get install -y sudo && usermod -aG sudo $USER'" >&2
  echo "then reboot and run install.sh again." >&2
  exit 1
fi

backup() { [ -e "$1" ] || return 0; ${2:-} cp -a "$1" "$1.bak-$TS"; echo "  backed up $1"; }

echo "==> Packages"
if ! command -v keyd-application-mapper >/dev/null || ! { command -v keyd.rvaiya || command -v keyd; } >/dev/null; then
  sudo apt-get update
  # Debian 13 has keyd; older Ubuntu releases only get it from the keyd PPA.
  if [ -z "$(LC_ALL=C apt-cache policy keyd 2>/dev/null | grep 'Candidate:' | grep -v '(none)')" ] \
     && grep -qi '^ID=ubuntu' /etc/os-release; then
    sudo apt-get install -y software-properties-common
    sudo add-apt-repository -y ppa:keyd-team/ppa
  fi
  sudo apt-get install -y keyd keyd-application-mapper
fi
KEYD=$(command -v keyd.rvaiya || command -v keyd)
# keyd-application-mapper talks to keyd over a socket only group keyd can use.
# The group takes effect after a reboot.
if ! id -nG "$USER" | grep -qw keyd; then
  sudo groupadd -f --system keyd
  sudo usermod -aG keyd "$USER"
  echo "  added $USER to group keyd"
fi

echo "==> keyd main config"
sudo mkdir -p /etc/keyd
backup /etc/keyd/default.conf sudo
sudo install -m 644 "$HERE/keyd/default.conf" /etc/keyd/default.conf
sudo systemctl enable keyd
# reload if running (keeps the keyboard alive), otherwise start it
sudo "$KEYD" reload 2>/dev/null || sudo systemctl restart keyd

echo "==> keyd app rules"
mkdir -p ~/.config/keyd
backup ~/.config/keyd/app.conf
install -m 644 "$HERE/keyd/app.conf" ~/.config/keyd/app.conf

echo "==> GNOME: free Ctrl+Super for Zed"
# In Zed, keyd sends real Ctrl as Ctrl+Super (see keyd/app.conf). Drop GNOME's
# Ctrl+Super shortcuts so they don't swallow those keys (Ctrl+D, Ctrl+1..9).
# Physical Super is the Opt layer, so these were unreachable anyway. Only the
# Ctrl+Super entries are removed; the old values go to a restore script.
RESTORE=~/.config/mackeyd/gsettings.bak-$TS.sh
# Change a GNOME setting, saving its old value to the restore script.
gset() {
  [ -e "$RESTORE" ] || { mkdir -p ~/.config/mackeyd; echo '#!/bin/sh' >"$RESTORE"; chmod +x "$RESTORE"; }
  printf 'gsettings set %s %s "%s"\n' "$1" "$2" "$(gsettings get "$1" "$2")" >>"$RESTORE"
  gsettings set "$1" "$2" "$3"
}
free_ctrl_super() {
  local schema key value item items new
  local ctrl='<(control|primary|ctrl)>' super='<super>' keep changed=0
  shopt -s nocasematch
  while read -r schema key value; do
    [[ $value == \[* ]] || continue
    keep=()
    IFS=',' read -ra items <<<"${value:1:-1}"
    for item in "${items[@]}"; do
      item=${item# }
      [[ $item =~ $ctrl && $item =~ $super ]] || keep+=("$item")
    done
    [ ${#keep[@]} -eq ${#items[@]} ] && continue
    new="[$(IFS=,; echo "${keep[*]}")]"
    gset "$schema" "$key" "$new"
    changed=1
    echo "  $schema $key: $value -> $new"
  done < <(gsettings list-recursively | grep -E '^[^ ]*(keybindings|media-keys|dash-to-dock) ')
  shopt -u nocasematch
  if [ $changed = 1 ]; then echo "  old values saved to $RESTORE (run it to restore them)"
  else echo "  nothing to change"; fi
}
free_ctrl_super

echo "==> GNOME Terminal: shortcuts for ⌘ + K and ⌘ + A"
# keyd/app.conf sends ⌘ + K / ⌘ + A as Ctrl + Shift + K / A. GNOME Terminal leaves
# Reset and Clear and Select All unbound; bind them, unless already set.
terminal_shortcuts() {
  local schema=org.gnome.Terminal.Legacy.Keybindings:/org/gnome/terminal/legacy/keybindings/ action accel
  gsettings list-keys "$schema" >/dev/null 2>&1 || { echo "  GNOME Terminal not installed"; return 0; }
  for pair in reset-and-clear:'<Control><Shift>k' select-all:'<Control><Shift>a'; do
    action=${pair%%:*} accel=${pair#*:}
    if [ "$(gsettings get "$schema" "$action")" = "'disabled'" ]; then
      gset "$schema" "$action" "$accel"
      echo "  $action: $accel"
    else
      echo "  $action already set to $(gsettings get "$schema" "$action"), leaving it"
    fi
  done
}
terminal_shortcuts

echo "==> Zed keymap"
# Generate a keymap from the installed Zed's own default keymaps, into $1. If
# that isn't possible (no Zed, no network, Python < 3.12), use the committed
# zed/keymap.json. The committed file itself is never modified.
generate_zed_keymap() {
  local zed ver gen="$HERE/zed/generator" os
  zed=$(command -v zed || command -v zeditor) || { echo "  Zed not found"; return 1; }
  ver=$("$zed" --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n1)
  [ -n "$ver" ] || { echo "  couldn't read Zed's version"; return 1; }
  # Preview builds print "Zed preview 1.32.0 ..."; their tag is v1.32.0-pre.
  "$zed" --version 2>/dev/null | grep -q '^Zed preview ' && ver+=-pre
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null \
    || { echo "  needs python3 >= 3.12"; return 1; }
  command -v curl >/dev/null || { echo "  needs curl"; return 1; }
  url=https://raw.githubusercontent.com/zed-industries/zed/v$ver/assets/keymaps
  for f in default-macos default-linux; do
    curl -fsSL -o "$gen/$f.json" "$url/$f.json" || { echo "  couldn't download Zed v$ver's $f keymap"; return 1; }
  done
  # Small override keymaps; older Zed versions don't have them.
  for f in specific-overrides-macos specific-overrides; do
    rm -f "$gen/$f.json"
    curl -fsSL -o "$gen/$f.json" "$url/$f.json" 2>/dev/null || rm -f "$gen/$f.json"
  done
  echo "  generating for Zed v$ver"
  python3 "$gen/generate.py" "$1"
}
keymap=$(mktemp)
trap 'rm -f "$keymap"' EXIT
generate_zed_keymap "$keymap" || { echo "  using the committed zed/keymap.json"; cp "$HERE/zed/keymap.json" "$keymap"; }
mkdir -p ~/.config/zed
backup ~/.config/zed/keymap.json
install -m 644 "$keymap" ~/.config/zed/keymap.json

echo "==> Browser extension"
bash "$HERE/browser-extension/build.sh"

echo "==> GNOME extension"
EXT=~/.local/share/gnome-shell/extensions/keyd
if [ -e "$EXT" ] || [ -L "$EXT" ]; then
  # may be root-owned or a symlink into /usr/share; replace it either way
  if [ -L "$EXT" ] || [ -O "$EXT" ]; then rm -rf "$EXT"; else sudo rm -rf "$EXT"; fi
fi
mkdir -p "$EXT"
install -m 644 "$HERE/gnome-extension/"{extension.js,metadata.json} "$EXT/"

# Enable it. GNOME only discovers new extensions at login, so write the
# setting directly instead of relying on `gnome-extensions enable`.
if [ "$(gsettings get org.gnome.shell disable-user-extensions)" = true ]; then
  gsettings set org.gnome.shell disable-user-extensions false
  echo "  note: user extensions were switched off; turned them back on"
fi
cur=$(gsettings get org.gnome.shell enabled-extensions)
if ! grep -q "'keyd'" <<<"$cur"; then
  if [ "$cur" = "@as []" ] || [ "$cur" = "[]" ]; then new="['keyd']"
  else new="${cur%]}, 'keyd']"; fi
  gsettings set org.gnome.shell enabled-extensions "$new"
fi
# disabled-extensions wins over enabled-extensions, e.g. after turning it off
# in the Extensions app.
dis=$(gsettings get org.gnome.shell disabled-extensions)
if grep -q "'keyd'" <<<"$dis"; then
  gsettings set org.gnome.shell disabled-extensions "$(sed -E "s/'keyd'(, )?//; s/, \]/]/" <<<"$dis")"
fi

cat <<MSG

Done. Remaining steps:
  1. Reboot.
     Check with:  gnome-extensions info keyd    -> State: ACTIVE
                  id -nG | grep -w keyd         -> must list keyd
     Mapper errors go to ~/.config/keyd/app.log
  2. Browser extension:
     Chrome:  chrome://extensions -> Developer mode -> Load unpacked ->
              $HERE/browser-extension/dist/chrome
     Firefox: about:addons -> gear -> Install Add-on From File ->
              $HERE/browser-extension/dist/mac-nav.xpi
              (unsigned: see the README)
MSG
