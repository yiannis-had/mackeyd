#!/usr/bin/env python3
"""Write zed/keymap.json, which makes Zed on Linux use Mac Zed's shortcuts.

In Zed, keyd sends the Mac modifiers as (see the Zed section of keyd/default.conf):

    ⌘ (Alt)    -> Ctrl
    ⌥ (Super)  -> Alt
    ⌃ (Ctrl)   -> Ctrl+Super
    Shift      -> Shift

plus a few keys keyd remaps on purpose (⌘ ⌥ ← is Ctrl+Shift+Tab, ...).

For every binding in Zed's macOS keymap, this script works out the keystroke
Zed receives on Linux by reading the keyd config. Where Zed's Linux keymap does
something else with that keystroke, it adds a binding for the Mac action. Then it
adds the terminal rules (add_terminal_rules).

Usage (see the README): put Zed's default-macos.json, default-linux.json and, if
your Zed version has them, specific-overrides(-macos).json in this folder, then run  python3 generate.py [output]
(output defaults to ../keymap.json; install.sh passes a temporary file)
Tests: python3 -m unittest  (in this folder)
"""
import json
import re
import sys
from pathlib import Path
from typing import cast

HERE = Path(__file__).parent
KEYD_MAIN = HERE / '../../keyd/default.conf'
KEYD_APPS = HERE / '../../keyd/app.conf'
ZED_SECTION = '[dev-zed-zed*]'
# Zed's keymaps, each OS's specific overrides loaded after its defaults, like in Zed.
# Zed's default base_keymap ("Zed") adds none; another one (VS Code, JetBrains, ...) isn't modelled.
MAC_KEYMAPS = [HERE / 'default-macos.json', HERE / 'specific-overrides-macos.json']
LINUX_KEYMAPS = [HERE / 'default-linux.json', HERE / 'specific-overrides.json']
OUTPUT = HERE / '../keymap.json'

# A Zed action: "name", ["name", arguments] or null.
type Action = str | list[object] | None
# Bindings from one keymap file: (context, keys) -> action.
type Bindings = dict[tuple[str, str], Action]
# The keymap we write: context -> {keys: action}.
type Keymap = dict[str, dict[str, Action]]

# The physical key behind each Mac modifier (Alt is ⌘, Super is ⌥).
MAC_MODIFIER_KEYS = {'cmd': 'leftalt', 'alt': 'leftmeta', 'ctrl': 'leftcontrol', 'shift': 'leftshift'}

# Keystrokes GNOME takes before Zed sees them.
GNOME_GRABS = {
    'ctrl-alt-t', 'ctrl-alt-d', 'ctrl-alt-delete', 'ctrl-alt-tab', 'ctrl-alt-escape',
    'ctrl-alt-up', 'ctrl-alt-down', 'ctrl-alt-left', 'ctrl-alt-right',
    'ctrl-alt-shift-left', 'ctrl-alt-shift-right', 'ctrl-alt-shift-r',
    'alt-tab', 'alt-shift-tab', 'alt-`', 'alt-~', 'alt-escape', 'alt-space',
    'alt-f1', 'alt-f2', 'alt-f4', 'alt-f5', 'alt-f6', 'alt-shift-f6', 'alt-f7', 'alt-f8', 'alt-f10',
    'alt-shift-escape', 'ctrl-alt-shift-escape', 'ctrl-alt-shift-tab', 'ctrl-alt-shift-up', 'ctrl-alt-shift-down',
    *(f'ctrl-alt-f{i}' for i in range(1, 13)),
}


# --- Key names --------------------------------------------------------------

# Zed writes punctuation as the character, keyd uses names.
ZED_TO_KEYD = {'`': 'grave', '-': 'minus', '=': 'equal', '[': 'leftbrace', ']': 'rightbrace',
               '\\': 'backslash', ';': 'semicolon', "'": 'apostrophe', ',': 'comma',
               '.': 'dot', '/': 'slash', 'escape': 'esc'}
