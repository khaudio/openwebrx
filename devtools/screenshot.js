// Takes a screenshot of a page with a headless Edge, after optionally running some script in it.
// This is how to look at the receiver page without a browser window, see devtools/README.md.
//
// Usage: node screenshot.js URL OUT.jpg [--width 1280] [--height 800] [--scale 1] [--mobile] [--wait 6000]
//                                       [--before "script"] [--eval "script"] [--after 1500] [--clip "x,y,w,h"]
//                                       [--before-file FILE] [--eval-file FILE]
//
// --before runs in the page before any of its own scripts do. --eval runs once the page has had --wait ms to
// settle; --after is the time it gets to take effect. --eval can be given several times: the scripts run one
// after the other, each with --after ms to take effect, and one of them may take the browser to another page
// (to log in first, say).
//
// A script is best given by the name of its file (--eval-file, --before-file): given as text, the shell eats
// every $ in it unless it comes from a file ("$(cat script.js)"), and a command can only be so long, which on
// Windows is 32 thousand characters for all of it. --eval and --eval-file run in the order they are given.
//
// Needs node 22 or later (for its WebSocket) and Edge. Set EDGE to the browser if it is somewhere else;
// any Chromium will do. Uses a throwaway browser profile, so it neither sees nor touches anybody's real browser.
const { spawn } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");
const http = require("http");

const args = process.argv.slice(2);
const url = args[0];
const out = args[1];
const opt = (name, fallback) => {
    const i = args.indexOf("--" + name);
    return i >= 0 ? args[i + 1] : fallback;
};
const flag = (name) => args.indexOf("--" + name) >= 0;
const width = parseInt(opt("width", "1280"));
const height = parseInt(opt("height", "800"));
const scale = parseFloat(opt("scale", "1"));
const wait = parseInt(opt("wait", "6000"));
const after = parseInt(opt("after", "1500"));
const scripts = args.map((a, i) => a === "--eval" ? args[i + 1] : a === "--eval-file" ? fs.readFileSync(args[i + 1], "utf8") : null)
    .filter((a) => a);
// --before runs in the page before any of its own scripts do, on every load
const before = [opt("before", ""), opt("before-file", "") && fs.readFileSync(opt("before-file", ""), "utf8")].filter((a) => a).join(";\n");
const clip = opt("clip", "");

const EDGE = process.env.EDGE || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const port = 9300 + Math.floor(Math.random() * 500);
const profile = fs.mkdtempSync(path.join(os.tmpdir(), "shot-profile-"));

const browser = spawn(EDGE, [
    "--headless=new",
    "--remote-debugging-port=" + port,
    // the browser turns away debugging connections that name an origin unless it is told not to
    "--remote-allow-origins=*",
    "--user-data-dir=" + profile,
    "--no-first-run",
    "--no-default-browser-check",
    "--mute-audio",
    // so that the page gets its audio without somebody having to click on it
    "--autoplay-policy=no-user-gesture-required",
    "--window-size=" + width + "," + height,
    "about:blank",
], { stdio: "ignore" });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const getJson = (p) => new Promise((resolve, reject) => {
    http.get({ host: "127.0.0.1", port: port, path: p }, (res) => {
        let body = "";
        res.on("data", (d) => body += d);
        res.on("end", () => { try { resolve(JSON.parse(body)); } catch (e) { reject(e); } });
    }).on("error", reject);
});

async function main() {
    let targets = null;
    for (let i = 0; i < 50 && !targets; i++) {
        await sleep(200);
        try { targets = await getJson("/json/list"); } catch (e) { /* not up yet */ }
    }
    if (!targets) throw new Error("the browser did not come up");
    const page = targets.find((t) => t.type === "page");
    if (!page) throw new Error("the browser has no page to work with");
    const ws = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((resolve, reject) => {
        ws.onopen = resolve;
        ws.onerror = (e) => reject(new Error("could not connect to the browser: " + (e.message || e.type)));
    });

    let nextId = 1;
    const waiting = {};
    const logs = [];
    ws.onmessage = (m) => {
        const msg = JSON.parse(m.data);
        if (msg.id && waiting[msg.id]) {
            waiting[msg.id](msg);
            delete waiting[msg.id];
        } else if (msg.method === "Runtime.exceptionThrown") {
            logs.push("exception: " + (msg.params.exceptionDetails.exception || {}).description);
        } else if (msg.method === "Runtime.consoleAPICalled" && msg.params.type === "error") {
            logs.push("console.error: " + msg.params.args.map((a) => a.value || a.description).join(" "));
        }
    };
    const send = (method, params) => new Promise((resolve, reject) => {
        const id = nextId++;
        waiting[id] = (msg) => msg.error ? reject(new Error(method + ": " + msg.error.message)) : resolve(msg.result);
        ws.send(JSON.stringify({ id: id, method: method, params: params || {} }));
    });

    await send("Runtime.enable");
    await send("Page.enable");
    await send("Emulation.setDeviceMetricsOverride", { width: width, height: height, deviceScaleFactor: scale, mobile: flag("mobile") });
    if (flag("mobile")) await send("Emulation.setTouchEmulationEnabled", { enabled: true });
    if (before) await send("Page.addScriptToEvaluateOnNewDocument", { source: before });
    await send("Page.navigate", { url: url });
    await sleep(wait);
    for (const script of scripts) {
        const result = await send("Runtime.evaluate", { expression: script, returnByValue: true, awaitPromise: true });
        if (result.exceptionDetails) logs.push("script failed: " + (result.exceptionDetails.exception || {}).description);
        else if (result.result && result.result.value !== undefined) console.log("script returned: " + JSON.stringify(result.result.value));
        await sleep(after);
    }
    const params = { format: "jpeg", quality: 82 };
    if (clip) {
        const [x, y, w, h] = clip.split(",").map(Number);
        params.clip = { x: x, y: y, width: w, height: h, scale: 1 };
    }
    const shot = await send("Page.captureScreenshot", params);
    fs.writeFileSync(out, Buffer.from(shot.data, "base64"));
    console.log("saved " + out + " (" + Math.round(fs.statSync(out).size / 1024) + " kB)");
    logs.slice(0, 8).forEach((l) => console.log("  page " + l));
    try { await send("Browser.close"); } catch (e) { /* it is going away */ }
    ws.close();
}

// whatever happens, this must come to an end, and it must not leave a browser behind
function finish(code) {
    try {
        require("child_process").execFileSync("taskkill", ["/PID", String(browser.pid), "/T", "/F"], { stdio: "ignore" });
    } catch (e) { /* already gone */ }
    try { fs.rmSync(profile, { recursive: true, force: true }); } catch (e) { /* the browser may still hold on to it */ }
    process.exit(code);
}
setTimeout(() => { console.log("FAILED: took too long"); finish(1); }, wait + after * Math.max(1, scripts.length) + 60000);
main().then(() => sleep(300)).then(() => finish(0)).catch((e) => { console.log("FAILED: " + e.message); finish(1); });
