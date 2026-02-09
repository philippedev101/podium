import Gio from 'gi://Gio';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

import {PodiumClient, type PodiumClientCallbacks} from './dbus.js';
import {PodiumIndicator} from './indicator.js';
import {QuickSwitcher} from './quickSwitcher.js';

export default class Podium extends Extension {
    private _indicator?: InstanceType<typeof PodiumIndicator>;
    private _client?: PodiumClient;
    private _settings?: Gio.Settings;
    private _quickSwitcher?: InstanceType<typeof QuickSwitcher>;
    private _workspaceMap = new Map<string, number>();

    enable() {
        this._settings = this.getSettings();

        const callbacks: PodiumClientCallbacks = {
            onPlaysChanged: () => {
                this._indicator?.refresh();
            },
            onScenesChanged: () => {
                this._indicator?.refresh();
            },
            onSceneStatusChanged: (sceneId: string, newStatus: string, message: string) => {
                this._indicator?.updateSceneStatus(sceneId, newStatus, message);
            },
            onActiveSceneChanged: (sceneId: string, sceneName: string) => {
                this._indicator?.updateActiveScene(sceneId, sceneName);
                this._handleWorkspaceSwitch(sceneId, sceneName);
            },
            onConnectionChanged: (connected: boolean) => {
                this._indicator?.setConnected(connected);
                if (connected) {
                    // Sync active scene on reconnect
                    const [activeId, activeName] = this._client!.getActiveScene();
                    if (activeId) {
                        this._indicator?.updateActiveScene(activeId, activeName);
                    }
                }
            },
        };

        this._client = new PodiumClient(callbacks);
        this._indicator = new PodiumIndicator(this._client);
        Main.panel.addToStatusArea(this.uuid, this._indicator);
        this._indicator.setConnected(false);
        this._client.connect();

        Main.wm.addKeybinding(
            'quick-switcher-shortcut',
            this._settings,
            Meta.KeyBindingFlags.NONE,
            Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW,
            () => this._openQuickSwitcher(),
        );
    }

    disable() {
        Main.wm.removeKeybinding('quick-switcher-shortcut');

        this._quickSwitcher?.close();
        this._quickSwitcher = undefined;

        this._indicator?.destroy();
        this._indicator = undefined;

        this._client?.destroy();
        this._client = undefined;

        this._settings = undefined;
        this._workspaceMap.clear();
    }

    private _openQuickSwitcher(): void {
        if (!this._client?.connected) return;

        this._quickSwitcher = new QuickSwitcher(this._client);
        this._quickSwitcher.connect('closed', () => {
            this._quickSwitcher = undefined;
        });
        this._quickSwitcher.open();
    }

    private _handleWorkspaceSwitch(sceneId: string, sceneName: string): void {
        if (!sceneId) {
            return;
        }

        const workspaceManager = global.workspace_manager;

        // Check if we already track a workspace for this scene
        if (this._workspaceMap.has(sceneId)) {
            const idx = this._workspaceMap.get(sceneId)!;
            if (idx < workspaceManager.get_n_workspaces()) {
                const ws = workspaceManager.get_workspace_by_index(idx);
                ws?.activate(global.get_current_time());
                return;
            }
            // Tracked index is stale, fall through to create new
            this._workspaceMap.delete(sceneId);
        }

        // Find or create a workspace at the end
        const nWorkspaces = workspaceManager.get_n_workspaces();
        const newIdx = nWorkspaces; // append_new_workspace adds at end
        workspaceManager.append_new_workspace(false, global.get_current_time());

        // Name the workspace
        this._setWorkspaceName(newIdx, sceneName);

        this._workspaceMap.set(sceneId, newIdx);

        const ws = workspaceManager.get_workspace_by_index(newIdx);
        ws?.activate(global.get_current_time());
    }

    private _setWorkspaceName(index: number, name: string): void {
        try {
            const wmPrefs = new Gio.Settings({
                schema: 'org.gnome.desktop.wm.preferences',
            });
            const names = wmPrefs.get_strv('workspace-names');

            // Extend array if needed
            while (names.length <= index) {
                names.push('');
            }
            names[index] = name;
            wmPrefs.set_strv('workspace-names', names);
        } catch (e) {
            log(`[Podium] Failed to set workspace name: ${e}`);
        }
    }
}
