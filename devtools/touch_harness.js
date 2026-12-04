// Runs the receiver page's own touch and drag code against scripted touch sequences.
// Usage: node touch_harness.js /path/to/htdocs/openwebrx.js
//
// Nothing here is a reimplementation: the block of code between "var canvas_drag = false;" and
// "function zoom_center_where_calc" is taken from the file as it is and evaluated with stand-ins for the
// rest of the page.
const fs = require("fs");
const vm = require("vm");

const source = fs.readFileSync(process.argv[2], "utf8");
const start = source.indexOf("var canvas_drag = false;");
const end = source.indexOf("function zoom_center_where_calc");
if (start < 0 || end < 0) throw new Error("could not find the touch code in " + process.argv[2]);
const code = source.slice(start, end);

function makePage(zoomFactor) {
    const bandwidth = 10e6;          // 10 MHz profile
    const width = 390;               // iPhone-ish viewport, in CSS pixels
    const page = {
        log: [],
        waterfall_setup_done: 1,
        bandwidth: bandwidth,
        zoom_level: zoomFactor > 1 ? 3 : 0,
        zoom_center_rel: 0,
        zoom_center_where: 0.5,
        range: { hps: bandwidth / zoomFactor / width },
        waterfallWidth: () => width,
        resize_canvases: () => {},
        mkscale: () => {},
        bandplan: { draw: () => {} },
        bookmarks: { position: () => {} },
        canvas_container: { style: {} },
        get_relative_x: (evt) => evt.clientX,
        zoom_set: (level) => page.log.push("zoom_set(" + level + ")"),
        ClientLog: { madeMouseEvent() {} },
        scale_canvas: { style: {} },
        scale_canvas_drag_params: { mouse_down: false, drag: false },
        getDemodulators: () => [],
        UI: {
            getDemodulatorPanel: () => ({ setMouseFrequency: () => {} }),
            getFrequency: (x) => x,
            setFrequency: () => page.log.push("TUNE"),
            toggleScanner: () => {},
            getWheelSwap: () => false,
        },
        document: {
            createEvent: () => ({
                initMouseEvent(type, b, c, view, detail, screenX, screenY, clientX, clientY) {
                    this.type = type; this.clientX = clientX; this.pageX = clientX; this.pageY = clientY; this.button = 0;
                },
                preventDefault() {},
            }),
        },
        window: {},
        Math: Math,
        console: console,
    };
    vm.createContext(page);
    vm.runInContext(code, page);
    // the element under the finger: what the page dispatches its made-up mouse events to
    page.target = {
        dispatchEvent(evt) {
            page.log.push(evt.type);
            ({ mousedown: page.canvas_mousedown, mousemove: page.canvas_mousemove, mouseup: page.canvas_mouseup })[evt.type](evt);
        },
    };
    return page;
}

function touch(page, id, x) {
    return { identifier: id, clientX: x, clientY: 200, screenX: x, screenY: 200, target: page.target };
}

// sends one touch event to the page and tells whether the page has claimed it (preventDefault)
function fire(page, type, changed, active) {
    const evt = { type: type, changedTouches: changed, touches: active, claimed: false, preventDefault() { this.claimed = true; } };
    evt.cancelable = true;
    // the page only gets the events it has asked for
    if (source.indexOf('"' + type + '", process_touch') >= 0) page.process_touch(evt);
    return evt.claimed;
}

// one finger down at x0, dragged to x1 in a number of steps, and lifted
function drag(page, id, x0, x1, steps, lift) {
    const claimed = [];
    claimed.push(fire(page, "touchstart", [touch(page, id, x0)], [touch(page, id, x0)]));
    for (let i = 1; i <= steps; i++) {
        const x = x0 + (x1 - x0) * i / steps;
        claimed.push(fire(page, "touchmove", [touch(page, id, x)], [touch(page, id, x)]));
    }
    if (lift !== false) claimed.push(fire(page, "touchend", [touch(page, id, x1)], []));
    return claimed.every(Boolean) ? "all claimed by the page" : claimed.some(Boolean) ? "partly claimed" : "NONE claimed (left to the browser)";
}

function report(title, page, before, extra) {
    const moved = Math.round((page.zoom_center_rel - before) / 1000);
    console.log("  " + title);
    console.log("      mouse events made by the page: " + (page.log.join(" ").replace(/(mousemove )+/g, "mousemove.. ") || "none"));
    console.log("      view moved by " + moved + " kHz" + (extra ? "; " + extra : ""));
    page.log.length = 0;
}

console.log("1. Normal drag, zoomed in 4x");
let page = makePage(4);
let before = page.zoom_center_rel;
let claim = drag(page, 100, 300, 200, 5);
report("drag 100 px to the left", page, before, "touch events " + claim);

console.log("2. Same drag, zoomed all the way out");
page = makePage(1);
before = page.zoom_center_rel;
claim = drag(page, 100, 300, 200, 5);
report("drag 100 px to the left", page, before, "touch events " + claim);

console.log("3. Fast swipe that would go past the band edge, zoomed in 4x");
page = makePage(4);
page.zoom_center_rel = 3.5e6;   // already near the right edge (limit is 3.75 MHz)
before = page.zoom_center_rel;
claim = drag(page, 100, 300, 250, 1);
report("one 50 px move towards the edge (would need 320 kHz, 250 kHz are left)", page, before);

console.log("3b. Dragging when the view has ended up outside the band (possible after zooming out with the wheel)");
page = makePage(4);
page.zoom_center_rel = 4.5e6;   // beyond the limit of 3.75 MHz
before = page.zoom_center_rel;
claim = drag(page, 100, 200, 300, 5);
report("drag 100 px away from that edge", page, before);

