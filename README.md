# mac-keys

macOS keyboard behaviour on Debian/Ubuntu + GNOME, built on [keyd](https://github.com/rvaiya/keyd).

| Physical key | Acts as | How |
|---|---|---|
| Alt (left/right) | ⌘ Command | keyd layer `cmd`, sends Ctrl (Linux apps use Ctrl where macOS uses ⌘) |
| Super / Windows | ⌥ Option | keyd layer `opt`, sends no modifier unless mapped (no stray Alt to Slack's menu bar) |
| Ctrl | Ctrl | unchanged, so Ctrl+C still interrupts in terminals |

## Install (Debian 13 / GNOME)

```sh
git clone git@github.com:yiannis-had/mac-keys.git && bash mac-keys/install.sh
```

Then log out and back in. The script can be re-run safely; it backs up anything it replaces as `*.bak-<timestamp>`. It:

1. installs `keyd` and `keyd-application-mapper` from apt,
2. installs `keyd/default.conf` to `/etc/keyd/` and `keyd/app.conf` to `~/.config/keyd/`,
3. installs `zed/keymap.json` to `~/.config/zed/`,
4. builds the browser extension,
5. installs the patched GNOME extension (see below) and enables it.

### Browser extension

- **Chrome:** `chrome://extensions` → Developer mode → *Load unpacked* → `browser-extension/dist/chrome`.
- **Firefox:** `about:addons` → gear → *Install Add-on From File* → `browser-extension/dist/mac-nav.xpi`. The add-on is unsigned:
  - **Firefox ESR** (Debian's default `firefox-esr`), **Developer Edition** and **Nightly**: set `xpinstall.signatures.required` to `false` in `about:config` first.
  - **Regular Firefox** only installs Mozilla-signed add-ons. Sign it for free as an unlisted add-on at [addons.mozilla.org](https://addons.mozilla.org/developers/addon/submit/distribution) ("On your own") and install the signed file, or load it until the next restart via `about:debugging` → This Firefox → *Load Temporary Add-on*.

## Layout

```
keyd/default.conf        global layers: ⌘, ⌥, and composites (⌘⇧, ⌘⌥, ⌃⌘, ⌃⌥)
keyd/app.conf            per-app rules (terminal, Chrome, Firefox, Slack, Spotify, Files, Zed)
zed/keymap.json          makes Zed run Mac Zed's actions for the keys keyd sends
zed/generator/           regenerates the Zed rules from Zed's own keymaps
browser-extension/       ⌘+Arrow Back/Forward (keyd): Chrome + Firefox
gnome-extension/         keyd's window-tracking extension, patched for GNOME 47–49
install.sh               Debian installer
```

## Notes

**App rules match a normalised window class.** `keyd-application-mapper` lowercases the class and turns non-alphanumerics into `-` (`dev.zed.Zed` → `dev-zed-zed`), and matching is case-sensitive, so section headers must be lowercase. `[class|title]` means class *and* title, not "or". To find a class: run `keyd-application-mapper -v` and focus the app.

**⌘+Left/Right in browsers.** keyd can't see whether a text field has focus. In browsers it sends ⌘+Left/Right as a Right-Ctrl tap + Home/End; the extension treats that marked Home/End as Back/Forward unless a text field is focused, where it moves the caret. Real Home/End keys are untouched. The toolbar popup shows why the last press did what it did and has per-site overrides (Auto / Always Back/Forward / Off). ⌘+[ / ⌘+] are always Back/Forward, with or without the extension.

**Zed.** `zed/keymap.json` and the `[dev-zed-zed*]` section of `app.conf` are generated together by `zed/generator/generate.py` from Zed's `default-macos.json` and `default-linux.json` (currently Zed 1.30.2). It routes ⌥ and ⌘⌥ combos to distinct keys, avoids shortcuts GNOME grabs (Ctrl+Alt+arrows, Ctrl+Alt+T, …), and binds each to the action Mac Zed uses. Not reproducible: Mac's real-Ctrl (emacs-style) editor shortcuts, since Ctrl is what ⌘ sends. To regenerate after a Zed update:

```sh
cd zed/generator
v=v1.30.2   # your Zed version tag
for os in macos linux; do curl -fsSLO "https://raw.githubusercontent.com/zed-industries/zed/$v/assets/keymaps/default-$os.json"; done
python3 generate.py   # writes keymap.generated.json and keyd_rules.json for review
```

**GNOME extension.** keyd ships an extension declaring GNOME 45–46 only, so GNOME 48 (Debian 13) refuses it. The copy here declares 47–49 and also disconnects its focus handler on disable (the original leaked one per lock/unlock). It starts `keyd-application-mapper` itself. Check with `gnome-extensions info keyd` → `State: ACTIVE`.
