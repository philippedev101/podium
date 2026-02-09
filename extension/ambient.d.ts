import '@girs/gjs';
import '@girs/gjs/dom';
import '@girs/gnome-shell/ambient';
import '@girs/gnome-shell/extensions/global';

declare namespace Gio {
    interface DBusProxy {
        connectSignal(name: string, callback: (...args: unknown[]) => void): number;
        disconnectSignal(id: number): void;
    }
    // eslint-disable-next-line @typescript-eslint/no-namespace
    namespace DBusProxy {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        function makeProxyWrapper(interfaceXml: string): any;
    }
}