KEYD_TO_ZED = {v: k for k, v in ZED_TO_KEYD.items()}
# Zed writes Shift+punctuation as the shifted character ("cmd-{" is ⌘ ⇧ [).
SHIFTED = {'~': '`', '_': '-', '+': '=', '{': '[', '}': ']', '|': '\\', ':': ';', '"': "'",
           '<': ',', '>': '.', '?': '/', '!': '1', '@': '2', '#': '3', '$': '4', '%': '5',
           '^': '6', '&': '7', '*': '8', '(': '9', ')': '0'}
UNSHIFTED = {v: k for k, v in SHIFTED.items()}
KEYD_MODIFIERS = {'C': 'ctrl', 'M': 'super', 'A': 'alt', 'S': 'shift'}
ZED_MODIFIER_ORDER = ['ctrl', 'super', 'alt', 'shift']


def parse_zed_keystroke(stroke: str) -> tuple[set[str], str]:
    """'cmd-shift-[' -> ({'cmd', 'shift'}, '['); shifted characters become shift + key."""
    if stroke == '-':
        return set(), '-'
    if stroke.endswith('--'):
        modifiers, key = stroke[:-2].split('-'), '-'
    else:
        *modifiers, key = stroke.split('-')
    modifier_set = set(modifiers) - {''}
    if key in SHIFTED:
        modifier_set.add('shift')
        key = SHIFTED[key]
    return modifier_set, key


def format_zed_keystroke(modifiers: set[str], key: str) -> str:
    """Linux Zed style: ordered modifiers, and Shift+punctuation as the shifted character."""
    if 'shift' in modifiers and key in UNSHIFTED:
        modifiers = modifiers - {'shift'}
        key = UNSHIFTED[key]
    return '-'.join([m for m in ZED_MODIFIER_ORDER if m in modifiers] + [key])


def normalize(keys: str) -> str:
    """Bring a Linux keymap entry like 'ctrl-shift-/' into format_zed_keystroke's form."""
    return ' '.join(format_zed_keystroke(*parse_zed_keystroke(s)) for s in keys.split(' '))


# --- keyd ------------------------------------------------------------------

class Keyd:
    """Just enough of keyd to answer: which keystroke does this key combination send?

    keyd's rules (man keyd, "Layers" and "Composite Layers"):
    - Holding a modifier key activates its layer, e.g. Alt -> [cmd:C].
    - A key bound in an active layer sends its binding plus the modifiers of the
      *other* active layers. A key bound in a composite layer such as [cmd+zopt]
      sends its binding plus the modifiers of the active layers outside it.
    - An unbound key sends itself plus the modifiers of all active layers.
    """

    def __init__(self, main_config: str, app_config: str = '', app_section: str = ''):
        """Takes the text of default.conf, and optionally of app.conf plus the
        section whose rules to apply on top (e.g. '[dev-zed-zed*]')."""
        self.modifiers: dict[str, set[str]] = {
            'shift': {'shift'}, 'control': {'ctrl'}, 'alt': {'alt'}, 'meta': {'super'}}
        self.bindings: dict[str, dict[str, str]] = {'main': {}}
        self._read_main(main_config)
        if app_section:
            self._read_app_rules(app_config, app_section)

    @classmethod
    def from_repo(cls) -> 'Keyd':
        return cls(KEYD_MAIN.read_text(), KEYD_APPS.read_text(), ZED_SECTION)

    def _read_main(self, text: str) -> None:
        layer = ''
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            header = re.fullmatch(r'\[([^\]:]+)(?::([A-Z-]+))?\]', line)
            if header:
                layer, mods = header.group(1), header.group(2)
                if mods:
                    self.modifiers[layer] = {KEYD_MODIFIERS[m] for m in mods.split('-')}
                _ = self.bindings.setdefault(layer, {})
            elif layer != 'ids':
                key, value = (part.strip() for part in line.split('=', 1))
                self.bindings[layer][key] = value

    def _read_app_rules(self, text: str, section: str) -> None:
        """Apply one app's rules from app.conf, e.g. 'cmd.q = C-q', on top."""
        for line in text.split(section, 1)[1].splitlines():
            line = line.strip()
            if line.startswith('['):
                break
            if line and not line.startswith('#'):
                target, value = (part.strip() for part in line.split('=', 1))
                layer, key = target.split('.', 1)
                self.bindings.setdefault(layer, {})[key] = value

    def layer_of(self, physical_key: str) -> str:
        """The layer a modifier key activates when held, e.g. 'leftalt' -> 'cmd'
        for layer(cmd) or overload(cmd, f10)."""
        match = re.fullmatch(r'(?:layer\((\w+)|overload\((\w+),.*)\)', self.bindings['main'].get(physical_key, ''))
        if match:
            return match.group(1) or match.group(2)
        return {'leftshift': 'shift', 'leftcontrol': 'control', 'leftalt': 'alt', 'leftmeta': 'meta'}[physical_key]

    def press(self, layers: list[str], key: str) -> tuple[set[str], str] | None:
        """Modifiers and key sent for `key` with these layers active, or None for a
        binding that isn't a plain keystroke (macros, app switcher, ...)."""
        composites = [name for name in self.bindings if '+' in name and set(name.split('+')) <= set(layers)]
        candidates = sorted(composites, key=lambda name: -len(name.split('+'))) + layers
        for name in candidates:
            binding = self.bindings.get(name, {}).get(key)
            if binding is not None:
                others = set(layers) - set(name.split('+'))
                return self._keystroke(binding, others)
        return set[str]().union(*(self.modifiers.get(layer, set[str]()) for layer in layers)), key

    def _keystroke(self, binding: str, other_layers: set[str]) -> tuple[set[str], str] | None:
        if '(' in binding or binding == 'noop':
            return None
        *mods, key = binding.split('-')
        modifiers = {KEYD_MODIFIERS[m] for m in mods}
        for layer in other_layers:
            modifiers |= self.modifiers.get(layer, set())
        return modifiers, key


