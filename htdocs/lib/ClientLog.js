//
// Reports from the page to the log of the server.
//
// What goes wrong on a phone can usually not be seen from anywhere else, and
// a phone has no console to look at. If the server asks for it, by sending
// "client_debug" along with its configuration, the page tells it what it sees:
// the layout of the screen, where touches go and what comes of them, and what
// the browser does to the audio. Without that request, nothing is sent.
//

var ClientLog = {
    // undefined until the server has told us if it wants to hear from us
    enabled: undefined,
    pending: [],
    sent: 0,
    // the server stops listening after a while, so there is no point in going on
    limit: 500,
    lastClose: null,
    describeTimeout: false
};

// Called for every configuration message the server sends.
ClientLog.configure = function(on) {
    this.enabled = !!on;
    if (!this.enabled) {
        this.pending = [];
        return;
    }
    this.flush();
    // wait for the page to settle before describing it
    this.describeSoon(2000);
};

ClientLog.send = function(text) {
    if (this.enabled === false) return;
    // what happens before we know if the server wants it is kept for later
    this.pending.push(text);
    if (this.pending.length > 100) this.pending.shift();
    this.flush();
};

ClientLog.flush = function() {
    if (!this.enabled) return;
    if (typeof(ws) === 'undefined' || !ws || ws.readyState !== 1) return;
    while (this.pending.length && this.sent < this.limit) {
        ws.send(JSON.stringify({ "type": "clientlog", "value": this.pending.shift() }));
        this.sent++;
    }
};

// The websocket has closed. We cannot tell the server now, so remember it.
ClientLog.socketClosed = function(evt) {
    this.lastClose = {
        at: Date.now(),
        code: evt && evt.code,
        clean: evt && evt.wasClean,
        hidden: document.hidden
    };
};

// The websocket is open (again). We do not know yet if this server wants
// to hear from us, so whatever we report now waits for its configuration.
ClientLog.socketOpened = function() {
    this.enabled = undefined;
    if (this.lastClose) {
        var c = this.lastClose;
        this.lastClose = null;
        this.send('websocket: reconnected ' + ((Date.now() - c.at) / 1000).toFixed(1) + ' s after it closed'
            + ' with code ' + c.code + (c.clean ? ' (clean)' : ' (not clean)')
            + ', page was ' + (c.hidden ? 'hidden' : 'visible') + ' at the time'
            + '; audio context is ' + this.audioState());
    }
};

ClientLog.audioState = function() {
    try {
        return audioEngine.audioContext.state + (audioEngine.isStarted() ? '' : ' (never started)');
    } catch (e) {
        return 'unknown';
    }
};

// Tells what an element is, by its tag, id or class, and by what it is in.
ClientLog.element = function(el) {
    var parts = [];
    for (var i = 0; el && el.nodeType === 1 && i < 4; i++) {
        var s = el.tagName.toLowerCase();
        if (el.id) {
            s += '#' + el.id;
        } else if (typeof(el.className) === 'string' && el.className) {
            s += '.' + el.className.split(/\s+/)[0];
        }
        parts.push(s);
        // an id is enough to tell where we are
        if (el.id) break;
        el = el.parentNode;
    }
    return parts.join(' in ');
};

ClientLog.area = function(el, name) {
    var r = el.getBoundingClientRect();
    var out = name + ' ' + Math.round(r.width) + 'x' + Math.round(r.height)
        + ' at ' + Math.round(r.left) + ',' + Math.round(r.top);
    var opacity = window.getComputedStyle(el).opacity;
    if (opacity !== '1') out += ' opacity ' + opacity;
    return out;
};

ClientLog.describeSoon = function(delay) {
    var me = this;
    if (this.describeTimeout) clearTimeout(this.describeTimeout);
    this.describeTimeout = setTimeout(function() {
        me.describeTimeout = false;
        me.describe();
    }, delay);
};

// Describes the screen: how big it is, and what is where on it. The panels
// matter in particular, since whatever they cover cannot be touched.
ClientLog.describe = function() {
    if (!this.enabled) return;
    var me = this;
    try {
        var vv = window.visualViewport;
        this.send('screen: window ' + window.innerWidth + 'x' + window.innerHeight
            + ', pixel ratio ' + window.devicePixelRatio
            + (vv ? ', visible part ' + Math.round(vv.width) + 'x' + Math.round(vv.height) + ' at scale ' + vv.scale.toFixed(2) : '')
            + ', ' + navigator.maxTouchPoints + ' touch points'
            + ', zoom level ' + zoom_level + ' of ' + (zoom_levels.length - 1)
            + ', audio context ' + this.audioState());

        var areas = [];
        var background = document.getElementById('webrx-canvas-background');
        if (background) areas.push(this.area(background, 'waterfall'));
        var frequencies = document.getElementById('openwebrx-frequency-container');
        if (frequencies) areas.push(this.area(frequencies, 'scale'));
        this.send('layout: ' + areas.join('; '));

        var panels = [];
        $('.openwebrx-panel:visible, .openwebrx-overlay:visible').each(function() {
            panels.push(me.area(this, (this.id || 'panel').replace('openwebrx-', '')));
        });
        this.send('on top of it: ' + (panels.join('; ') || 'nothing'));
    } catch (e) {
        this.send('could not describe the screen: ' + e);
    }
};

