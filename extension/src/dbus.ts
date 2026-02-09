import Gio from 'gi://Gio';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import {type Play, type Scene, SceneState} from './types.js';

const OBJECT_PATH = '/io/github/philippedev101/Podium';
const BUS_NAME = 'io.github.philippedev101.Podium';
const EXPECTED_VERSION_MAJOR = 1;

const INTROSPECTION_XML = `
<node>
  <interface name="io.github.philippedev101.Podium">
    <method name="GetPlays">
      <arg direction="out" type="aa{sv}" name="plays"/>
    </method>
    <method name="GetScenesForPlay">
      <arg direction="in" type="s" name="play_id"/>
      <arg direction="out" type="aa{sv}" name="scenes"/>
    </method>
    <method name="GetActiveScene">
      <arg direction="out" type="(ss)" name="active_scene"/>
    </method>
    <method name="GetSceneStatus">
      <arg direction="in" type="s" name="scene_id"/>
      <arg direction="out" type="a{sv}" name="status"/>
    </method>
    <method name="LaunchScene">
      <arg direction="in" type="s" name="scene_id"/>
      <arg direction="out" type="b" name="success"/>
    </method>
    <method name="StopScene">
      <arg direction="in" type="s" name="scene_id"/>
      <arg direction="out" type="b" name="success"/>
    </method>
    <method name="SwitchToScene">
      <arg direction="in" type="s" name="scene_id"/>
      <arg direction="out" type="b" name="success"/>
    </method>
    <signal name="PlaysChanged"/>
    <signal name="ScenesChanged">
      <arg type="s" name="play_id"/>
    </signal>
    <signal name="SceneStatusChanged">
      <arg type="s" name="scene_id"/>
      <arg type="s" name="new_status"/>
      <arg type="s" name="status_message"/>
    </signal>
    <signal name="ActiveSceneChanged">
      <arg type="s" name="scene_id"/>
      <arg type="s" name="scene_name"/>
    </signal>
    <property name="ActiveSceneID" type="s" access="read"/>
    <property name="Version" type="s" access="read"/>
  </interface>
</node>`;

export interface PodiumClientCallbacks {
    onPlaysChanged(): void;
    onScenesChanged(playId: string): void;
    onSceneStatusChanged(sceneId: string, newStatus: string, message: string): void;
    onActiveSceneChanged(sceneId: string, sceneName: string): void;
    onConnectionChanged(connected: boolean): void;
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const PodiumProxy = Gio.DBusProxy.makeProxyWrapper(INTROSPECTION_XML) as any;

export class PodiumClient {
    private _proxy: Gio.DBusProxy | null = null;
    private _callbacks: PodiumClientCallbacks;
    private _connected = false;
    private _signalIds: number[] = [];
    private _nameOwnerChangedId = 0;
    private _watchId = 0;

    constructor(callbacks: PodiumClientCallbacks) {
        this._callbacks = callbacks;
    }

    get connected(): boolean {
        return this._connected;
    }

    connect(): void {
        this._watchId = Gio.bus_watch_name(
            Gio.BusType.SESSION,
            BUS_NAME,
            Gio.BusNameWatcherFlags.NONE,
            () => this._onNameAppeared(),
            () => this._onNameVanished(),
        );
    }

    destroy(): void {
        if (this._watchId) {
            Gio.bus_unwatch_name(this._watchId);
            this._watchId = 0;
        }
        this._disconnectProxy();
    }

    getPlays(callback: (plays: Play[]) => void): void {
        if (!this._proxy) {
            callback([]);
            return;
        }
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        (this._proxy as any).GetPlaysRemote((result: any, error: Error | null) => {
            if (error) {
                log(`[Podium] GetPlays failed: ${error}`);
                callback([]);
                return;
            }
            callback(this._unpackPlays(result));
        });
    }

    getScenesForPlay(playId: string, callback: (scenes: Scene[]) => void): void {
        if (!this._proxy) {
            callback([]);
            return;
        }
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        (this._proxy as any).GetScenesForPlayRemote(playId, (result: any, error: Error | null) => {
            if (error) {
                log(`[Podium] GetScenesForPlay failed: ${error}`);
                callback([]);
                return;
            }
            callback(this._unpackScenes(result));
        });
    }

    getActiveScene(callback: (id: string, name: string) => void): void {
        if (!this._proxy) {
            callback('', '');
            return;
        }
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        (this._proxy as any).GetActiveSceneRemote((result: any, error: Error | null) => {
            if (error) {
                log(`[Podium] GetActiveScene failed: ${error}`);
                callback('', '');
                return;
            }
            const tuple = result[0] as [string, string];
            callback(tuple[0], tuple[1]);
        });
    }

    launchScene(sceneId: string): void {
        if (!this._proxy) return;
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        (this._proxy as any).LaunchSceneRemote(sceneId, (_result: any, error: Error | null) => {
            if (error) log(`[Podium] LaunchScene failed: ${error}`);
        });
    }

