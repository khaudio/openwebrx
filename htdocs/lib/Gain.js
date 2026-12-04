//
// The gain of the SDR, one control per amplifier, on a receiver that allows it to be set while
// listening. The server says which amplifiers the device has and what they are set to. This shows
// them and sends what is changed, with the key if the receiver has one.
//
// What is set here is set for everybody who listens to this SDR, and lasts until the profile changes.
//

function Gain() {}

Gain.stages  = [];     // what the server says the device has: name, min, max, step
Gain.values  = {};     // what the server says they are set to
Gain.allowed = false;  // whether the receiver lets pages set them
Gain.pending = null;   // what has been set here and not been sent yet
Gain.timer   = null;
Gain.held    = null;   // the stage whose control is being moved right now
Gain.interval = 150;   // send no more often than this while a slider moves, in milliseconds

// {LNA: 40, AMP: 0, VGA: 8} from "LNA=40,AMP=0,VGA=8". Empty for a gain that is not given by stage.
Gain.parse = function(text) {
    var result = {};
    if (typeof(text) !== 'string') return result;
    var parts = text.split(',');
    for (var i = 0; i < parts.length; i++) {
        var pair = parts[i].split('=');
        var value = parseFloat(pair[1]);
        if (pair.length !== 2 || isNaN(value)) return {};
        result[pair[0].trim()] = value;
    }
    return result;
};

Gain.configure = function(config) {
    var rebuild = false;
    if ('allow_gain_changes' in config) {
        Gain.allowed = !!config.allow_gain_changes;
        rebuild = true;
    }
    if ('gain_stages' in config) {
        Gain.stages = config.gain_stages || [];
        rebuild = true;
    }
    if ('rf_gain' in config) Gain.values = Gain.parse(config.rf_gain);
    if (rebuild) Gain.build();
    Gain.show();
};

// A stage that is either off or on is shown as a checkbox.
Gain.isSwitch = function(stage) {
    return stage.max - stage.min <= stage.step;
};

Gain.build = function() {
    var box = document.getElementById('openwebrx-gain');
    var list = document.getElementById('openwebrx-gain-stages');
    if (!box || !list) return;
    box.style.display = Gain.allowed && Gain.stages.length ? '' : 'none';
    list.innerHTML = '';
    Gain.stages.forEach(function(stage) {
        var line = document.createElement('div');
        line.className = 'openwebrx-panel-line openwebrx-gain-line';

        var name = document.createElement('label');
        name.className = 'openwebrx-gain-name';
        name.textContent = stage.name;

        var input = document.createElement('input');
        input.id = 'openwebrx-gain-' + stage.name;
        input.title = 'Gain of ' + stage.name + ', for all listeners';
        name.htmlFor = input.id;
        if (Gain.isSwitch(stage)) {
            input.type = 'checkbox';
            input.className = 'openwebrx-gain-switch';
            input.addEventListener('change', function() {
                Gain.set(stage.name, input.checked ? stage.max : stage.min);
                Gain.label(stage);
            });
        } else {
            input.type = 'range';
            input.className = 'openwebrx-panel-slider openwebrx-gain-slider';
            input.min = stage.min;
            input.max = stage.max;
            input.step = stage.step;
            // while a finger is on it, it is the finger that says where the slider is
            ['pointerdown', 'touchstart', 'mousedown'].forEach(function(type) {
                input.addEventListener(type, function() { Gain.held = stage.name; }, {passive: true});
            });
            input.addEventListener('input', function() {
                input.dataset.moved = '1';
                Gain.set(stage.name, parseFloat(input.value));
                Gain.label(stage);
            });
            input.addEventListener('change', function() {
                Gain.held = null;
                Gain.set(stage.name, parseFloat(input.value));
            });
        }

        var value = document.createElement('span');
        value.className = 'openwebrx-gain-value';
        value.id = input.id + '-value';

        line.appendChild(name);
        line.appendChild(input);
        line.appendChild(value);
        list.appendChild(line);
    });
};

// Says next to a control what it is set to.
Gain.label = function(stage) {
    var input = document.getElementById('openwebrx-gain-' + stage.name);
    var value = document.getElementById('openwebrx-gain-' + stage.name + '-value');
    if (!input || !value) return;
    if (Gain.isSwitch(stage)) {
        value.textContent = input.checked ? 'on' : 'off';
    } else {
        // nothing, as long as neither the server nor the listener has said what it is
        value.textContent = stage.name in Gain.values || input.dataset.moved ? input.value + ' dB' : '';
    }
};

// Puts the controls where the server says the gain is.
Gain.show = function() {
    Gain.stages.forEach(function(stage) {
        var input = document.getElementById('openwebrx-gain-' + stage.name);
        if (!input) return;
        if (stage.name in Gain.values && Gain.held !== stage.name) {
            if (Gain.isSwitch(stage)) {
                input.checked = Gain.values[stage.name] > stage.min;
            } else {
                input.value = Gain.values[stage.name];
            }
        }
        Gain.label(stage);
    });
};

// Takes a new value for a stage and sees to it that the server gets it.
Gain.set = function(name, value) {
    if (Gain.pending === null) Gain.pending = {};
    Gain.pending[name] = value;
    Gain.flush();
};

// Sends what is waiting: at once if nothing was sent just now, and no more often than every
// `interval` while a slider moves. The last position of a slider is always sent.
Gain.flush = function() {
    if (Gain.timer !== null || Gain.pending === null) return;
    Gain.send();
    Gain.timer = setTimeout(function() {
        Gain.timer = null;
        Gain.flush();
    }, Gain.interval);
};

Gain.send = function() {
    if (Gain.pending === null) return;
    var params = { 'gain': Gain.pending };
    var key = UI.getDemodulatorPanel().getMagicKey();
    if (key) params.key = key;
    Gain.pending = null;
    ws.send(JSON.stringify({ 'type': 'setgain', 'params': params }));
};