def linux_keystroke(keyd: Keyd, mac_stroke: str) -> str | None:
    """The keystroke Linux Zed receives for a Mac keystroke, or None if it never
    reaches Zed (keyd uses the combination for something else, or GNOME takes it)."""
    mac_modifiers, key = parse_zed_keystroke(mac_stroke)
    if mac_modifiers - set(MAC_MODIFIER_KEYS):  # fn-...
        return None
    layers = [keyd.layer_of(MAC_MODIFIER_KEYS[m]) for m in ('shift', 'ctrl', 'alt', 'cmd') if m in mac_modifiers]
    sent = keyd.press(layers, ZED_TO_KEYD.get(key, key))
    if sent is None:
        return None
    modifiers, keyd_key = sent
    if 'super' in modifiers and 'ctrl' not in modifiers:
        return None  # keyd only sends Super without Ctrl for GNOME shortcuts (snap window, ...)
    stroke = format_zed_keystroke(modifiers, KEYD_TO_ZED.get(keyd_key, keyd_key))
    return None if stroke in GNOME_GRABS else stroke


# --- Zed keymaps -----------------------------------------------------------

def focused_node(context: str) -> str:
    """The element a context describes: 'AcpThread > Editor && x' -> 'Editor', '' -> ''."""
    match = re.match(r'\s*!?\(?\s*(\w+)', context.split('>')[-1])
    return match.group(1) if match else ''


def is_plain(context: str) -> bool:
    """A bare element name such as 'Editor': it applies wherever that element has focus."""
    return re.fullmatch(r'\w+', context) is not None


def shadows(winner: str, loser: str) -> bool:
    """Whether a binding in `loser` would hide one in `winner` for the same keys
    wherever `winner` applies. Zed tries deeper contexts first, and context-free
    bindings count as deepest, so the loser must be dropped there."""
    if not is_plain(winner):
        return False
    return loser == '' or winner == 'Workspace' or focused_node(loser) == winner


