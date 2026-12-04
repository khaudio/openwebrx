// Runs the page's AudioEngine against a stand-in for the browser's audio context, to check how it reacts
// when the browser stops and restarts the audio.
// Usage: node audio_harness.js /path/to/htdocs/lib/AudioEngine.js
const fs = require("fs");
const vm = require("vm");

const code = fs.readFileSync(process.argv[2], "utf8");

function FakeContext() {
    this.state = "suspended";
    this.sampleRate = 48000;
    this.destination = {};
    this.willResume = true;       // whether the browser grants resume()
    this.resumeCalls = 0;
    this.audioWorklet = { addModule: () => Promise.resolve() };
}
FakeContext.prototype.createGain = function () { return { connect() {}, gain: { value: 1 } }; };
FakeContext.prototype.resume = function () {
    this.resumeCalls++;
    if (!this.willResume) return new Promise(() => {});   // iOS without a touch: no answer at all
    return Promise.resolve().then(() => this.set("running"));
};
FakeContext.prototype.set = function (state) {
    if (state === this.state) return;
    this.state = state;
    if (this.onstatechange) this.onstatechange();
};

const posted = [];
const sandbox = {
    window: { AudioContext: FakeContext },
    AudioWorkletNode: function () { this.connect = () => {}; this.port = { addEventListener() {}, start() {}, postMessage(m) { posted.push(m); } }; },
    Measurement: function () { this.add = () => {}; this.report = () => {}; this.reset = () => {}; },
    lamejs: { Mp3Encoder: function () { this.flush = () => []; } },
    divlog: () => {},
    setInterval: () => 0,
    console: console,
    Promise: Promise,
};
vm.createContext(sandbox);
vm.runInContext(code, sandbox);

const tick = () => new Promise((r) => setTimeout(r, 5));
const hasNewApi = typeof sandbox.AudioEngine.prototype.onStateChange === "function";

(async () => {
    const engine = new sandbox.AudioEngine(1, () => {});
    const ctx = engine.audioContext;
    const told = [];
    if (hasNewApi) engine.onStateChange((allowed) => told.push(allowed ? "playing" : "STOPPED"));
    else console.log("(this version of the engine has no way of telling the page that audio has stopped)");
    let starts = 0;
    engine.onStart(() => starts++);
    const show = (step) => console.log("  " + step.padEnd(74) + " context: " + ctx.state.padEnd(11) + " page was told: " + (told.join(", ") || "nothing"));

    show("page loaded, nothing touched yet");

    engine.resume();                                   // the user taps the start button
    await tick();
    show("user taps the start button");
    if (starts !== 1) throw new Error("engine did not start");

    engine.pushAudio(new ArrayBuffer(64));
    await tick();
    const playedBefore = posted.length;

    ctx.willResume = false;
    ctx.set("interrupted");                            // the phone puts the browser in the background
    await tick();
    show("browser goes to the background, the phone stops the audio");

    if (engine.wake) engine.wake();                    // page comes back; no touch yet, so the phone says no
    await tick();
    show("page comes back to the foreground (asking is not enough on a phone)");

    engine.pushAudio(new ArrayBuffer(64));             // the server is sending audio again after the reconnect
    await tick();
    show("audio data arrives from the server");

    ctx.willResume = true;
    if (engine.wake) engine.wake();                    // the user touches the page
    await tick();
    show("user touches the page");

    ctx.state = "suspended";                           // stopped without the browser sending any event
    engine.pushAudio(new ArrayBuffer(64));
    await tick();
    show("browser stops the audio silently, then audio data arrives");

    console.log("  resume() was called " + ctx.resumeCalls + " times; engine started " + starts + " time(s); audio handed to the player: " + (posted.length > playedBefore ? "yes" : "no"));
})().catch((e) => { console.log("FAILED: " + e.stack); process.exit(1); });
