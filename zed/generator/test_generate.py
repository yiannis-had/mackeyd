"""Tests for generate.py. Run in this folder:  python3 -m unittest

The keymap tests need default-macos.json and default-linux.json here (see the
README) and are skipped without them.
"""
import unittest
from functools import cache

from generate import (
    LINUX_KEYMAP,
    MAC_KEYMAP,
    Action,
    Keyd,
    Keymap,
    build_keymap,
    format_zed_keystroke,
    linux_keystroke,
    load_keymap,
    normalize,
    parse_zed_keystroke,
)


class KeystrokeNames(unittest.TestCase):
    def test_shifted_punctuation_is_shift_plus_key(self):
        self.assertEqual(parse_zed_keystroke('cmd-{'), ({'cmd', 'shift'}, '['))
        self.assertEqual(format_zed_keystroke({'ctrl', 'shift'}, '['), 'ctrl-{')

    def test_minus_key(self):
        self.assertEqual(parse_zed_keystroke('ctrl--'), ({'ctrl'}, '-'))
        self.assertEqual(parse_zed_keystroke('-'), (set(), '-'))

    def test_normalize_orders_modifiers(self):
        self.assertEqual(normalize('shift-ctrl-p'), 'ctrl-shift-p')
        self.assertEqual(normalize('ctrl-shift-/ ctrl-k'), 'ctrl-? ctrl-k')


SMALL_KEYD = Keyd("""
[main]
leftalt = layer(cmd)
leftmeta = layer(opt)

[cmd:C]
left = home
q = macro(A-f4)

[opt:A]

[cmd+opt]
left = C-S-tab
""")


class KeydRules(unittest.TestCase):
    """keyd's documented layer rules (man keyd, "Layers"), on a small config."""

    def test_unbound_key_gets_the_layer_modifiers(self):
        self.assertEqual(SMALL_KEYD.press(['cmd'], 'c'), ({'ctrl'}, 'c'))
        self.assertEqual(SMALL_KEYD.press(['cmd', 'opt'], 'x'), ({'ctrl', 'alt'}, 'x'))

    def test_bound_key_drops_its_own_layer_modifier_but_keeps_others(self):
        self.assertEqual(SMALL_KEYD.press(['cmd'], 'left'), (set(), 'home'))
        self.assertEqual(SMALL_KEYD.press(['shift', 'cmd'], 'left'), ({'shift'}, 'home'))

    def test_composite_layer_wins_and_drops_its_parts_modifiers(self):
        self.assertEqual(SMALL_KEYD.press(['cmd', 'opt'], 'left'), ({'ctrl', 'shift'}, 'tab'))

    def test_macros_are_not_keystrokes(self):
        self.assertIsNone(SMALL_KEYD.press(['cmd'], 'q'))

    def test_modifier_keys_map_to_layers(self):
        self.assertEqual(SMALL_KEYD.layer_of('leftalt'), 'cmd')
        self.assertEqual(SMALL_KEYD.layer_of('leftshift'), 'shift')


REPO_KEYD = Keyd.from_repo()

# Mac shortcut -> what Zed receives, measured on the real keyd with the repo config.
EXPECTED: dict[str, str] = {
    # ⌘ -> Ctrl, ⌥ -> Alt, ⌃ -> Ctrl+Super
    'cmd-c': 'ctrl-c',
    'alt-b': 'alt-b',
    'ctrl-d': 'ctrl-super-d',
    'ctrl-shift-t': 'ctrl-super-shift-t',
    'cmd-alt-x': 'ctrl-alt-x',
    # keys keyd remaps on purpose
    'cmd-left': 'home',
    'cmd-shift-left': 'shift-home',
    'cmd-up': 'ctrl-home',
    'cmd-backspace': 'ctrl-backspace',
    'cmd-alt-backspace': 'ctrl-alt-backspace',
    'alt-cmd-left': 'ctrl-shift-tab',
    'cmd-}': 'ctrl-tab',
    'alt-cmd-up': 'ctrl-shift-up',
    'alt-cmd-t': 'ctrl-alt-shift-t',
    'cmd-q': 'ctrl-q',
    'cmd-shift-h': 'ctrl-shift-h',
    'ctrl-cmd-f': 'f11',
}
NEVER_REACH_ZED: list[str] = [
    'cmd-h',           # minimize (GNOME)
    'cmd-tab',         # app switcher
    'ctrl-alt-left',   # snap window (GNOME)
    'alt-tab',         # GNOME window switcher
    'fn-f',
]