def load_keymap(paths: list[Path], normalize_keys: bool = False) -> Bindings:
    """Read Zed's keymaps (JSON with // comments and trailing commas), skipping
    files that don't exist. Later entries win, like in Zed."""
    blocks: list[dict[str, object]] = []
    for path in paths:
        if path.exists():
            text = path.read_text()
            text = re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*', lambda m: m.group(1) or '', text)
            text = re.sub(r',(\s*[}\]])', r'\1', text)
            blocks += cast(list[dict[str, object]], json.loads(text))
    table: Bindings = {}
    for block in blocks:
        context = str(block.get('context', ''))
        bindings = cast(dict[str, Action], block.get('bindings', {}))
        for keys, action in bindings.items():
            table[(context, normalize(keys) if normalize_keys else keys)] = action
    return table


def build_keymap(keyd: Keyd, mac: Bindings, linux: Bindings) -> tuple[Keymap, list[str], list[str]]:
    """The keymap to write, the Mac bindings skipped because their keys never reach
    Zed, and notes on Mac bindings that collided with another one."""
    # Translate every Mac binding. When two Mac shortcuts arrive as the same Linux
    # keystroke (⌃ X and ⌘ ⌃ X both send Ctrl+Super+X), keep the one with fewer
    # modifiers; on a tie, the one Zed lists first (⌘ ↑ over ⌘ Home: both send Ctrl+Home).
    chosen: dict[tuple[str, str], tuple[int, Action]] = {}
    mac_keys_of: dict[tuple[str, str], str] = {}
    skipped: list[str] = []
    notes: list[str] = []
    for (context, mac_keys), action in mac.items():
        strokes: list[str] = []
        for mac_stroke in mac_keys.split(' '):
            stroke = linux_keystroke(keyd, mac_stroke)
            if stroke is None:
                break
            strokes.append(stroke)
        else:
            rank = sum(len(parse_zed_keystroke(s)[0]) for s in mac_keys.split(' '))
            slot = (context, ' '.join(strokes))
            if slot in chosen and rank == chosen[slot][0] and chosen[slot][1] != action:
                notes.append(f'{context or "(any)"}: {mac_keys} ({action}) loses to {mac_keys_of[slot]} '
                             + f'({chosen[slot][1]}), both arrive as {slot[1]}')
            if slot not in chosen or rank < chosen[slot][0]:
                chosen[slot] = (rank, action)
                mac_keys_of[slot] = mac_keys
            continue
        skipped.append(f'{context or "(any)"}: {mac_keys} ({action})')

    # The same rule across contexts: when a Mac shortcut with more modifiers lands
    # on the same Linux keys in a context that would hide the one with fewer
    # (⌃ ⌥ ⌘ W in Pane over ⌃ ⌥ W in Workspace), drop it.
    by_keys: dict[str, list[tuple[str, int]]] = {}
    for (context, keys), (rank, _) in chosen.items():
        by_keys.setdefault(keys, []).append((context, rank))
    for keys, entries in by_keys.items():
        for loser, loser_rank in entries:
            for winner, winner_rank in entries:
                if winner_rank < loser_rank and winner != loser and shadows(winner, loser):
                    notes.append(f'{loser or "(any)"}: {mac_keys_of[(loser, keys)]} dropped, it would hide '
                                 + f'{mac_keys_of[(winner, keys)]} in {winner} (both arrive as {keys})')
                    del chosen[(loser, keys)]
                    break

    # Write the bindings Linux Zed gets wrong. Zed ranks user bindings above its
    # defaults, so for each keystroke written (and each chord's first stroke), also
    # write the Mac bindings for it that Linux already agrees with, in Mac order:
    # otherwise a written binding could beat a later, more specific Mac one (⌘ ⌥ Z
    # is git::Restore, but agent::Reject in an agent diff), or a written chord could
    # keep a single ⌘ K waiting for a second key.
    differs = {slot for slot, (_, action) in chosen.items() if linux.get(slot, '<unbound>') != action}
    written = {keys for _, keys in differs} | {keys.split(' ')[0] for _, keys in differs}
    keymap: Keymap = {}
    for (context, keys), (_, action) in chosen.items():
        if (context, keys) in differs or keys in written:
            keymap.setdefault(context, {})[keys] = action

    # Linux Zed may bind a key in the editor or terminal where Mac Zed leaves it to
    # the pane or workspace (Terminal ctrl-shift-f is find in terminal, but ⌘ ⇧ F
    # is project search; ⌘ P with completions open moves in the menu). There, write
    # the pane's or workspace's Mac action, so it wins as it does on a Mac.
    # Context-free Linux bindings can't be overridden this way without hiding
    # everything else, so they are left alone.
    mac_nodes = {(focused_node(context), keys) for context, keys in chosen}
    for (context, keys), action in linux.items():
        node = focused_node(context)
        if node not in ('Editor', 'Terminal') or (node, keys) in mac_nodes or keys in keymap.get(context, {}):
            continue
        mac_action = next((chosen[(outer, keys)][1] for outer in ('Pane', 'Workspace') if (outer, keys) in chosen), None)
        if mac_action is not None and mac_action != action:
            keymap.setdefault(context, {})[keys] = mac_action

    # Linux Zed binds some ⌥ keys Mac Zed leaves alone (⌥ T reruns a task, ⌥ Y stages
    # a hunk, ⌥ 1-9 switch tabs). Turn them off, so they type or reach the shell as on a Mac.
    mac_first_strokes = {keys.split(' ')[0] for _, keys in chosen}
    for (context, keys), action in linux.items():
        first = keys.split(' ')[0]
        modifiers, key = parse_zed_keystroke(first)
        if action and 'alt' in modifiers and modifiers <= {'alt', 'shift'} and len(key) == 1 and first not in mac_first_strokes:
            _ = keymap.setdefault(context, {}).setdefault(keys, None)

    # Linux binds ⌘ Y / ⌥ ⌘ Y / ⌥ ⌘ Z in the editor, so in the agent's message editor
    # they would redo, stage, ... instead of answering a tool call as on a Mac.
    for keys in ('ctrl-y', 'ctrl-alt-y', 'ctrl-alt-z'):
        if ('AcpThread', keys) in chosen:
            keymap.setdefault('AcpThread > Editor', {})[keys] = chosen[('AcpThread', keys)][1]

    # Linux Zed binds Ctrl+G to "go to line" inside the editor, which hides Mac's
    # ⌘ G (next match, bound on the pane). Mac's go to line is ⌃ G, already bound.
    keymap.setdefault('Editor && mode == full', {})['ctrl-g'] = 'search::SelectNextMatch'

    # Linux's context-free Ctrl+Alt+L (LSP menu) counts as deepest, so it beats Mac's ⌘ ⌥ L
    # in the search bars and the agent. Bind those for the focused element, which ties with
    # it and wins as a user binding. With no search bar open, toggling the selection passes
    # the key on, so the LSP menu still opens.
    for context, mac_context in (('BufferSearchBar > Editor', 'BufferSearchBar'), ('ProjectSearchBar > Editor', 'Pane'),
                                 ('Pane > Terminal', 'Pane'), ('AcpThread > Editor', 'AcpThread')):
        if (mac_context, 'ctrl-alt-l') in chosen:
            keymap.setdefault(context, {})['ctrl-alt-l'] = chosen[(mac_context, 'ctrl-alt-l')][1]

    # Linux binds Ctrl+Shift+J (join lines) in every editor, which beats Mac's ⌘ ⇧ J (search
    # filters) in project search. Bind that for the editors inside project search.
    for context in ('ProjectSearchView', 'ProjectSearchBar'):
        if (context, 'ctrl-shift-j') in chosen:
            keymap.setdefault(f'{context} > Editor', {})['ctrl-shift-j'] = chosen[(context, 'ctrl-shift-j')][1]

    # In an open menu of the menu bar (title_bar.show_menus), Linux Zed's ← / → open and
    # close submenus and don't pass the key on, so its own ← / → for the previous / next
    # menu never run. Move between menus as on a Mac (↩ opens a submenu); in a submenu,
    # ← still goes back. The submenu rule must come after: both match there, and later wins.
    keymap['ApplicationMenu > menu'] = {'left': 'app_menu::ActivateMenuLeft', 'right': 'app_menu::ActivateMenuRight'}
    keymap['ApplicationMenu > menu > menu'] = {'left': 'menu::SelectParent'}

    add_terminal_rules(keymap, mac, linux)
    return keymap, skipped, notes


