#!/bin/bash
# macOS-style keys for Debian 13 + GNOME: keyd, app rules, Zed keymap, and a
# GNOME-48-compatible keyd extension. Run as your normal user (uses sudo).
# Safe to re-run; anything it replaces is backed up as *.bak-<timestamp>.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TS=$(date +%Y%m%d-%H%M%S)

backup() { [ -e "$1" ] && ${2:-} cp -a "$1" "$1.bak-$TS" && echo "  backed up $1" || true; }

echo "==> Packages"
if ! command -v keyd-application-mapper >/dev/null || ! { command -v keyd.rvaiya || command -v keyd; } >/dev/null; then
  sudo apt-get update
  sudo apt-get install -y keyd keyd-application-mapper
fi
KEYD=$(command -v keyd.rvaiya || command -v keyd)

echo "==> keyd main config"
sudo mkdir -p /etc/keyd
backup /etc/keyd/default.conf sudo
sudo install -m 644 "$HERE/keyd/default.conf" /etc/keyd/default.conf
sudo systemctl enable --now keyd
sudo "$KEYD" reload

echo "==> keyd app rules"
mkdir -p ~/.config/keyd
backup ~/.config/keyd/app.conf
install -m 644 "$HERE/keyd/app.conf" ~/.config/keyd/app.conf

echo "==> GNOME: free Ctrl+Super for Zed"
# In Zed, keyd sends real Ctrl as Ctrl+Super (see keyd/app.conf). Drop GNOME's
# Ctrl+Super shortcuts so they don't swallow those keys (Ctrl+D, Ctrl+1..9).
# Physical Super is the Opt layer, so these were unreachable anyway.
gsettings set org.gnome.desktop.wm.keybindings show-desktop "['<Primary><Alt>d', '<Super>d']"
for i in 1 2 3 4 5 6 7 8 9; do
  gsettings set org.gnome.shell.keybindings open-new-window-application-$i "[]"
done
if gsettings list-keys org.gnome.shell.extensions.dash-to-dock >/dev/null 2>&1; then
  for i in 1 2 3 4 5 6 7 8 9 10; do
    gsettings set org.gnome.shell.extensions.dash-to-dock app-ctrl-hotkey-$i "[]"
  done
fi

echo "==> Zed keymap"
mkdir -p ~/.config/zed
backup ~/.config/zed/keymap.json
install -m 644 "$HERE/zed/keymap.json" ~/.config/zed/keymap.json

echo "==> Browser extension"
bash "$HERE/browser-extension/build.sh"

echo "==> GNOME extension (patched for GNOME 47-49)"
EXT=~/.local/share/gnome-shell/extensions/keyd
if [ -e "$EXT" ] || [ -L "$EXT" ]; then
  # may be root-owned or a symlink into /usr/share; replace it either way
  if [ -L "$EXT" ] || [ -O "$EXT" ]; then rm -rf "$EXT"; else sudo rm -rf "$EXT"; fi
fi
mkdir -p "$EXT"
install -m 644 "$HERE/gnome-extension/"{extension.js,metadata.json} "$EXT/"

# Enable it. GNOME only discovers new extensions at login, so write the
# setting directly instead of relying on `gnome-extensions enable`.
gsettings set org.gnome.shell disable-user-extensions false
cur=$(gsettings get org.gnome.shell enabled-extensions)
if ! grep -q "'keyd'" <<<"$cur"; then
  if [ "$cur" = "@as []" ] || [ "$cur" = "[]" ]; then new="['keyd']"
  else new="${cur%]}, 'keyd']"; fi
  gsettings set org.gnome.shell enabled-extensions "$new"
fi

cat <<MSG

Done. Remaining steps:
  1. Log out and back in (GNOME loads the extension, which starts
     keyd-application-mapper automatically).
     Check with:  gnome-extensions info keyd    -> State: ACTIVE
  2. Browser extension:
     Chrome:  chrome://extensions -> Developer mode -> Load unpacked ->
              $HERE/browser-extension/dist/chrome
     Firefox: about:addons -> gear -> Install Add-on From File ->
              $HERE/browser-extension/dist/mac-nav.xpi
              (unsigned: see the README for which Firefox builds accept it)
MSG
