// keyd 2.5.0's GNOME extension (/usr/share/keyd/gnome-extension-45), patched:
//  - declares GNOME 47-51 as well, so Debian 13 (GNOME 48) and Ubuntu 26.04
//    and 26.10 (GNOME 50, 51) load it
//  - disconnects its signal handlers on disable; the original never did, so
//    every lock/unlock added duplicates
//  - system-modal no longer calls global.stage.get_title(), gone in GNOME 47+
//  - stops only the mapper it started, instead of pkill -f, which also hit any
//    process mentioning keyd-application-mapper and could race a quick re-enable
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import Gio from 'gi://Gio';
import { Extension } from 'resource:///org/gnome/shell/extensions/extension.js';

let file = Gio.File.new_for_path(makePipe());
let pipe = file.append_to_async(0, 0, null, on_pipe_open);

function makePipe() {
	let runtime_dir = GLib.getenv('XDG_RUNTIME_DIR');
	if (!runtime_dir)
		runtime_dir = '/run/user/'+new TextDecoder().decode(
			GLib.spawn_command_line_sync('id -u')[1]
		).trim();

	let path = runtime_dir + '/keyd.fifo';
	GLib.spawn_command_line_sync('mkfifo ' + path);

	return path;
}

function send(msg) {
	if (!pipe)
		return;

	try {
		pipe.write(msg, null);
	} catch {
		log('pipe closed, reopening...');
		pipe = null;
		file.append_to_async(0, 0, null, on_pipe_open);
	}
}

function on_pipe_open(file, res) {
	log('pipe opened');
	pipe = file.append_to_finish(res);
}

export default class KeydExtension extends Extension {
	enable() {
		Shell.WindowTracker.get_default().connectObject('notify::focus-app', () => {
			const win = global.display.focus_window;
			const cls = win ? win.get_wm_class() : 'root';
			const title = win ? win.get_title() : '';

			send(`${cls}	${title}\n`);
		}, this);

		Main.layoutManager.connectObject(
			'system-modal-opened', () => {
				send('system-modal	\n');
			},
			this
		);

		// In the foreground (no -d), so disable() can stop exactly this process.
		// The mapper's own lock stops a second copy if one is already running.
		const launcher = new Gio.SubprocessLauncher({flags: Gio.SubprocessFlags.STDERR_MERGE});
		launcher.set_stdout_file_path(GLib.get_home_dir() + '/.config/keyd/app.log');
		launcher.setenv('PYTHONUNBUFFERED', '1', true);
		try {
			this._mapper = launcher.spawnv(['keyd-application-mapper']);
			this._mapper.wait_async(null, () => {});
		} catch (e) {
			logError(e, 'keyd: could not start keyd-application-mapper');
		}
	}

	disable() {
		Shell.WindowTracker.get_default().disconnectObject(this);
		Main.layoutManager.disconnectObject(this);
		if (this._mapper) {
			this._mapper.force_exit();
			this._mapper.wait(null); // reaped before a quick re-enable starts a new one
			this._mapper = null;
		}
	}
}
