import Gio from 'gi://Gio';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

import {PodiumClient, type PodiumClientCallbacks} from './dbus.js';
import {PodiumIndicator} from './indicator.js';
import {QuickSwitcher} from './quickSwitcher.js';
import {SceneState} from './types.js';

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
                this._handleSceneStatusChanged(sceneId, newStatus);
            },
            onActiveSceneChanged: (sceneId: string, sceneName: string) => {
                this._indicator?.updateActiveScene(sceneId, sceneName);
            },
            onPrepareWorkspace: (sceneId: string, sceneName: string, workspaceIndex: number) => {
                this._handlePrepareWorkspace(sceneId, sceneName, workspaceIndex);
            },
            onConnectionChanged: (connected: boolean) => {
                this._indicator?.setConnected(connected);
                if (connected) {
                    this._recoverWorkspaceMap();
                    this._pushMonitorLayout();
                    this._client!.getActiveScene((activeId, activeName) => {
                        if (activeId) {
                            this._indicator?.updateActiveScene(activeId, activeName);
                        }
                    });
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

    private _handlePrepareWorkspace(sceneId: string, sceneName: string, workspaceIndex: number): void {
        if (!sceneId) return;

        const wm = global.workspace_manager;

        // 1. If a specific workspace index is requested (pinned), use it
        if (workspaceIndex >= 0) {
            // Ensure workspace exists
            while (wm.get_n_workspaces() <= workspaceIndex) {
                wm.append_new_workspace(false, global.get_current_time());
            }
            this._workspaceMap.set(sceneId, workspaceIndex);
            this._setWorkspaceName(workspaceIndex, sceneName);
            wm.get_workspace_by_index(workspaceIndex)?.activate(global.get_current_time());
            return;
        }

        // 2. Check existing map
        if (this._workspaceMap.has(sceneId)) {
            const idx = this._workspaceMap.get(sceneId)!;
            if (idx < wm.get_n_workspaces()) {
                wm.get_workspace_by_index(idx)?.activate(global.get_current_time());
                return;
            }
            this._workspaceMap.delete(sceneId);
        }

        // 3. Try to find an existing workspace named after this scene
        const names = this._getWorkspaceNames();
        for (let i = 0; i < names.length; i++) {
            if (names[i] === sceneName && i < wm.get_n_workspaces()) {
                this._workspaceMap.set(sceneId, i);
                wm.get_workspace_by_index(i)?.activate(global.get_current_time());
                return;
            }
        }

        // 4. Find an empty (unnamed) workspace to reuse
        for (let i = 0; i < wm.get_n_workspaces(); i++) {
            if (!names[i] && !this._isWorkspaceMapped(i)) {
                this._workspaceMap.set(sceneId, i);
                this._setWorkspaceName(i, sceneName);
                wm.get_workspace_by_index(i)?.activate(global.get_current_time());
                return;
            }
        }

        // 5. Create new workspace as last resort
        wm.append_new_workspace(false, global.get_current_time());
        const newIdx = wm.get_n_workspaces() - 1;
        this._workspaceMap.set(sceneId, newIdx);
        this._setWorkspaceName(newIdx, sceneName);
        wm.get_workspace_by_index(newIdx)?.activate(global.get_current_time());
    }

    private _handleSceneStatusChanged(sceneId: string, newStatus: string): void {
        if (newStatus !== SceneState.STOPPED && newStatus !== SceneState.ERROR) return;
        if (!this._workspaceMap.has(sceneId)) return;

        const idx = this._workspaceMap.get(sceneId)!;
        this._workspaceMap.delete(sceneId);

        // Clear the workspace name
        this._setWorkspaceName(idx, '');

        // Remove the workspace if it's empty (no windows)
        const wm = global.workspace_manager;
        if (idx < wm.get_n_workspaces()) {
            const ws = wm.get_workspace_by_index(idx);
            if (ws && ws.n_windows === 0 && wm.get_n_workspaces() > 1) {
                wm.remove_workspace(ws, global.get_current_time());
            }
        }
    }

    private _recoverWorkspaceMap(): void {
        this._workspaceMap.clear();

        // Scan workspace names and rebuild map by querying scenes
        // This is a best-effort recovery: we match workspace names against scene names
        this._client!.getPlays((plays) => {
            const allSceneNames = new Map<string, string>(); // name → sceneId
            let pending = plays.length;
            if (pending === 0) return;

            for (const play of plays) {
                this._client!.getScenesForPlay(play.id, (scenes) => {
                    for (const scene of scenes) {
                        if (scene.state === SceneState.RUNNING) {
                            allSceneNames.set(scene.name, scene.id);
                        }
                    }
                    pending--;
                    if (pending === 0) {
                        // All scenes loaded, match against workspace names
                        const names = this._getWorkspaceNames();
                        for (let i = 0; i < names.length; i++) {
                            const sceneId = allSceneNames.get(names[i]);
                            if (sceneId) {
                                this._workspaceMap.set(sceneId, i);
                            }
                        }
                    }
                });
            }
        });
    }

    private _pushMonitorLayout(): void {
        if (!this._client) return;

        try {
            const monitors = Main.layoutManager.monitors;
            const layout = monitors.map((m: {index: number; width: number; height: number; x: number; y: number}, i: number) => ({
                index: m.index ?? i,
                name: `Monitor ${m.index ?? i}`,
                width: m.width,
                height: m.height,
                x: m.x,
                y: m.y,
            }));
            this._client.pushMonitorLayout(layout);
        } catch (e) {
            log(`[Podium] Failed to push monitor layout: ${e}`);
        }
    }

    private _getActiveWindows(): Meta.Window[] {
        const wm = global.workspace_manager;
        const windows: Meta.Window[] = [];
        for (let i = 0; i < wm.get_n_workspaces(); i++) {
            const ws = wm.get_workspace_by_index(i);
            if (ws) {
                windows.push(...ws.list_windows());
            }
        }
        return windows;
    }

    private _moveWindowToMonitor(window: Meta.Window, monitorIndex: number): void {
        const monitors = Main.layoutManager.monitors;
        if (monitorIndex < 0 || monitorIndex >= monitors.length) return;

        const targetMonitor = monitors[monitorIndex];
        const rect = window.get_frame_rect();

        // Calculate position relative to target monitor
        const newX = targetMonitor.x + Math.min(rect.width, targetMonitor.width) / 4;
        const newY = targetMonitor.y + Math.min(rect.height, targetMonitor.height) / 4;
        window.move_frame(false, newX, newY);
    }

    private _isWorkspaceMapped(index: number): boolean {
        for (const idx of this._workspaceMap.values()) {
            if (idx === index) return true;
        }
        return false;
    }

    private _getWorkspaceNames(): string[] {
        try {
            const wmPrefs = new Gio.Settings({
                schema: 'org.gnome.desktop.wm.preferences',
            });
            return wmPrefs.get_strv('workspace-names');
        } catch (e) {
            log(`[Podium] Failed to get workspace names: ${e}`);
            return [];
        }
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
