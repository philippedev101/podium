import GObject from 'gi://GObject';
import St from 'gi://St';
import Gio from 'gi://Gio';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

import {type PodiumClient} from './dbus.js';
import {type Scene, SceneState} from './types.js';

const STATE_ICONS: Record<string, string> = {
    [SceneState.RUNNING]: '\u25CF',   // ●
    [SceneState.STARTING]: '\u25D4',  // ◔
    [SceneState.STOPPING]: '\u25D4',  // ◔
    [SceneState.UPDATING]: '\u25D4',  // ◔
    [SceneState.ERROR]: '\u25CF',     // ●
    [SceneState.STOPPED]: '',
};

export const PodiumIndicator = GObject.registerClass(
class PodiumIndicator extends PanelMenu.Button {
    private _client: PodiumClient;
    private _icon!: St.Icon;
    private _label!: St.Label;
    private _activeSceneId = '';
    private _activeSceneName = '';

    constructor(client: PodiumClient) {
        super(0.0, 'Podium', false);
        this._client = client;

        const box = new St.BoxLayout({styleClass: 'panel-status-indicators-box'});

        this._icon = new St.Icon({
            iconName: 'system-run-symbolic',
            styleClass: 'system-status-icon',
        });
        box.add_child(this._icon);

        this._label = new St.Label({
            text: 'Podium',
            styleClass: 'podium-label',
            yAlign: 2, // Clutter.ActorAlign.CENTER
        });
        box.add_child(this._label);

        this.add_child(box);
        this.add_style_class_name('podium-indicator');
    }

    refresh(): void {
        (this.menu as PopupMenu.PopupMenu).removeAll();

        if (!this._client.connected) {
            this._addDisconnectedMenu();
            return;
        }

        // Active scene section
        if (this._activeSceneId) {
            const activeItem = new PopupMenu.PopupMenuItem(
                `\u25CF ${this._activeSceneName}`,
                {reactive: false},
            );
            (this.menu as PopupMenu.PopupMenu).addMenuItem(activeItem);

            const stopItem = new PopupMenu.PopupMenuItem('Stop Scene');
            stopItem.connect('activate', () => {
                this._client.stopScene(this._activeSceneId);
            });
            (this.menu as PopupMenu.PopupMenu).addMenuItem(stopItem);

            (this.menu as PopupMenu.PopupMenu).addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        }

        // Play/Scene hierarchy
        const plays = this._client.getPlays();
        for (const play of plays) {
            const subMenu = new PopupMenu.PopupSubMenuMenuItem(play.name);
            const scenes = this._client.getScenesForPlay(play.id);

            for (const scene of scenes) {
                const stateIndicator = STATE_ICONS[scene.state] ?? '';
                const label = stateIndicator ? `${scene.name}  ${stateIndicator}` : scene.name;
                const item = new PopupMenu.PopupMenuItem(label);

                // Style based on state
                if (scene.state === SceneState.RUNNING) {
                    item.add_style_class_name('podium-scene-running');
                } else if (scene.state === SceneState.ERROR) {
                    item.add_style_class_name('podium-scene-error');
                }

                // Disable items in transitional states
                if (scene.state === SceneState.STARTING ||
                    scene.state === SceneState.STOPPING ||
                    scene.state === SceneState.UPDATING) {
                    item.setSensitive(false);
                }

                item.connect('activate', () => this._onSceneActivated(scene));
                subMenu.menu.addMenuItem(item);
            }

            (this.menu as PopupMenu.PopupMenu).addMenuItem(subMenu);
        }

        // Dashboard launcher
        (this.menu as PopupMenu.PopupMenu).addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        const dashboardItem = new PopupMenu.PopupMenuItem('Open Podium Dashboard');
        dashboardItem.connect('activate', () => this._launchDashboard());
        (this.menu as PopupMenu.PopupMenu).addMenuItem(dashboardItem);
    }

    updateSceneStatus(sceneId: string, status: string, _message: string): void {
        // For targeted updates we just refresh the full menu.
        // A scene-level patch would be more efficient but the menu is small.
        if (sceneId === this._activeSceneId) {
            if (status === SceneState.STOPPED || status === SceneState.ERROR) {
                this._activeSceneId = '';
                this._activeSceneName = '';
            }
        }
        this.refresh();
    }

    updateActiveScene(sceneId: string, sceneName: string): void {
        this._activeSceneId = sceneId;
        this._activeSceneName = sceneName;

        if (sceneId) {
            this._label.set_text(sceneName);
            this._clearStateClasses();
            this.add_style_class_name('podium-running');
        } else {
            this._label.set_text('Podium');
            this._clearStateClasses();
        }
        this.refresh();
    }

    setConnected(connected: boolean): void {
        this._clearStateClasses();
        if (!connected) {
            this._activeSceneId = '';
            this._activeSceneName = '';
            this._label.set_text('Podium');
            this.add_style_class_name('podium-disconnected');
        }
        this.refresh();
    }

    private _onSceneActivated(scene: Scene): void {
        switch (scene.state) {
            case SceneState.STOPPED:
            case SceneState.ERROR:
                this._client.launchScene(scene.id);
                break;
            case SceneState.RUNNING:
                this._client.switchToScene(scene.id);
                break;
        }
    }

    private _addDisconnectedMenu(): void {
        const item = new PopupMenu.PopupMenuItem('Podium is not running', {reactive: false});
        (this.menu as PopupMenu.PopupMenu).addMenuItem(item);

        (this.menu as PopupMenu.PopupMenu).addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        const dashboardItem = new PopupMenu.PopupMenuItem('Open Podium Dashboard');
        dashboardItem.connect('activate', () => this._launchDashboard());
        (this.menu as PopupMenu.PopupMenu).addMenuItem(dashboardItem);
    }

    private _launchDashboard(): void {
        try {
            const ctx = global.create_app_launch_context(0, -1);
            const appInfo = Gio.AppInfo.create_from_commandline(
                'podium',
                'Podium',
                Gio.AppInfoCreateFlags.NONE,
            );
            // eslint-disable-next-line @typescript-eslint/no-explicit-any
            appInfo.launch([], ctx as any);
        } catch (e) {
            log(`[Podium] Failed to launch dashboard: ${e}`);
        }
    }

    private _clearStateClasses(): void {
        this.remove_style_class_name('podium-running');
        this.remove_style_class_name('podium-transitioning');
        this.remove_style_class_name('podium-error');
        this.remove_style_class_name('podium-disconnected');
    }
});
