import Adw from 'gi://Adw';
import Gtk from 'gi://Gtk';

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
        const shortcutLabel = new Gtk.ShortcutLabel({
            accelerator: shortcuts.length > 0 ? shortcuts[0] : '',
            valign: Gtk.Align.CENTER,
        });
        row.add_suffix(shortcutLabel);
        row.set_activatable_widget(shortcutLabel);

        group.add(row);
    }
}