    stopScene(sceneId: string): void {
        if (!this._proxy) return;
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        (this._proxy as any).StopSceneRemote(sceneId, (_result: any, error: Error | null) => {
            if (error) log(`[Podium] StopScene failed: ${error}`);
        });
    }

    switchToScene(sceneId: string): void {
        if (!this._proxy) return;
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        (this._proxy as any).SwitchToSceneRemote(sceneId, (_result: any, error: Error | null) => {
            if (error) log(`[Podium] SwitchToScene failed: ${error}`);
        });
    }

    private _onNameAppeared(): void {
        // Async proxy creation: PodiumProxy with callback as 4th arg
        new PodiumProxy(
            Gio.DBus.session,
            BUS_NAME,
            OBJECT_PATH,
            (proxy: Gio.DBusProxy | null, error: Error | null) => {
                if (error || !proxy) {
                    log(`[Podium] Failed to create proxy: ${error}`);
                    return;
                }
                this._proxy = proxy;
                this._subscribeSignals();
                this._checkVersion();
                this._connected = true;
                this._callbacks.onConnectionChanged(true);
            },
        );
    }

    private _onNameVanished(): void {
        const wasConnected = this._connected;
        this._disconnectProxy();
        this._connected = false;
        this._callbacks.onConnectionChanged(false);

        if (wasConnected) {
            Main.notify('Podium', 'Lost connection to the Podium service.');
        }
    }

    private _checkVersion(): void {
        if (!this._proxy) return;
        try {
            // The Version property is cached on the proxy
            // eslint-disable-next-line @typescript-eslint/no-explicit-any
            const version = (this._proxy as any).Version as string | undefined;
            if (!version) return;

            const major = parseInt(version.split('.')[0], 10);
            if (isNaN(major) || major !== EXPECTED_VERSION_MAJOR) {
                Main.notify(
                    'Podium',
                    `Extension expects API v${EXPECTED_VERSION_MAJOR}.x but service reports v${version}. Some features may not work.`,
                );
            }
        } catch (e) {
            log(`[Podium] Version check failed: ${e}`);
        }
    }

    private _subscribeSignals(): void {
        if (!this._proxy) return;

        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const proxy = this._proxy as any;

        this._signalIds.push(
            proxy.connectSignal(
                'PlaysChanged',
                () => this._callbacks.onPlaysChanged(),
            ),
        );

        this._signalIds.push(
            proxy.connectSignal(
                'ScenesChanged',
                (_proxy: unknown, _sender: string, params: [string]) => {
                    this._callbacks.onScenesChanged(params[0]);
                },
            ),
        );

        this._signalIds.push(
            proxy.connectSignal(
                'SceneStatusChanged',
                (_proxy: unknown, _sender: string, params: [string, string, string]) => {
                    this._callbacks.onSceneStatusChanged(params[0], params[1], params[2]);
                },
            ),
        );

        this._signalIds.push(
            proxy.connectSignal(
                'ActiveSceneChanged',
                (_proxy: unknown, _sender: string, params: [string, string]) => {
                    this._callbacks.onActiveSceneChanged(params[0], params[1]);
                },
            ),
        );
    }

    private _disconnectProxy(): void {
        if (this._proxy) {
            for (const id of this._signalIds) {
                this._proxy.disconnectSignal(id);
            }
            this._signalIds = [];

            if (this._nameOwnerChangedId) {
                this._proxy.disconnect(this._nameOwnerChangedId);
                this._nameOwnerChangedId = 0;
            }

            this._proxy = null;
        }
    }

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    private _unpackPlays(result: any): Play[] {
        const plays: Play[] = [];
        const arr = result[0];
        if (!arr) return plays;

        for (const dict of arr) {
            plays.push({
                id: dict.id?.deepUnpack() ?? '',
                name: dict.name?.deepUnpack() ?? '',
                order: dict.order?.deepUnpack() ?? 0,
            });
        }
        return plays.sort((a, b) => a.order - b.order);
    }

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    private _unpackScenes(result: any): Scene[] {
        const scenes: Scene[] = [];
        const arr = result[0];
        if (!arr) return scenes;

        for (const dict of arr) {
            scenes.push({
                id: dict.id?.deepUnpack() ?? '',
                name: dict.name?.deepUnpack() ?? '',
                playId: dict.play_id?.deepUnpack() ?? '',
                icon: dict.icon?.deepUnpack() ?? '',
                state: (dict.state?.deepUnpack() ?? 'stopped') as SceneState,
                image: dict.image?.deepUnpack() ?? '',
                errorMessage: dict.error_message?.deepUnpack(),
            });
        }
        return scenes.sort((a, b) => a.name.localeCompare(b.name));
    }
}
