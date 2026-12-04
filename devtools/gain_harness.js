// Runs the page's gain controls (htdocs/lib/Gain.js) without a browser, against a scripted server
// and a scripted finger.   node devtools/gain_harness.js
const fs = require('fs');
const path = require('path');
const vm = require('vm');

let failed = 0;
function check(what, ok, detail) {
    if (!ok) failed++;
    console.log((ok ? 'ok    ' : 'FAIL  ') + what + (ok || detail === undefined ? '' : '  -> ' + JSON.stringify(detail)));
}

// just enough of a page: elements that can be found by their id, hold children and take listeners
const byId = {};
function element(tag) {
    const el = {
        tag: tag, children: [], listeners: {}, style: {}, dataset: {}, className: '', textContent: '',
        appendChild(child) { this.children.push(child); },
        addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); },
        fire(type) { (this.listeners[type] || []).forEach(function(fn) { fn(); }); },
    };
    Object.defineProperty(el, 'id', { set(v) { this._id = v; byId[v] = this; }, get() { return this._id; } });
    Object.defineProperty(el, 'innerHTML', { set(v) { if (v === '') this.children = []; }, get() { return ''; } });
    return el;
}
const box = element('div'); box.id = 'openwebrx-gain'; box.style.display = 'none';
const list = element('div'); list.id = 'openwebrx-gain-stages';

// time that moves when told to
let timers = [];
const sent = [];
let key = 'secret';
const context = {
    document: { getElementById: function(id) { return byId[id] || null; }, createElement: element },
    setTimeout: function(fn, ms) { timers.push(fn); return timers.length; },
    ws: { send: function(text) { sent.push(JSON.parse(text)); } },
    UI: { getDemodulatorPanel: function() { return { getMagicKey: function() { return key; } }; } },
    console: console,
};
function tick() { const due = timers; timers = []; due.forEach(function(fn) { fn(); }); }

vm.createContext(context);
vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'htdocs', 'lib', 'Gain.js'), 'utf8') + '\nthis.Gain = Gain;', context);
const Gain = context.Gain;

const HACKRF = [{ name: 'LNA', min: 0, max: 40, step: 8 }, { name: 'AMP', min: 0, max: 1, step: 1 }, { name: 'VGA', min: 0, max: 62, step: 2 }];

check('reads gain given by stage', JSON.stringify(Gain.parse('LNA=40,AMP=1,VGA=8')) === '{"LNA":40,"AMP":1,"VGA":8}');
check('gain not given by stage reads as nothing', [undefined, null, 30, 'auto', 'LNA=x'].every(function(v) {
    return Object.keys(Gain.parse(v)).length === 0;
}));

Gain.configure({ gain_stages: HACKRF, rf_gain: 'LNA=40,AMP=1,VGA=8' });
check('hidden while the receiver does not allow it', box.style.display === 'none');

Gain.configure({ allow_gain_changes: true });
check('shown once allowed', box.style.display === '');
check('one control per stage', list.children.length === 3, list.children.length);
const lna = byId['openwebrx-gain-LNA'], amp = byId['openwebrx-gain-AMP'], vga = byId['openwebrx-gain-VGA'];
check('sliders are where the server says', lna.value === 40 && vga.value === 8, [lna.value, vga.value]);
check('a stage that is on or off is a checkbox, and it is on', amp.type === 'checkbox' && amp.checked === true);
check('says what is set', byId['openwebrx-gain-VGA-value'].textContent === '8 dB' && byId['openwebrx-gain-AMP-value'].textContent === 'on');

// a finger moves the slider through several positions
vga.fire('pointerdown');
['10', '12', '14', '20'].forEach(function(v) { vga.value = v; vga.fire('input'); });
check('the first position is sent at once, with the key', sent.length === 1 && sent[0].type === 'setgain'
    && sent[0].params.gain.VGA === 10 && sent[0].params.key === 'secret', sent);
// the server tells everybody what it has set, the one who set it included
Gain.configure({ rf_gain: 'LNA=40,AMP=1,VGA=10' });
check('what comes back does not pull the slider from under the finger', vga.value === '20', vga.value);
tick();
check('then the last position, not every one in between', sent.length === 2 && sent[1].params.gain.VGA === 20, sent);
vga.fire('change');
tick(); tick();
check('letting go sends the final position once more at most', sent.length <= 3 && sent[sent.length - 1].params.gain.VGA === 20, sent);
Gain.configure({ rf_gain: 'LNA=40,AMP=1,VGA=22' });
check('after letting go the slider follows the server again', vga.value === 22, vga.value);

const before = sent.length;
tick();
amp.checked = false; amp.fire('change');
check('switching a stage off sends its lowest value', sent.length === before + 1 && sent[before].params.gain.AMP === 0, sent[before]);

key = '';
tick();
lna.value = '24'; lna.fire('input');
check('no key is sent where there is none', !('key' in sent[sent.length - 1].params), sent[sent.length - 1]);

Gain.configure({ gain_stages: [], rf_gain: 30 });
check('hidden for a device without stages', box.style.display === 'none' && list.children.length === 0);

console.log(failed ? failed + ' failed' : 'all passed');
process.exit(failed ? 1 : 0);