def applies_in_terminal(context: str) -> bool:
    """Whether a binding in this context can fire while the terminal has focus."""
    return context == '' or (focused_node(context) in ('Workspace', 'Pane', 'Dock', 'Terminal')
                             and '!Terminal' not in context)


def add_terminal_rules(keymap: Keymap, mac: Bindings, linux: Bindings) -> None:
    """Zed's terminal panel works like GNOME Terminal: ⌘ for terminal commands,
    real Ctrl for the shell."""
    terminal = keymap.setdefault('Terminal', {})
    # Real Ctrl+letter goes to the shell.
    for letter in 'abcdefghijklmnopqrstuvwxyz':
        terminal[f'ctrl-super-{letter}'] = ['terminal::SendKeystroke', f'ctrl-{letter}']
    # ... and Ctrl+punctuation/Space (⌃ _ undo, ⌃ \ quit, ⌃ [ Esc, ⌃ Space mark).
    for key in ('[', '\\', ']', '_', '@', '^', 'space'):
        terminal[f'ctrl-super-{key}'] = ['terminal::SendKeystroke', f'ctrl-{key}']

    # Linux Zed's terminal sends some Ctrl keys to the shell (ctrl-w, ctrl-q, ...).
    # Here those are ⌘ keys, so run what Mac Zed runs for them (⌘ W closes, ⌘ Q quits).
    for (context, keys), action in linux.items():
        forwards_ctrl_key = keys.startswith('ctrl-') and action == ['terminal::SendKeystroke', keys]
        if context == 'Terminal' and forwards_ctrl_key and keys not in terminal:
            for outer in ('Terminal', 'Pane', 'Workspace', ''):
                mac_action = mac.get((outer, keys.replace('ctrl-', 'cmd-')))
                if mac_action:
                    terminal[keys] = mac_action
                    break
            else:
                terminal[keys] = SWALLOW  # e.g. ⌘ E: real ⌃ E still sends ^E

    # Any other ⌘ key Zed doesn't bind would reach the shell as a control
    # character (⌘ Z suspends, ⌘ \\ quits, ⌘ U kills the line). Terminal.app ignores
    # them, so do the same, unless something outside the terminal uses the key.
    def used_outside(keys: str) -> bool:
        tables = [*((c, k) for c, b in keymap.items() for k in b), *linux, *((c, k.replace('cmd-', 'ctrl-')) for c, k in mac)]
        return any(applies_in_terminal(c) and (k == keys or k.startswith(keys + ' ')) for c, k in tables)
    for key in [*'abcdefghijklmnopqrstuvwxyz', '[', ']', '\\', '/', '_', '@', '^', 'space']:
        keys = f'ctrl-{key}'
        if keys not in terminal and not used_outside(keys):
            terminal[keys] = SWALLOW

    # Linux-only terminal keys: ⌘ ⇧ W closes the window as on a Mac, ⌘ ↩ and ⌘ ⇧ R do nothing.
    terminal['ctrl-shift-w'] = 'workspace::CloseWindow'
    terminal['ctrl-enter'] = terminal['ctrl-shift-r'] = SWALLOW

    # GNOME Terminal habits Mac Zed doesn't have: ⌘ T new tab, ⌘ 1..9 go to tab N.
    terminal['ctrl-t'] = 'workspace::NewTerminal'
    for n in range(1, 10):
        terminal[f'ctrl-{n}'] = ['pane::ActivateItem', n - 1]


