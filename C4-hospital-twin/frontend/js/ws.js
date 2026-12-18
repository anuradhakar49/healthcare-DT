/**
 * WebSocket client for the live simulation feed (/ws/live).
 * Auto-reconnects with backoff and exposes onMessage/onStatusChange hooks.
 */
class LiveFeed {
  constructor() {
    this.listeners = [];
    this.statusListeners = [];
    this.socket = null;
    this.retryDelay = 1000;
  }

  onMessage(fn) {
    this.listeners.push(fn);
  }

  onStatus(fn) {
    this.statusListeners.push(fn);
  }

  _emitStatus(status) {
    this.statusListeners.forEach((fn) => fn(status));
  }

  connect() {
    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    const url = `${protocol}://${window.location.host}/ws/live`;
    this._emitStatus("connecting");

    this.socket = new WebSocket(url);

    this.socket.onopen = () => {
      this.retryDelay = 1000;
      this._emitStatus("live");
    };

    this.socket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        this.listeners.forEach((fn) => fn(data));
      } catch (err) {
        console.error("Failed to parse WS message", err);
      }
    };

    this.socket.onclose = () => {
      this._emitStatus("offline");
      setTimeout(() => this.connect(), this.retryDelay);
      this.retryDelay = Math.min(this.retryDelay * 1.5, 10000);
    };

    this.socket.onerror = () => {
      this.socket.close();
    };
  }
}

window.LiveFeed = LiveFeed;