//
// Touches. One report per gesture, from the first finger going down
// to the last one being lifted.
//
ClientLog.gesture = null;
ClientLog.gestures = 0;

// Called by the page's touch code for every mouse event it makes up.
ClientLog.madeMouseEvent = function(type) {
    if (this.gesture) this.gesture.mouse[type] = (this.gesture.mouse[type] || 0) + 1;
};

ClientLog.tunedTo = function() {
    try {
        return UI.getFrequency();
    } catch (e) {
        return 0;
    }
};

ClientLog.touch = function(evt) {
    if (this.enabled === false || this.gestures >= 150) return;
    var g = this.gesture;
    var i;

    if (evt.type === 'touchstart') {
        if (!g) {
            var t = evt.changedTouches[0];
            g = this.gesture = {
                target: this.element(evt.target),
                x: t.clientX,
                y: t.clientY,
                ids: [],
                fingers: 0,
                moves: 0,
                dx: 0,
                dy: 0,
                mouse: {},
                zoom: zoom_level,
                view: zoom_center_rel,
                freq: this.tunedTo(),
                audio: this.audioState()
            };
        }
        for (i = 0; i < evt.changedTouches.length; i++) g.ids.push(evt.changedTouches[i].identifier);
        g.fingers = Math.max(g.fingers, evt.touches.length);
        return;
    }

    if (!g) return;

    if (evt.type === 'touchmove') {
        g.moves++;
        for (i = 0; i < evt.touches.length; i++) {
            if (evt.touches[i].identifier === g.ids[0]) {
                // how far the first finger got from where it went down
                var dx = evt.touches[i].clientX - g.x;
                var dy = evt.touches[i].clientY - g.y;
                if (Math.abs(dx) > Math.abs(g.dx)) g.dx = dx;
                if (Math.abs(dy) > Math.abs(g.dy)) g.dy = dy;
            }
        }
        return;
    }

    // touchend or touchcancel
    if (evt.type === 'touchcancel') g.cancelled = true;
    if (evt.touches.length > 0) return;

    this.gesture = null;
    this.gestures++;
    var me = this;
    var number = this.gestures;
    // the page has not dealt with this event yet. report once it has.
    setTimeout(function() {
        var mouse = ['mousedown', 'mousemove', 'mouseup'].filter(function(type) {
            return g.mouse[type];
        }).map(function(type) {
            return type.substr(5) + (g.mouse[type] > 1 ? ' x' + g.mouse[type] : '');
        }).join(' ');
        var freq = me.tunedTo();
        me.send('touch ' + number + ': on ' + g.target
            + ' at ' + Math.round(g.x) + ',' + Math.round(g.y)
            + ', ids ' + g.ids.join(' ')
            + (g.fingers > 1 ? ', ' + g.fingers + ' fingers' : '')
            + ', ' + g.moves + ' moves, furthest ' + Math.round(g.dx) + ',' + Math.round(g.dy)
            + (g.cancelled ? ', CANCELLED by the system' : '')
            + '; page made of it: ' + (mouse || 'nothing')
            + '; zoom ' + g.zoom + (zoom_level !== g.zoom ? ' -> ' + zoom_level : '')
            + ', view moved ' + Math.round((zoom_center_rel - g.view) / 1000) + ' kHz'
            + ', ' + (freq !== g.freq ? 'tuned ' + g.freq + ' -> ' + freq : 'not tuned')
            + '; audio ' + g.audio + (me.audioState() !== g.audio ? ' -> ' + me.audioState() : ''));
    }, 50);
};

(function() {
    var listener = function(evt) {
        try {
            ClientLog.touch(evt);
        } catch (e) {
            // this is for finding problems, not for causing them
        }
    };
    var options = { capture: true, passive: true };
    ['touchstart', 'touchmove', 'touchend', 'touchcancel'].forEach(function(type) {
        document.addEventListener(type, listener, options);
    });

    document.addEventListener('visibilitychange', function() {
        ClientLog.send('page is ' + (document.hidden ? 'hidden' : 'visible again')
            + ', audio context ' + ClientLog.audioState()
            + ', websocket ' + (typeof(ws) !== 'undefined' && ws ? ['connecting', 'open', 'closing', 'closed'][ws.readyState] : 'none'));
    });

    window.addEventListener('resize', function() {
        if (ClientLog.enabled) ClientLog.describeSoon(1000);
    });
})();
