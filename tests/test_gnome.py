"""Exercise settings using a private D-Bus session and temporary dconf database."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest


@unittest.skipUnless(shutil.which('dbus-run-session') and shutil.which('dconf') and shutil.which('gnome-shell'), 'GNOME tools required')
class GnomeIntegrationTests(unittest.TestCase):
    def test_apply_twice_and_restore_isolated_settings(self):
        with tempfile.TemporaryDirectory(prefix="dotfiles gnome user's ") as directory:
            home = Path(directory)
            environment = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'), XDG_DATA_HOME=str(home / '.local/share'), XDG_STATE_HOME=str(home / '.local/state'), XDG_CURRENT_DESKTOP='GNOME')
            script = textwrap.dedent('''
                import contextlib, io, json, shlex, sys
                from gi.repository import GLib
                sys.path.insert(0, sys.argv[1])
                from test_setup import setup
                actual_output = setup.output
                installed = [item['uuid'] for item in json.loads((setup.REPO / 'gnome/extensions.json').read_text())['extensions'] if item['enabled']]
                def output(*args):
                    if args == ('gnome-extensions', 'list'):
                        return '\\n'.join(installed)
                    return actual_output(*args)
                setup.output = output
                notebook = setup.HOME / 'Notebook'
                notebook.mkdir()
                config = {'components': ['gnome'], 'notebook_dir': str(notebook)}
                key = '/org/gnome/desktop/wm/preferences/num-workspaces'
                assert actual_output('dconf', 'read', key) == ''
                with contextlib.redirect_stdout(io.StringIO()):
                    setup.apply(config)
                    assert setup.gnome_plan(config) == []
                    assert actual_output('dconf', 'read', key) == '9'
                    value = actual_output('dconf', 'read', '/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom4/command')
                    command = GLib.Variant.parse(None, value, None, None).unpack()
                    assert shlex.split(command)[0] == str(setup.HOME / '.local/bin/rofi-powermenu')
                    setup.restore(next((setup.STATE / 'backups').iterdir()))
                assert actual_output('dconf', 'read', key) == ''
            ''')
            result = subprocess.run(['dbus-run-session', '--', sys.executable, '-c', script, str(Path(__file__).parent)], env=environment, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_gnome_42_skips_forge_and_keeps_enabled_extensions(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            environment = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'), XDG_DATA_HOME=str(home / '.local/share'), XDG_STATE_HOME=str(home / '.local/state'), XDG_CURRENT_DESKTOP='GNOME')
            script = textwrap.dedent('''
                import ast, sys
                sys.path.insert(0, sys.argv[1])
                from test_setup import setup
                key = '/org/gnome/shell/enabled-extensions'
                setup.run('dconf', 'write', key, "['local@example']")
                actual_output = setup.output
                answers = {('gnome-shell', '--version'): 'GNOME Shell 42.9', ('gnome-extensions', 'list'): 'local@example\\nno-overview@fthx'}
                setup.output = lambda *args: answers.get(args) or actual_output(*args)
                plan = dict(setup.gnome_plan({'components': ['gnome']}))
                assert ast.literal_eval(plan[key]) == ['local@example', 'no-overview@fthx'], plan[key]
                assert '/org/gnome/desktop/wm/keybindings/switch-to-workspace-left' in plan
                assert not [path for path in plan if '/forge/' in path]
            ''')
            result = subprocess.run(['dbus-run-session', '--', sys.executable, '-c', script, str(Path(__file__).parent)], env=environment, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_capture_skips_device_lists_and_window_titles(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            environment = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'), XDG_DATA_HOME=str(home / '.local/share'), XDG_STATE_HOME=str(home / '.local/state'))
            script = textwrap.dedent('''
                import sys
                sys.path.insert(0, sys.argv[1])
                from test_setup import setup
                base = '/org/gnome/shell/'
                for key, value in {
                    'enabled-extensions': "['absent@example']",
                    'command-history': "['private']",
                    'extensions/forge/tiling-mode-enabled': 'true',
                    'extensions/Bluetooth-Battery-Meter/device-list': "['private']",
                    'extensions/smart-auto-move/saved-windows': "'private'",
                }.items():
                    setup.run('dconf', 'write', base + key, value)
                actual_output = setup.output
                setup.output = lambda *args: '' if args == ('gnome-extensions', 'list') else actual_output(*args)
                setup.REPO = setup.HOME / 'repo'
                (setup.REPO / 'gnome').mkdir(parents=True)
                setup.gnome_capture()
                text = ''.join(path.read_text() for path in (setup.REPO / 'gnome').iterdir())
                assert 'tiling-mode-enabled=true' in text
                assert 'enabled-extensions=[]' in text
                assert 'private' not in text, text
            ''')
            result = subprocess.run(['dbus-run-session', '--', sys.executable, '-c', script, str(Path(__file__).parent)], env=environment, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
