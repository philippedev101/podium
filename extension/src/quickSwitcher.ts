import Clutter from 'gi://Clutter';
import GObject from 'gi://GObject';
import St from 'gi://St';
import * as ModalDialog from 'resource:///org/gnome/shell/ui/modalDialog.js';

import {type PodiumClient} from './dbus.js';
import {type Scene, SceneState} from './types.js';

interface SceneEntry {
    scene: Scene;
    playName: string;
}

export const QuickSwitcher = GObject.registerClass(
class QuickSwitcher extends ModalDialog.ModalDialog {
    private _client: PodiumClient;
    private _entry!: St.Entry;
    private _list!: St.BoxLayout;
    private _entries: SceneEntry[] = [];
    private _filteredEntries: SceneEntry[] = [];
    private _selectedIndex = 0;
    private _items: St.Button[] = [];

    constructor(client: PodiumClient) {
        super({styleClass: 'podium-quick-switcher'});
        this._client = client;

        this.setButtons([]);

        const content = new St.BoxLayout({
            vertical: true,
            styleClass: 'podium-quick-switcher-content',
        });

        this._entry = new St.Entry({
            styleClass: 'podium-search-entry',
            hintText: 'Type to search scenes\u2026',
            canFocus: true,
        });
        this._entry.get_clutter_text().connect('text-changed', () => this._onSearchChanged());
        content.add_child(this._entry);

        const scrollView = new St.ScrollView({
            styleClass: 'podium-scene-list',
            overlayScrollbars: true,
        });

        this._list = new St.BoxLayout({
            vertical: true,
            styleClass: 'podium-scene-list-inner',
        });
        scrollView.set_child(this._list);
        content.add_child(scrollView);

        this.contentLayout.add_child(content);
    }

    open(): boolean {
        // Show loading state
        this._list.destroy_all_children();
        this._items = [];
        const loadingLabel = new St.Label({
            text: 'Loading\u2026',
            styleClass: 'podium-scene-name',
        });
        this._list.add_child(loadingLabel);

        const result = super.open();
        this._entry.grab_key_focus();

        // Load scenes asynchronously
        this._loadScenes(() => {
            this._filterAndDisplay('');
        });

        return result;
    }

    vfunc_key_press_event(event: Clutter.Event): boolean {
        const symbol = event.get_key_symbol();

        if (symbol === Clutter.KEY_Escape) {
            this.close();
            return Clutter.EVENT_STOP;
        }

        if (symbol === Clutter.KEY_Return || symbol === Clutter.KEY_KP_Enter) {
            this._activateSelected();
            return Clutter.EVENT_STOP;
        }

        if (symbol === Clutter.KEY_Up) {
            this._moveSelection(-1);
            return Clutter.EVENT_STOP;
        }

        if (symbol === Clutter.KEY_Down) {
            this._moveSelection(1);
            return Clutter.EVENT_STOP;
        }

        return Clutter.EVENT_PROPAGATE;
    }

    private _loadScenes(callback: () => void): void {
        this._entries = [];
        this._client.getPlays((plays) => {
            let pending = plays.length;
            if (pending === 0) {
                callback();
                return;
            }
            for (const play of plays) {
                this._client.getScenesForPlay(play.id, (scenes) => {
                    for (const scene of scenes) {
                        this._entries.push({scene, playName: play.name});
                    }
                    pending--;
                    if (pending === 0) callback();
                });
            }
        });
    }

    private _onSearchChanged(): void {
        const text = this._entry.get_text();
        this._filterAndDisplay(text);
    }

    private _filterAndDisplay(query: string): void {
        const q = query.toLowerCase();

        this._filteredEntries = q
            ? this._entries.filter(e =>
                e.scene.name.toLowerCase().includes(q) ||
                e.playName.toLowerCase().includes(q))
            : [...this._entries];

        this._selectedIndex = 0;
        this._rebuildList();
    }

    private _rebuildList(): void {
        this._list.destroy_all_children();
        this._items = [];

        for (let i = 0; i < this._filteredEntries.length; i++) {
            const entry = this._filteredEntries[i];
            const item = this._createItem(entry, i);
            this._list.add_child(item);
            this._items.push(item);
        }

        this._updateSelection();
    }

    private _createItem(entry: SceneEntry, index: number): St.Button {
        const {scene, playName} = entry;

        const box = new St.BoxLayout({styleClass: 'podium-scene-item'});

        // State indicator
        const stateLabel = new St.Label({
            text: this._stateIcon(scene.state),
            styleClass: `podium-scene-state podium-state-${scene.state}`,
            yAlign: 2, // Clutter.ActorAlign.CENTER
        });
        box.add_child(stateLabel);

        // Scene name
        const nameLabel = new St.Label({
            text: scene.name,
            styleClass: 'podium-scene-name',
            xExpand: true,
            yAlign: 2,
        });
        box.add_child(nameLabel);

        // Play name (secondary)
        const playLabel = new St.Label({
            text: playName,
            styleClass: 'podium-scene-play',
            yAlign: 2,
        });
        box.add_child(playLabel);

        const isTransitional = scene.state === SceneState.STARTING ||
            scene.state === SceneState.STOPPING ||
            scene.state === SceneState.UPDATING;

        const button = new St.Button({
            child: box,
            styleClass: 'podium-scene-button',
            canFocus: false,
            xExpand: true,
            reactive: !isTransitional,
        });

        if (isTransitional) {
            button.add_style_class_name('podium-scene-transitional');
        }

        button.connect('clicked', () => {
            if (isTransitional) return;
            this._selectedIndex = index;
            this._activateSelected();
        });

        return button;
    }

    private _stateIcon(state: SceneState): string {
        switch (state) {
            case SceneState.RUNNING: return '\u25CF'; // ●
            case SceneState.STARTING:
            case SceneState.STOPPING:
            case SceneState.UPDATING: return '\u25D4'; // ◔
            case SceneState.ERROR: return '\u25CF'; // ●
            default: return '\u25CB'; // ○
        }
    }

    private _moveSelection(delta: number): void {
        if (this._filteredEntries.length === 0) return;

        this._selectedIndex = Math.max(
            0,
            Math.min(this._filteredEntries.length - 1, this._selectedIndex + delta),
        );
        this._updateSelection();
    }

    private _updateSelection(): void {
        for (let i = 0; i < this._items.length; i++) {
            if (i === this._selectedIndex) {
                this._items[i].add_style_pseudo_class('selected');
            } else {
                this._items[i].remove_style_pseudo_class('selected');
            }
        }
    }

    private _activateSelected(): void {
        const entry = this._filteredEntries[this._selectedIndex];
        if (!entry) return;

        const scene = entry.scene;

        // Don't activate scenes in transitional states
        if (scene.state === SceneState.STARTING ||
            scene.state === SceneState.STOPPING ||
            scene.state === SceneState.UPDATING) {
            return;
        }

        switch (scene.state) {
            case SceneState.STOPPED:
            case SceneState.ERROR:
                this._client.launchScene(scene.id);
                break;
            case SceneState.RUNNING:
                this._client.switchToScene(scene.id);
                break;
        }

        this.close();
    }
});
