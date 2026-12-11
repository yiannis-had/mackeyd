# mackeyd

macOS keyboard behaviour on Debian 13 + GNOME, built on [keyd](https://github.com/rvaiya/keyd). Also works on Ubuntu 24.04+.

| Physical key | Acts as |
|---|---|
| Alt | ⌘ Command |
| Super / Windows | ⌥ Option |
| Ctrl | ⌃ Control |

## Install

Run the following and then reboot:

```sh
git clone git@github.com:yiannis-had/mackeyd.git && bash mackeyd/install.sh
```

Run it as your normal user. It is safe to re-run, and the config files it overwrites are backed up as `*.bak-<timestamp>`. It:

1. installs `keyd` and `keyd-application-mapper` and adds you to the `keyd` group (needed for per-app rules),
2. installs `keyd/default.conf` to `/etc/keyd/` and `keyd/app.conf` to `~/.config/keyd/`,
3. changes GNOME and GNOME Terminal shortcuts; `~/.config/mackeyd/gsettings.bak-<timestamp>.sh` undoes it,
4. generates a Zed keymap for your Zed version (or uses `zed/keymap.json`) and installs it to `~/.config/zed/`,
5. installs and enables keyd's GNOME extension (see [below](#gnome-extension)).

The browser extension is installed separately, see [below](#browser-extension).

## Shortcuts

Most ⌘ shortcuts are the app's Ctrl shortcut (⌘ + C, ⌘ + T, ⌘ + ⇧ + Z, ...).

<details>
<summary>Main shortcuts</summary>

| Keys | Does |
|---|---|
| ⌘ + Space, ⌃ + ↑ | Activities overview (search, like Spotlight / Mission Control) |
| ⌘ + Tab | switch apps (Tab / ⇧ + Tab / \` move, Q quits the app) |
| ⌘ + \` | switch windows of the app (⇧ goes back) |
| ⌘ + Q | close the window |
| ⌘ (tap alone) | menu bar (File, Edit, View, ...) |
| ⌘ + M | minimize |
| ⌘ + ← / → / ↑ / ↓ | start / end of line, top / bottom of document (add ⇧ to select) |
| ⌘ + ⌫ / ⌘ + Delete | delete to line start / end |
| ⌥ + ← / → | previous / next word (add ⇧ to select) |
| ⌥ + ⌫ / ⌥ + Delete | delete previous / next word |
| ⌥ + ↑ / ↓ | move line (editors) |
| ⌥ + A / S | app grid / quick settings (GNOME's Super keys) |
| ⌘ + ⌥ + ← / →, ⌘ + ⇧ + [ / ] | previous / next tab |
| ⌘ + ⇧ + 3 | screenshot of the screen |
| ⌘ + ⇧ + 4 / 5 | screenshot tool (area, window, screen recording) |
| ⌃ + ⌘ + Q, ⌥ + L | lock |
| ⌃ + ⌘ + F | fullscreen |
| ⌃ + ⌥ + ↩ | maximize / restore the window |
| ⌃ + ⌥ + ← / → | snap the window to the left / right half |
| ⌃ + ⌘ + Space | emoji (GTK apps) |
| ⌃ + ← / → | previous / next workspace |

Per app (see `keyd/app.conf`):
- **GNOME Terminal:** ⌘ + C / V / T / W / N / F copy, paste, new tab, close, new window, find; ⌘ + K resets and clears; ⌘ + = zooms; ⌘ + ⇧ + [ / ], ⌘ + ⌥ + ← / → and ⌘ + 1–9 switch tabs; ⌘ or ⌥ arrows / ⌫ / Delete edit the line or word. ⌘ + A selects all and ⌘ + G / ⌘ + ⇧ + G find next / previous. Other ⌘ keys do nothing.
- **Chrome / Chromium:** ⌘ + [ / ] Back / Forward, ⌘ + Y history, ⌘ + ⌥ + I / J / C developer tools / console / inspect, ⌘ + Q quits.
- **Firefox / LibreWolf:** ⌘ + [ / ] Back / Forward, ⌘ + Y history, ⌘ + ⌥ + I / K / C developer tools / console / inspector, ⌘ + 1–9 switch tabs, ⌘ + Q quits.
- **Slack:** ⌘ + [ / ] history, ⌘ + Y history list, ⌘ + ⇧ + Space mutes a huddle, ⌘ + ⌥ + ⇧ + C code block, ⌃ + 1–6 tabs, ⌘ + Q quits.
- **Spotify:** ⌘ + [ / ], ⌘ + ⌥ + ← / → and ⌥ + ← / → Back / Forward (⌥ + ← / → still move by word in text fields), ⌘ + ↑ / ↓ volume, ⌘ + Q quits.
- **Files:** ⌘ + [ / ] Back / Forward, ⌘ + ↑ parent folder, ⌘ + ↓ open, ⌘ + ⌫ trash, ⌘ + I properties, ⌘ + ⇧ + G go to folder, ⌘ + ⇧ + . hidden files, ⌘ + ⇧ + [ / ] and ⌘ + ⌥ + ← / → switch tabs.
- **Zed:** ⌘ + Q quits; see [Zed](#zed).

</details>

## GNOME extension

keyd's GNOME extension reports the focused window and starts `keyd-application-mapper`, which applies `app.conf`. The copy here is keyd 2.5.0's, patched to:
- also load on GNOME 47–51,
- disconnect its signal handlers on disable (the original added duplicates on every lock/unlock),
- not throw an error when a system dialog opens (GNOME 47+),
- stop only the mapper it started,
- re-send the focused window after a screenshot or system dialog,
- show a notification if the mapper stops.

To check it: `gnome-extensions info keyd` should show `State: ACTIVE`. Mapper errors go to `~/.config/keyd/app.log`.

## Browser extension

keyd can't tell whether a text field is focused, so in browsers ⌘ + ← / → is sent as a Right Ctrl tap + Home / End. The extension turns that into Back / Forward, except in text fields, where it stays line start / end. Its popup shows what the last press did and has per-site settings.

- **Chrome:** download `mac-nav-chrome.zip` from [Releases](https://github.com/yiannis-had/mackeyd/releases) and extract it, then `chrome://extensions` → Developer mode → *Load unpacked* → the extracted folder.
- **Firefox:** install it from [Firefox Add-ons](https://addons.mozilla.org/firefox/addon/cmd-left-right-arrow-keyd/), or download the signed `mac-nav.xpi` from [Releases](https://github.com/yiannis-had/mackeyd/releases) and open it in Firefox.

To build it from source, run `bash browser-extension/build.sh` (or add `chrome` or `firefox` to build one). It writes to `browser-extension/dist/`:

- `chrome/`: load it with *Load unpacked*; `mac-nav-chrome.zip` is the same files, zipped.
- `mac-nav.xpi`: unsigned, so regular Firefox only loads it until restart (`about:debugging` → *Load Temporary Add-on*). Firefox ESR (Debian's default Firefox), Developer Edition and Nightly can install it for good: set `xpinstall.signatures.required` to `false` in `about:config`, then `about:addons` → gear → *Install Add-on From File*. Regular Firefox ignores that setting.

## Zed

Zed has an editor and a terminal in one window, so ⌘, ⌥ and ⌃ must reach it as three different modifiers. While Zed has focus, keyd sends:

| Mac key | Physical key | Zed receives |
|---|---|---|
| ⌘ | Alt | Ctrl |
| ⌥ | Super | Alt |
| ⌃ | Ctrl | Ctrl + Super |

Because Ctrl + Super stands for real Ctrl, `install.sh` removes GNOME's Ctrl + Super shortcuts, such as opening a new window of dock app 1–9 (and Show Desktop on Ubuntu).

Since ⌘ also arrives as Ctrl, ⌃ + ⌘ usually behaves like ⌃, and ⌃ + ⌥ + ⌘ like ⌃ + ⌥. Use the command palette for the few conflicting shortcuts.

The keymap adds the Mac bindings Zed's Linux keymap lacks, and makes the terminal panel work like GNOME Terminal: ⌘ + T / W open and close tabs, ⌘ + C / V copy and paste, ⌘ + K clears, ⌘ + 1–9 select a terminal, ⌘ keys Zed doesn't use do nothing, and real Ctrl + letter goes to the shell.

The keymap assumes Zed's default base keymap (`"base_keymap": "Zed"`). With another one, such as VS Code, some shortcuts won't match the Mac.

<details>
<summary>Regenerate the keymap</summary>

`zed/generator/generate.py` builds it from Zed's own macOS and Linux keymaps and the keyd configs in this repo. To redo it after editing `keyd/*.conf` or updating Zed (needs Python 3.12+):

```sh
cd zed/generator
v=v$(zed --version | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1)
for f in default-macos default-linux specific-overrides-macos specific-overrides; do curl -fsSLO "https://raw.githubusercontent.com/zed-industries/zed/$v/assets/keymaps/$f.json"; done
python3 -m unittest                            # tests the keyd model and the generated shortcuts
python3 generate.py && cp ../keymap.json ~/.config/zed/   # -v lists skipped shortcuts
```

</details>

## Layout

```
browser-extension/   ⌘ + ← / → Back / Forward extension (Chrome, Firefox)
gnome-extension/     keyd's window-tracking extension, patched
install.sh           installer
keyd/app.conf        per-app rules (terminals, browsers, Slack, Spotify, Files, Zed)
keyd/default.conf    global layers: ⌘, ⌥, combinations, app switcher, Zed's layers
zed/generator/       generate.py, which writes the Zed keymap, and its tests
```

## Updating and uninstalling

To update: `git pull` and run `install.sh` again. It overwrites `~/.config/keyd/app.conf` and `~/.config/zed/keymap.json`, keeping the old ones as `*.bak-<timestamp>`.

<details>
<summary>Uninstall</summary>

```sh
gnome-extensions disable keyd; rm -rf ~/.local/share/gnome-shell/extensions/keyd
sudo rm /etc/keyd/default.conf && sudo systemctl restart keyd   # or: sudo apt remove keyd keyd-application-mapper
rm ~/.config/keyd/app.conf ~/.config/zed/keymap.json             # or restore the *.bak-<timestamp> copies
sh ~/.config/mackeyd/gsettings.bak-<timestamp>.sh                # GNOME's Ctrl + Super shortcuts, if any were removed
```

Then remove the browser extension and reboot.

</details>

## Adding an app

<details>
<summary>Find the window class and add a section</summary>

Add a section to `keyd/app.conf` and re-run `install.sh`. The section name is the app's window class, lowercased, with dots and symbols as `-`. To find it:

```sh
pkill -f keyd-application-mapper; keyd-application-mapper -v   # switch to the app, read "Active window: <class>|<title>"
```

Press Ctrl + C when done, then `gnome-extensions disable keyd && gnome-extensions enable keyd` to start the mapper again.

</details>
