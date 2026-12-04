// Runs the page's ClientLog against stand-ins for the browser, to see what it would send to the server.
// Usage: node clientlog_harness.js /path/to/htdocs/lib/ClientLog.js
const fs = require("fs");
const vm = require("vm");

const code = fs.readFileSync(process.argv[2], "utf8");
const listeners = {};
const sentToServer = [];

const element = (tag, id, cls, parent) => ({
    nodeType: 1, tagName: tag.toUpperCase(), id: id || "", className: cls || "", parentNode: parent || null,
    getBoundingClientRect: () => ({ width: 433, height: 500, left: 0, top: 180 }),
});
const container = element("div", "webrx-canvas-container");
const canvas = element("canvas", "", "", container);
const receiverPanel = element("div", "openwebrx-panel-receiver", "openwebrx-panel");
const slider = element("input", "", "openwebrx-panel-slider", element("div", "", "openwebrx-panel-line", receiverPanel));

const sandbox = {
    document: {
        hidden: false,
        addEventListener: (type, fn) => { (listeners[type] = listeners[type] || []).push(fn); },
        getElementById: (id) => element("div", id),
    },
    window: {
        innerWidth: 433, innerHeight: 760, devicePixelRatio: 3,
        visualViewport: { width: 433, height: 700, scale: 1 },
        addEventListener: () => {},
        getComputedStyle: () => ({ opacity: "0.4" }),
    },
    navigator: { maxTouchPoints: 5 },
    $: () => ({ each(fn) { fn.call(receiverPanel); } }),
    ws: { readyState: 1, send: (m) => sentToServer.push(JSON.parse(m).value) },
    zoom_level: 3, zoom_levels: new Array(14), zoom_center_rel: 0,
    UI: { getFrequency: () => sandbox.tuned },
    tuned: 462562500,
    audioEngine: { audioContext: { state: "running" }, isStarted: () => true },
    setTimeout: setTimeout, clearTimeout: clearTimeout, console: console, Date: Date, JSON: JSON, Math: Math,
};
sandbox.window.window = sandbox.window;
vm.createContext(sandbox);
vm.runInContext(code + "\nthis.ClientLog = ClientLog;", sandbox);
const ClientLog = sandbox.ClientLog;

const fire = (type, target, changed, active) => listeners[type].forEach((fn) => fn({ type, target, changedTouches: changed, touches: active }));
const T = (id, x, y) => ({ identifier: id, clientX: x, clientY: y });
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
    // a drag on the waterfall that happens before the server has said that it wants reports
    fire("touchstart", canvas, [T(7, 200, 300)], [T(7, 200, 300)]);
    ClientLog.madeMouseEvent("mousedown");
    for (let x = 190; x >= 120; x -= 10) {
        fire("touchmove", canvas, [T(7, x, 302)], [T(7, x, 302)]);
        if (x < 190) ClientLog.madeMouseEvent("mousemove");
    }
    sandbox.zoom_center_rel = 512000;
    ClientLog.madeMouseEvent("mouseup");
    fire("touchend", canvas, [T(7, 120, 302)], []);
    await wait(80);
    console.log("sent before the server asked: " + sentToServer.length);

    ClientLog.configure(true);
    await wait(10);

    // a tap that lands on a panel
    fire("touchstart", slider, [T(8, 300, 600)], [T(8, 300, 600)]);
    fire("touchend", slider, [T(8, 300, 600)], []);
    await wait(80);

    // a pinch that the system cancels
    fire("touchstart", canvas, [T(9, 100, 300)], [T(9, 100, 300)]);
    fire("touchstart", canvas, [T(10, 200, 300)], [T(9, 100, 300), T(10, 200, 300)]);
    fire("touchcancel", canvas, [T(9, 100, 300), T(10, 200, 300)], []);
    await wait(80);

    // a tap on the waterfall that tunes
    fire("touchstart", canvas, [T(11, 150, 320)], [T(11, 150, 320)]);
    ClientLog.madeMouseEvent("mousedown");
    ClientLog.madeMouseEvent("mouseup");
    sandbox.tuned = 462612500;
    fire("touchend", canvas, [T(11, 151, 321)], []);
    await wait(80);

    ClientLog.socketClosed({ code: 1006, wasClean: false });
    sandbox.ws.readyState = 3;
    sandbox.audioEngine.audioContext.state = "interrupted";
    await wait(20);
    sandbox.ws.readyState = 1;
    ClientLog.socketOpened();
    ClientLog.configure(true);
    ClientLog.describe();
    await wait(20);

    sentToServer.forEach((line) => console.log("  > " + line));
    const longest = Math.max(...sentToServer.map((l) => l.length));
    console.log("lines: " + sentToServer.length + ", longest: " + longest + " characters");

    // and a server that does not want any of it
    const before = sentToServer.length;
    ClientLog.socketOpened();
    ClientLog.configure(undefined);
    ClientLog.send("should not go anywhere");
    fire("touchstart", canvas, [T(12, 150, 320)], [T(12, 150, 320)]);
    fire("touchend", canvas, [T(12, 150, 320)], []);
    await wait(80);
    console.log("sent to a server that has not asked: " + (sentToServer.length - before));
    process.exit(0);
})().catch((e) => { console.log("FAILED: " + e.stack); process.exit(1); });