console.log("4. A touch that iOS takes away (edge swipe: no touchend, no touchcancel), then a new drag");
for (const style of ["iOS, every touch gets a new identifier", "Android, identifiers are reused"]) {
    page = makePage(4);
    const ios = style.startsWith("iOS");
    drag(page, ios ? 100 : 0, 5, 60, 3, false);     // finger down at the screen edge, never reported as lifted
    page.log.length = 0;
    before = page.zoom_center_rel;
    claim = drag(page, ios ? 101 : 0, 300, 200, 5);
    report(style + ": first drag after that", page, before, "touch events " + claim);
    before = page.zoom_center_rel;
    claim = drag(page, ios ? 102 : 0, 300, 200, 5);
    report(style + ": second drag after that", page, before, "touch events " + claim);
    if (ios) {
        // what Safari does with a tap the page has not claimed: it sends its own mouse events
        page.target.dispatchEvent({ type: "mousedown", button: 0, pageX: 150, pageY: 200, clientX: 150, preventDefault() {} });
        page.target.dispatchEvent({ type: "mouseup", button: 0, pageX: 150, pageY: 200, clientX: 150, preventDefault() {} });
        report(style + ": a tap after that (through the browser's own mouse events)", page, page.zoom_center_rel);
    }
}

console.log("5. Same, but iOS does report the cancelled touch (touchcancel)");
page = makePage(4);
fire(page, "touchstart", [touch(page, 100, 300)], [touch(page, 100, 300)]);
fire(page, "touchcancel", [touch(page, 100, 300)], []);
page.log.length = 0;
before = page.zoom_center_rel;
claim = drag(page, 101, 300, 200, 5);
report("first drag after the touchcancel", page, before, "touch events " + claim);

console.log("6. Pinch with two fingers, then a drag");
page = makePage(4);
fire(page, "touchstart", [touch(page, 100, 150)], [touch(page, 100, 150)]);
fire(page, "touchstart", [touch(page, 101, 250)], [touch(page, 100, 150), touch(page, 101, 250)]);
let pinchClaimed = fire(page, "touchmove", [touch(page, 101, 350)], [touch(page, 100, 150), touch(page, 101, 350)]);
fire(page, "touchend", [touch(page, 100, 150)], [touch(page, 101, 350)]);
fire(page, "touchend", [touch(page, 101, 350)], []);
console.log("  pinch: " + page.log.join(" ") + "; pinch move claimed by the page: " + pinchClaimed + "; page still thinks a button is down: " + page.canvas_mouse_down);
page.log.length = 0;
before = page.zoom_center_rel;
claim = drag(page, 102, 300, 200, 5);
report("drag after the pinch", page, before, "touch events " + claim);

console.log("7. Taps: a finger that goes down, wobbles a little, and is lifted");
for (const wobble of [0, 2, 6, 14]) {
    page = makePage(4);
    before = page.zoom_center_rel;
    fire(page, "touchstart", [touch(page, 100, 150)], [touch(page, 100, 150)]);
    if (wobble) {
        fire(page, "touchmove", [touch(page, 100, 150 + wobble)], [touch(page, 100, 150 + wobble)]);
        fire(page, "touchmove", [touch(page, 100, 150 + wobble / 2)], [touch(page, 100, 150 + wobble / 2)]);
    }
    fire(page, "touchend", [touch(page, 100, 150 + wobble / 2)], []);
    const tuned = page.log.indexOf("TUNE") >= 0;
    const moved = Math.round((page.zoom_center_rel - before) / 1000);
    console.log("  finger wobbles by " + wobble + " px: " + (tuned ? "TUNES" : "does not tune") + (moved ? ", view moved by " + moved + " kHz" : ""));
    page.log.length = 0;
}

console.log("8. An iPhone that counts its touches from minus 941 million, as the one in the server log does");
{
    const base = -941330416;
    page = makePage(4);
    before = page.zoom_center_rel;
    claim = drag(page, base, 300, 200, 5);
    report("drag 100 px to the left", page, before, "touch events " + claim);

    fire(page, "touchstart", [touch(page, base + 1, 150)], [touch(page, base + 1, 150)]);
    fire(page, "touchmove", [touch(page, base + 1, 153)], [touch(page, base + 1, 153)]);
    fire(page, "touchend", [touch(page, base + 1, 153)], []);
    console.log("  tap: " + (page.log.indexOf("TUNE") >= 0 ? "TUNES" : "does not tune") + " (mouse events made by the page: " + (page.log.join(" ") || "none") + ")");
    page.log.length = 0;

    fire(page, "touchstart", [touch(page, base + 2, 150)], [touch(page, base + 2, 150)]);
    fire(page, "touchstart", [touch(page, base + 3, 250)], [touch(page, base + 2, 150), touch(page, base + 3, 250)]);
    fire(page, "touchmove", [touch(page, base + 3, 350)], [touch(page, base + 2, 150), touch(page, base + 3, 350)]);
    fire(page, "touchend", [touch(page, base + 2, 150)], [touch(page, base + 3, 350)]);
    fire(page, "touchend", [touch(page, base + 3, 350)], []);
    console.log("  pinch: " + (page.log.filter((l) => l.startsWith("zoom_set")).join(" ") || "does not zoom") + " (mouse events made by the page: " + page.log.filter((l) => !l.startsWith("zoom_set")).join(" ") + ")");
}
