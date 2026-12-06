# mackeyd

macOS keyboard behaviour on Debian 13 + GNOME, built on [keyd](https://github.com/rvaiya/keyd).

| Physical key | Acts as |
|---|---|
| Alt | ⌘ Command |
| Super / Windows | ⌥ Option |
| Ctrl | ⌃ Control |

## Install

Needs `git` (`sudo apt install git`).

```sh
git clone git@github.com:yiannis-had/mackeyd.git && bash mackeyd/install.sh
```

Then log out and back in. Also works on Ubuntu 24.04–26.10 (GNOME 46–51), where the script adds the [keyd PPA](https://launchpad.net/~keyd-team/+archive/ubuntu/ppa) if apt has no keyd.

Run it as your normal user (it uses sudo). It is safe to re-run, and the config files it overwrites are backed up as `*.bak-<timestamp>`. It:

1. installs `keyd` and `keyd-application-mapper` and adds you to the `keyd` group (needed for per-app rules),
2. installs `keyd/default.conf` to `/etc/keyd/` and `keyd/app.conf` to `~/.config/keyd/`,
3. removes GNOME's Ctrl+Super shortcuts (see [Zed](#zed)); running `~/.config/mackeyd/gsettings.bak-<timestamp>.sh` puts them back,
4. generates a Zed keymap for your Zed version (or uses `zed/keymap.json`) and installs it to `~/.config/zed/keymap.json`,
5. builds the browser extension,
6. installs and enables keyd's GNOME extension (see [below](#gnome-extension)).

### Browser extension

keyd can't tell whether a text field is focused, so in browsers ⌘ ← / → is sent as a Right Ctrl tap + Home/End. The extension turns that into Back/Forward, except in text fields, where it stays line start/end. Its popup shows what the last press did and has per-site settings. ⌘ [ / ⌘ ] are always Back/Forward.

- **Chrome:** `chrome://extensions` → Developer mode → *Load unpacked* → `browser-extension/dist/chrome`.
- **Firefox:** `about:addons` → gear → *Install Add-on From File* → `browser-extension/dist/mac-nav.xpi`. It's unsigned: Firefox ESR, Developer Edition and Nightly need `xpinstall.signatures.required` set to `false` in `about:config` first. Regular Firefox can only load it until restart (`about:debugging` → *Load Temporary Add-on*).

### GNOME extension

keyd's GNOME extension reports the focused window and starts `keyd-application-mapper`, which applies `app.conf`. The copy here is keyd 2.5.0's (what Debian and Ubuntu ship), patched to:
- also load on GNOME 47–51,
- disconnect its signal handlers on disable (the original added duplicates on every lock/unlock),
- not throw an error when a system dialog opens (GNOME 47+),
- stop only the mapper it started.

To check it: `gnome-extensions info keyd` should show `State: ACTIVE`. Mapper errors go to `~/.config/keyd/app.log`.

## Layout

```
browser-extension/   ⌘ ← / → Back/Forward extension (Chrome, Firefox)
gnome-extension/     keyd's window-tracking extension, patched
install.sh           installer
keyd/app.conf        per-app rules (Terminal, Chrome, Firefox, Slack, Spotify, Files, Zed)
keyd/default.conf    global layers: ⌘, ⌥, combinations, app switcher, Zed's layers
zed/generator/       generate.py, which writes zed/keymap.json, and its tests
zed/keymap.json      generated Zed keymap for Zed 1.31.0
```

## Zed

Zed has an editor and a terminal in one window, so ⌘, ⌥ and ⌃ must reach it as three different modifiers. While Zed has focus, keyd sends:

| Mac key | Physical key | Zed receives | in the keymap |
|---|---|---|---|
| ⌘ | Alt | Ctrl | `ctrl-x` |
| ⌥ | Super | Alt | `alt-x` |
| ⌃ | Ctrl | Ctrl+Super | `ctrl-super-x` |

Because Ctrl+Super stands for real Ctrl, `install.sh` removes GNOME's Ctrl+Super shortcuts, such as opening a new window of dock app 1–9 (and Show Desktop on Ubuntu).

The keymap adds the Mac bindings Zed's Linux keymap lacks. It also makes the terminal panel work like GNOME Terminal:
- ⌘ T opens a new tab and ⌘ W closes it,
- ⌘ C / ⌘ V copy and paste, and ⌘ K clears,
- ⌘ 1–9 select a terminal,
- real Ctrl+letter goes to the shell.

`zed/generator/generate.py` builds it from Zed's own macOS and Linux keymaps and the keyd configs in this repo. To redo it by hand after editing `keyd/*.conf` or updating Zed (needs Python 3.12+):

```sh
cd zed/generator
v=v$(zed --version | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1)
for os in macos linux; do curl -fsSLO "https://raw.githubusercontent.com/zed-industries/zed/$v/assets/keymaps/default-$os.json"; done
python3 -m unittest                            # tests the keyd model and the generated shortcuts
python3 generate.py ~/.config/zed/keymap.json  # without an argument it writes ../keymap.json
```