# A terminal binding that sends nothing (null would let the key reach the shell).
SWALLOW: Action = ['terminal::SendText', '']

# Linux Zed bindings to remove, by context. Writing a Mac binding over one isn't
# enough: when the Mac action has nothing to do, Zed falls back to the default.
UNBIND: dict[str, dict[str, Action]] = {
    # Context-free ⌃ N / ⌃ P / Ctrl+O, which arrive here as ⌘ N / ⌘ P / ⌘ O and would
    # beat the workspace's new file / file finder / open in lists and pickers.
    '': {'ctrl-n': 'menu::SelectNext', 'ctrl-p': 'menu::SelectPrevious', 'ctrl-o': 'workspace::OpenFiles'},
    # Ctrl+G go to line: ⌘ G with no search to step through would open it. Mac's is ⌃ G.
    'Editor && mode == full': {'ctrl-g': 'go_to_line::Toggle'},
    # Linux copies of Mac ⌃ shortcuts (whose Mac versions arrive here as Ctrl+Super and are
    # bound), sitting on ⌘ keys Mac uses there. ⌘ N is new file, not the next completion (⌃ N):
    'Editor && (showing_code_actions || showing_completions)': {'ctrl-n': 'editor::ContextMenuNext'},
    # ⌘ ↩ searches in a new tab, not a newline (⌃ ↩):
    'ProjectSearchBar && !in_replace > Editor': {'ctrl-enter': 'editor::Newline'},
    # ⌘ R toggles the right dock, not diagnostics refresh (⌃ R):
    'Diagnostics': {'ctrl-r': 'diagnostics::ToggleDiagnosticsRefresh'},
    # ⌘ - zooms out, not back (⌃ -):
    'AcpThread': {'ctrl--': 'pane::GoBack'},
    # ⌘ ⇧ R runs a task, not the agent diff (⌃ ⇧ R):
    'AcpThread > Editor': {'ctrl-shift-r': 'agent::OpenAgentDiff'},
    'Editor && editor_agent_diff': {'ctrl-shift-r': 'agent::OpenAgentDiff'},
}


