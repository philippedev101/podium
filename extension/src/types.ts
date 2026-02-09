export enum SceneState {
    STOPPED = 'stopped',
    STARTING = 'starting',
    RUNNING = 'running',
    STOPPING = 'stopping',
    UPDATING = 'updating',
    ERROR = 'error',
}

export interface Play {
    id: string;
    name: string;
    order: number;
}

export interface Scene {
    id: string;
    name: string;
    playId: string;
    icon: string;
    state: SceneState;
    image: string;
    errorMessage?: string;
}
