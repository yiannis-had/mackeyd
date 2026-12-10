"""Tests for generate.py. Run in this folder:  python3 -m unittest

The keymap tests need default-macos.json and default-linux.json here (see the
README) and are skipped without them.
"""
import unittest
from functools import cache

from generate import (
    LINUX_KEYMAPS,
    MAC_KEYMAPS,
    UNBIND,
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

    def test_overloaded_modifier_key_maps_to_its_hold_layer(self):
        keyd = Keyd('[main]\nleftalt = overload(cmd, f10)\n\n[cmd:C]\n')
        self.assertEqual(keyd.layer_of('leftalt'), 'cmd')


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
    'cmd-left': 'ctrl-left',
    'cmd-shift-left': 'ctrl-shift-left',
    'cmd-up': 'ctrl-home',
    'cmd-backspace': 'ctrl-backspace',
    'cmd-alt-backspace': 'ctrl-alt-backspace',
    'alt-cmd-left': 'ctrl-shift-tab',
    'cmd-}': 'ctrl-tab',
    'alt-cmd-up': 'ctrl-shift-up',
    'alt-cmd-t': 'ctrl-alt-shift-t',
    'cmd-q': 'ctrl-q',
    'ctrl-cmd-f': 'f11',
    # ⌥ + Tab (GNOME owns Alt + Tab), ⌃ + ⌥ arrows, ⌃ + ⌘ arrows (keys of their own)
    'alt-tab': 'alt-l',
    'ctrl-alt-left': 'ctrl-super-alt-left',
    'ctrl-cmd-up': 'ctrl-super-alt-pageup',
    # ⌘ + H / ⌘ + ⇧ + H are plain shortcuts, ⌃ + ⇧ arrows reach Zed, ⌥ + Space / ⌥ + ` type a space / backtick
    'cmd-h': 'ctrl-h',
    'cmd-shift-h': 'ctrl-shift-h',
    'ctrl-shift-right': 'ctrl-super-shift-right',
    'ctrl-shift-up': 'ctrl-super-shift-up',
    'alt-space': 'space',
    'alt-`': '`',
}
NEVER_REACH_ZED: list[str] = [
    'cmd-m',           # minimize (GNOME)
    'alt-f4',          # GNOME's close window
    'cmd-tab',         # app switcher
    'ctrl-left',       # previous workspace (GNOME)
    'ctrl-up',         # Activities overview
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
    mac = load_keymap(MAC_KEYMAPS)
    linux = load_keymap(LINUX_KEYMAPS, normalize_keys=True)
    return build_keymap(REPO_KEYD, mac, linux)[0]


def generated_notes() -> list[str]:
    mac = load_keymap(MAC_KEYMAPS)
    linux = load_keymap(LINUX_KEYMAPS, normalize_keys=True)
    return build_keymap(REPO_KEYD, mac, linux)[2]


@unittest.skipUnless(MAC_KEYMAPS[0].exists() and LINUX_KEYMAPS[0].exists(), "Zed's default keymaps not downloaded")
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

    def test_unbound_cmd_keys_do_nothing_in_the_terminal(self):
        # ⌘ Z, ⌘ \\, ⌘ U, ⌘ E would otherwise send ^Z, ^\\, ^U, ^E to the shell
        for keys in ('ctrl-z', 'ctrl-\\', 'ctrl-u', 'ctrl-e'):
            with self.subTest(keys=keys):
                self.assertEqual(self.binding('Terminal', keys), ['terminal::SendText', ''])
        # ... but keys the workspace uses still reach it
        for keys in ('ctrl-s', 'ctrl-p', 'ctrl-j'):
            with self.subTest(keys=keys):
                self.assertNotEqual(self.binding('Terminal', keys), ['terminal::SendText', ''])

    def test_shallower_mac_binding_beats_deeper_linux_one(self):
        self.assertEqual(self.binding('Terminal', 'ctrl-shift-f'), 'pane::DeploySearch')
        self.assertEqual(self.binding('Editor && (showing_code_actions || showing_completions)', 'ctrl-p'),
                         'file_finder::Toggle')

    def test_shortcut_with_more_modifiers_doesnt_hide_one_with_fewer(self):
        # ⌃ ⌥ ⌘ W (Pane) and ⌃ ⌥ W (Workspace) both arrive as ctrl-super-alt-w
        self.assertEqual(self.binding('Workspace', 'ctrl-super-alt-w'), 'workspace::CloseActiveDock')
        self.assertEqual(self.binding('Pane', 'ctrl-super-alt-w'), '<not in keymap>')
        self.assertEqual(self.binding('AcpThread > Editor', 'ctrl-super-e'), '<not in keymap>')
        self.assertEqual(self.binding('', 'ctrl-super-l'), '<not in keymap>')

    def test_ctrl_cmd_arrows_are_distinct(self):
        self.assertEqual(self.binding('Editor', 'ctrl-super-alt-pageup'), 'editor::SelectPreviousSyntaxNode')
        self.assertEqual(self.binding('Editor', 'ctrl-super-alt-pagedown'), 'editor::SelectNextSyntaxNode')
        # ... and ⌃ + ⌥ arrows keep Mac Zed's subword movement
        self.assertEqual(self.binding('Editor', 'ctrl-super-alt-left'), 'editor::MoveToPreviousSubwordStart')

    def test_no_unexpected_collisions(self):
        unexpected = [n for n in generated_notes() if 'dropped' not in n and 'cmd-home' not in n and 'cmd-end' not in n]
        self.assertEqual(unexpected, [])

    def test_editor_uses_mac_shortcuts(self):
        self.assertEqual(self.binding('Editor && mode == full', 'ctrl-g'), 'search::SelectNextMatch')
        self.assertEqual(self.binding('Editor', 'ctrl-backspace'), 'editor::DeleteToBeginningOfLine')
        self.assertEqual(self.binding('Workspace', 'ctrl-super-`'), 'terminal_panel::Toggle')
        self.assertEqual(self.binding('Pane', 'ctrl-tab'), 'pane::ActivateNextItem')

    def test_linux_only_keys_are_off(self):
        # ⌥ T would rerun a task (and in the terminal is readline's transpose-words)
        self.assertIsNone(self.binding('Workspace', 'alt-t'))
        self.assertIsNone(self.binding('Terminal', 'alt-t'))
        self.assertIsNone(self.binding('Pane', 'alt-1'))
        self.assertEqual(self.binding('Terminal', 'ctrl-shift-w'), 'workspace::CloseWindow')
        self.assertEqual(self.binding('Terminal', 'ctrl-enter'), ['terminal::SendText', ''])

    def test_agent_tool_call_keys_win_in_its_editor(self):
        self.assertEqual(self.binding('AcpThread > Editor', 'ctrl-y'), 'agent::AllowOnce')

    def test_cmd_g_cant_fall_back_to_go_to_line(self):
        # With no search, ⌘ G's next match does nothing and Zed would try Linux's Ctrl+G.
        self.assertEqual(UNBIND['Editor && mode == full'].get('ctrl-g'), 'go_to_line::Toggle')
        self.assertEqual(self.binding('Editor && mode == full', 'ctrl-super-g'), 'go_to_line::Toggle')

    def test_linux_copies_of_ctrl_shortcuts_dont_hide_cmd_ones(self):
        # Linux binds Mac's ⌃ shortcut to Ctrl, which arrives here from ⌘. Mac's ⌃ version
        # still works (Ctrl+Super); the Linux one goes, so the Mac ⌘ shortcut wins.
        self.assertEqual(UNBIND['AcpThread'].get('ctrl--'), 'pane::GoBack')
        self.assertEqual(UNBIND['Diagnostics'].get('ctrl-r'), 'diagnostics::ToggleDiagnosticsRefresh')
        self.assertEqual(self.binding('Diagnostics', 'ctrl-super-r'), 'diagnostics::ToggleDiagnosticsRefresh')

    def test_cmd_alt_l_and_cmd_shift_j_win_in_search_and_agent(self):
        self.assertEqual(self.binding('BufferSearchBar > Editor', 'ctrl-alt-l'), 'search::ToggleSelection')
        self.assertEqual(self.binding('AcpThread > Editor', 'ctrl-alt-l'), 'agent::ManageSkills')
        self.assertEqual(self.binding('ProjectSearchView > Editor', 'ctrl-shift-j'), 'project_search::ToggleFilters')
        # ... but not in a plain editor, where ⌘ ⌥ L searches in the selection.
        self.assertEqual(self.binding('Pane > Editor', 'ctrl-alt-l'), '<not in keymap>')

    def test_overrides_keymaps_are_read(self):
        finder = 'TextFinder || (TextFinder > Picker > Editor) || (TextFinder > Picker > menu)'
        self.assertEqual(self.binding(finder, 'ctrl-alt-['), 'text_finder::Fold')

    def test_arrows_move_between_menu_bar_menus(self):
        contexts = list(generated_keymap())
        self.assertEqual(self.binding('ApplicationMenu > menu', 'right'), 'app_menu::ActivateMenuRight')
        self.assertEqual(self.binding('ApplicationMenu > menu > menu', 'left'), 'menu::SelectParent')
        self.assertLess(contexts.index('ApplicationMenu > menu'), contexts.index('ApplicationMenu > menu > menu'))

    def test_no_binding_needs_a_key_gnome_takes(self):
        for context, bindings in generated_keymap().items():
            for keys in bindings:
                for stroke in keys.split(' '):
                    modifiers, _ = parse_zed_keystroke(stroke)
                    with self.subTest(context=context, keys=keys):
                        self.assertFalse('super' in modifiers and 'ctrl' not in modifiers)


if __name__ == '__main__':
    _ = unittest.main()