HEADER = """\
// Mac Zed's shortcuts for Zed on Linux. Generated by zed/generator/generate.py from
// Zed's own macOS and Linux keymaps; edit the generator, not this file.
//
// keyd sends the Mac modifiers to Zed as:
//   ⌘ -> ctrl     ⌥ -> alt     ⌃ -> ctrl-super     (so "ctrl-super-d" means ⌃ D)
// Zed's Linux keymap already handles most shortcuts the Mac way; this file lists the
// ones where it differs, plus Mac bindings that must keep their order around them. In the terminal, ⌘ works like in GNOME Terminal
// (⌘ T, ⌘ W, ⌘ C, ⌘ V, ⌘ K, ⌘ 1-9), ⌘ keys Zed doesn't use do nothing, and real Ctrl goes to the shell.
"""


def to_json(keymap: Keymap) -> str:
    blocks: list[dict[str, object]] = [{'context': c, 'unbind': u} for c, u in UNBIND.items()]
    blocks.extend({'context': context, 'bindings': bindings} for context, bindings in keymap.items() if bindings)
    return HEADER + json.dumps(blocks, indent=2, ensure_ascii=False) + '\n'


def main() -> None:
    keymap, skipped, notes = build_keymap(Keyd.from_repo(), load_keymap(MAC_KEYMAPS), load_keymap(LINUX_KEYMAPS, normalize_keys=True))
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    output = Path(args[0]) if args else OUTPUT
    _ = output.write_text(to_json(keymap))
    print(f'{output.resolve()}: {sum(map(len, keymap.values()))} bindings in {len(keymap)} contexts')
    if '-v' in sys.argv or '--verbose' in sys.argv:
        print('Mac bindings skipped (keyd or GNOME use their keys):', *skipped, sep='\n  ')
        print('Collisions (two Mac shortcuts arrive as the same keys):', *notes, sep='\n  ')
    else:
        print(f'{len(skipped)} Mac bindings skipped (keyd or GNOME use their keys), '
              + f'{len(notes)} collisions resolved; -v lists them')


if __name__ == '__main__':
    main()
