import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk';
import Gdk from 'gi://Gdk';

import {ExtensionPreferences} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';

export default class PodiumPrefs extends ExtensionPreferences {
    fillPreferencesWindow(window: Adw.PreferencesWindow): void {
        const settings = this.getSettings();

        const page = new Adw.PreferencesPage({
            title: 'General',
            iconName: 'preferences-system-symbolic',
        });
        window.add(page);

        const group = new Adw.PreferencesGroup({
            title: 'Keyboard Shortcuts',
            description: 'Configure keyboard shortcuts for Podium',
        });
        page.add(group);

        const row = new Adw.ActionRow({
            title: 'Quick Switcher',
            subtitle: 'Open the Scene Quick Switcher dialog',
        });

        const shortcuts = settings.get_strv('quick-switcher-shortcut');
        const currentAccel = shortcuts.length > 0 ? shortcuts[0] : '';

        const button = new Gtk.Button({
            label: this._accelLabel(currentAccel),
            valign: Gtk.Align.CENTER,
            cssClasses: ['flat'],
        });

        let controller: Gtk.EventControllerKey | null = null;

        button.connect('clicked', () => {
            button.set_label('Press a key combination\u2026');

            controller = new Gtk.EventControllerKey();
            controller.connect('key-pressed', (
                _ctrl: Gtk.EventControllerKey,
                keyval: number,
                _keycode: number,
                state: Gdk.ModifierType,
            ) => {
                const mask = state & Gtk.accelerator_get_default_mod_mask();

                // Escape cancels
                if (keyval === Gdk.KEY_Escape) {
                    const current = settings.get_strv('quick-switcher-shortcut');
                    const accel = current.length > 0 ? current[0] : '';
                    button.set_label(this._accelLabel(accel));
                    if (controller) button.remove_controller(controller);
                    controller = null;
                    return true;
                }

                // BackSpace/Delete clears the binding
                if (keyval === Gdk.KEY_BackSpace || keyval === Gdk.KEY_Delete) {
                    settings.set_strv('quick-switcher-shortcut', []);
                    button.set_label('Disabled');
                    if (controller) button.remove_controller(controller);
                    controller = null;
                    return true;
                }

                if (Gtk.accelerator_valid(keyval, mask)) {
                    const accel = Gtk.accelerator_name(keyval, mask);
                    if (accel) {
                        settings.set_strv('quick-switcher-shortcut', [accel]);
                        button.set_label(this._accelLabel(accel));
                    }
                    if (controller) button.remove_controller(controller);
                    controller = null;
                }

                return true;
            });

            button.add_controller(controller);
        });

        row.add_suffix(button);
        row.set_activatable_widget(button);

        group.add(row);
    }

    private _accelLabel(accel: string): string {
        if (!accel) return 'Disabled';
        const [, keyval, mods] = Gtk.accelerator_parse(accel);
        return Gtk.accelerator_get_label(keyval, mods ?? 0) || accel;
    }
}
