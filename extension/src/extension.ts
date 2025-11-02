import { Extension } from 'resource:///org/gnome/shell/extensions/extension.js';

export default class Podium extends Extension {
  enable() {
    log('>>> PODIUM EXTENSION ENABLED SUCCESSFULLY <<<');
  }

  disable() { }
}
