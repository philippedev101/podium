import Gio from 'gi://Gio';

import {type Play, type Scene, SceneState} from './types.js';

const OBJECT_PATH = '/io/github/philippedev101/Podium';
const BUS_NAME = 'io.github.philippedev101.Podium';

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

    getPlays(): Play[] {
        if (!this._proxy) return [];
        try {
            const result = this._proxy.GetPlaysSync();
            return this._unpackPlays(result);
        } catch (e) {
            log(`[Podium] GetPlays failed: ${e}`);
            return [];
        }
    }

    getScenesForPlay(playId: string): Scene[] {
        if (!this._proxy) return [];
        try {
            const result = this._proxy.GetScenesForPlaySync(playId);
            return this._unpackScenes(result);
        } catch (e) {
            log(`[Podium] GetScenesForPlay failed: ${e}`);
            return [];
        }
    }

    getActiveScene(): [string, string] {
        if (!this._proxy) return ['', ''];
        try {
            const result = this._proxy.GetActiveSceneSync();
            const tuple = result[0] as [string, string];
            return tuple;
        } catch (e) {
            log(`[Podium] GetActiveScene failed: ${e}`);
            return ['', ''];
        }
    }

    launchScene(sceneId: string): boolean {
        if (!this._proxy) return false;
        try {
            const result = this._proxy.LaunchSceneSync(sceneId);
            return result[0] as boolean;
        } catch (e) {
            log(`[Podium] LaunchScene failed: ${e}`);
            return false;
        }
    }

    stopScene(sceneId: string): boolean {
        if (!this._proxy) return false;
        try {
            const result = this._proxy.StopSceneSync(sceneId);
            return result[0] as boolean;
        } catch (e) {
            log(`[Podium] StopScene failed: ${e}`);
            return false;
        }
    }

    switchToScene(sceneId: string): boolean {
        if (!this._proxy) return false;
        try {
            const result = this._proxy.SwitchToSceneSync(sceneId);
            return result[0] as boolean;
        } catch (e) {
            log(`[Podium] SwitchToScene failed: ${e}`);
            return false;
        }
    }

    private _onNameAppeared(): void {
        try {
            this._proxy = new PodiumProxy(
                Gio.DBus.session,
                BUS_NAME,
                OBJECT_PATH,
            ) as Gio.DBusProxy;

            this._subscribeSignals();
            this._connected = true;
            this._callbacks.onConnectionChanged(true);
        } catch (e) {
            log(`[Podium] Failed to create proxy: ${e}`);
        }
    }

    private _onNameVanished(): void {
        this._disconnectProxy();
        this._connected = false;
        this._callbacks.onConnectionChanged(false);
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
