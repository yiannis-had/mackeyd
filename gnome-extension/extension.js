// keyd 2.5.0's GNOME extension (/usr/share/keyd/gnome-extension-45), patched:
//  - declares GNOME 47-51 as well, so Debian 13 (GNOME 48) and Ubuntu 26.04
//    and 26.10 (GNOME 50, 51) load it
//  - disconnects its signal handlers on disable; the original never did, so
//    every lock/unlock added duplicates
//  - system-modal no longer calls global.stage.get_title(), gone in GNOME 47+
//  - stops only the mapper it started, instead of pkill -f, which also hit any
//    process mentioning keyd-application-mapper and could race a quick re-enable
//  - reports the focused window when the pipe opens and when a system modal
//    (screenshot UI, polkit dialog) closes; before, the app's rules stayed
//    off until the next app switch
//  - shows a notification if the mapper exits on its own (per-app rules have
//    stopped), instead of failing silently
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

function focusMessage() {
	const win = global.display.focus_window;
	return win ? `${win.get_wm_class()}	${win.get_title()}\n` : 'root	\n';
}

function on_pipe_open(file, res) {
	log('pipe opened');
	pipe = file.append_to_finish(res);
	send(focusMessage());
}

export default class KeydExtension extends Extension {
	enable() {
		Shell.WindowTracker.get_default().connectObject('notify::focus-app', () => {
			send(focusMessage());
		}, this);

		// A system modal resets the rules; when the last modal closes, focus
		// returns to the same app without a focus-app change, so resend it.
		this._inModal = false;
		Main.layoutManager.connectObject(
			'system-modal-opened', () => {
				this._inModal = true;
				send('system-modal	\n');
			},
			this
		);
		global.stage.connectObject('notify::key-focus', () => {
			if (this._inModal && Main.modalCount === 0) {
				this._inModal = false;
				send(focusMessage());
			}
		}, this);

		// In the foreground (no -d), so disable() can stop exactly this process.
		// The mapper's own lock stops a second copy if one is already running.
		const launcher = new Gio.SubprocessLauncher({flags: Gio.SubprocessFlags.STDERR_MERGE});
		launcher.set_stdout_file_path(GLib.get_home_dir() + '/.config/keyd/app.log');
		launcher.setenv('PYTHONUNBUFFERED', '1', true);
		try {
			const proc = this._mapper = launcher.spawnv(['keyd-application-mapper']);
			proc.wait_async(null, (p, res) => {
				try {
					p.wait_finish(res);
				} catch {}
				if (this._mapper !== p)
					return; // stopped by disable()
				this._mapper = null;
				const how = p.get_if_signaled()
					? `killed by signal ${p.get_term_sig()}`
					: `exited with status ${p.get_exit_status()}`;
				console.warn(`keyd: keyd-application-mapper ${how}`);
				Main.notify('keyd: per-app key rules stopped',
					`keyd-application-mapper ${how}. See ~/.config/keyd/app.log, then log out and back in.`);
			});
		} catch (e) {
			logError(e, 'keyd: could not start keyd-application-mapper');
			Main.notify('keyd: per-app key rules are off',
				`Could not start keyd-application-mapper: ${e.message}`);
		}
	}

	disable() {
		Shell.WindowTracker.get_default().disconnectObject(this);
		Main.layoutManager.disconnectObject(this);
		global.stage.disconnectObject(this);
		if (this._mapper) {
			this._mapper.force_exit();
			this._mapper.wait(null); // reaped before a quick re-enable starts a new one
			this._mapper = null;
		}
	}
}