class WhatZedReceives(unittest.TestCase):
    """What Zed gets for Mac shortcuts with the repo's keyd config. The expected
    values were measured on the real keyd, so a failure means the config or the
    model changed."""

    def test_mac_shortcuts(self):
        for mac, linux in EXPECTED.items():
            with self.subTest(mac=mac):
                self.assertEqual(linux_keystroke(REPO_KEYD, mac), linux)

    def test_shortcuts_keyd_or_gnome_use(self):
        for mac in NEVER_REACH_ZED:
            with self.subTest(mac=mac):
                self.assertIsNone(linux_keystroke(REPO_KEYD, mac))


@cache
def generated_keymap() -> Keymap:
    mac = load_keymap(MAC_KEYMAP)
    linux = load_keymap(LINUX_KEYMAP, normalize_keys=True)
    return build_keymap(REPO_KEYD, mac, linux)[0]


@unittest.skipUnless(MAC_KEYMAP.exists() and LINUX_KEYMAP.exists(), "Zed's default keymaps not downloaded")
class GeneratedKeymap(unittest.TestCase):
    """The behaviour the README promises."""

    def binding(self, context: str, keys: str) -> Action:
        return generated_keymap().get(context, {}).get(keys, '<not in keymap>')

    def test_real_ctrl_goes_to_the_shell(self):
        for letter in 'cdrzaekuwl':
            with self.subTest(letter=letter):
                self.assertEqual(self.binding('Terminal', f'ctrl-super-{letter}'),
                                 ['terminal::SendKeystroke', f'ctrl-{letter}'])

    def test_real_ctrl_punctuation_goes_to_the_shell(self):
        for key in ('_', '\\', '[', 'space'):
            with self.subTest(key=key):
                self.assertEqual(self.binding('Terminal', f'ctrl-super-{key}'),
                                 ['terminal::SendKeystroke', f'ctrl-{key}'])

    def test_later_mac_bindings_keep_winning(self):
        # ⌘ ⌥ Z restores a hunk, except in an agent diff where it rejects the edit:
        # the agent-diff block must come after the git one, as in Mac Zed.
        contexts = list(generated_keymap())
        git, agent = 'Editor && !agent_diff && !AgentPanel', 'Editor && editor_agent_diff'
        self.assertEqual(self.binding(git, 'ctrl-alt-z'), 'git::Restore')
        self.assertEqual(self.binding(agent, 'ctrl-alt-z'), 'agent::Reject')
        self.assertLess(contexts.index(git), contexts.index(agent))

    def test_cmd_in_the_terminal_works_like_gnome_terminal(self):
        self.assertEqual(self.binding('Terminal', 'ctrl-c'), 'terminal::Copy')
        self.assertEqual(self.binding('Terminal', 'ctrl-v'), 'terminal::Paste')
        self.assertEqual(self.binding('Terminal', 'ctrl-k'), 'terminal::Clear')
        self.assertEqual(self.binding('Terminal', 'ctrl-t'), 'workspace::NewTerminal')
        self.assertEqual(self.binding('Terminal', 'ctrl-w'), ['pane::CloseActiveItem', {'close_pinned': False}])
        self.assertEqual(self.binding('Terminal', 'ctrl-q'), 'zed::Quit')
        self.assertEqual(self.binding('Terminal', 'ctrl-1'), ['pane::ActivateItem', 0])
        self.assertEqual(self.binding('Terminal', 'ctrl-backspace'), ['terminal::SendKeystroke', 'ctrl-u'])

    def test_editor_uses_mac_shortcuts(self):
        self.assertEqual(self.binding('Editor && mode == full', 'ctrl-g'), 'search::SelectNextMatch')
        self.assertEqual(self.binding('Editor', 'ctrl-backspace'), 'editor::DeleteToBeginningOfLine')
        self.assertEqual(self.binding('Workspace', 'ctrl-super-`'), 'terminal_panel::Toggle')
        self.assertEqual(self.binding('Pane', 'ctrl-tab'), 'pane::ActivateNextItem')

    def test_no_binding_needs_a_key_gnome_takes(self):
        for context, bindings in generated_keymap().items():
            for keys in bindings:
                for stroke in keys.split(' '):
                    modifiers, _ = parse_zed_keystroke(stroke)
                    with self.subTest(context=context, keys=keys):
                        self.assertFalse('super' in modifiers and 'ctrl' not in modifiers)


if __name__ == '__main__':
    _ = unittest.main()
