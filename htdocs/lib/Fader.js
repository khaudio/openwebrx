// A fader for a finger, in place of a slider of the browser.
//
// The slider stays in the page, hidden, and stays what everything else reads and sets: the fader
// shows what the slider is at and tells it when it is moved, with the events a slider would have
// sent. So nothing that uses a slider has to know that there is a fader.
//
//   - It moves by as much as the finger moves, from where it was. Putting a finger on it changes
//     nothing, so a touch that was not meant for it sets nothing.
//   - What a finger means to do is judged once, when it has started to move, and stays that for
//     the touch: sideways it moves the fader, steeply up or down it scrolls the page. A finger
//     that has rested on the fader for a moment has taken hold of it, wherever it goes next.
//   - The buttons at its ends go one step, and keep going while they are held.
//   - Two taps put it back to where it is if nobody sets it, if it has such a place.
//
// Fader.enhance(input, options) with
//   label    text, or a function that returns it         (the name above the fader)
//   format   function(value, input) that returns text    (what it is at, above the fader)
//   usual    number, or a function that returns one      (where two taps put it; marked on the bar)
//   bare     true: no line above it, the page has one of its own
//   live     true: tell the slider "change" while moving, not only when let go
function Fader(input, options) {
    this.input = input;
    this.options = options || {};
    this.held = false;
    this.drag = null;
    this.lastTap = 0;
    this.build();
    this.listen();
    this.watch();
    this.sync();
}

// what the browser itself keeps of a slider: read and written past what watch() puts in front of it
Fader.VALUE = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
Fader.DISABLED = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'disabled');

// how far a finger has to go before what it means to do is judged, in pixels
Fader.SLOP = 6;
// A finger that has gone more than this many times as far up or down as sideways is scrolling
// the page. This leans towards the fader: a thumb that pushes sideways does not go straight,
// and a browser that is left to judge takes anything past the diagonal for scrolling.
Fader.STEEP = 1.7;
// a finger that has rested on the bar for this long has taken hold of it, in milliseconds
Fader.GRIP = 160;
// two taps count as one double tap within this, in milliseconds
Fader.DOUBLE = 320;
// a button at an end goes one step when let go, and step after step when held for this long
Fader.REPEAT_AFTER = 380;
Fader.REPEAT_EVERY = 70;

Fader.places = function(step) {
    var text = String(step);
    var dot = text.indexOf('.');
    return dot < 0 ? 0 : text.length - dot - 1;
};

// What a pointer that went down at (x0, y0) and is now at (x, y) means to do: 'fader', 'scroll',
// or null as long as that cannot be said. Only a finger can mean to scroll.
Fader.judge = function(drag, x, y, slop) {
    var dx = Math.abs(x - drag.x0);
    var dy = Math.abs(y - drag.y0);
    if (drag.type !== 'touch') return dx >= 3 ? 'fader' : null;
    if (drag.grip) return dx + dy >= 2 ? 'fader' : null;
    if (Math.sqrt(dx * dx + dy * dy) < slop) return null;
    return dy > Fader.STEEP * dx ? 'scroll' : 'fader';
};

Fader.prototype.build = function() {
    var el = document.createElement('div');
    el.className = 'ph-fader' + (this.options.bare ? ' ph-fader--bare' : '');
    el.innerHTML =
        '<div class="ph-fader-head">' +
            '<span class="ph-fader-label"></span><span class="ph-fader-tools"></span><span class="ph-fader-value"></span>' +
        '</div>' +
        '<div class="ph-fader-row">' +
            '<button type="button" class="ph-nudge" data-dir="-1" aria-label="One step down">\u2212</button>' +
            '<div class="ph-fader-bar" role="slider" tabindex="0">' +
                '<div class="ph-fader-fill"></div>' +
                '<div class="ph-fader-meter"></div>' +
                '<div class="ph-fader-mark"></div>' +
                '<div class="ph-fader-thumb"></div>' +
            '</div>' +
            '<button type="button" class="ph-nudge" data-dir="1" aria-label="One step up">+</button>' +
        '</div>';
    this.el = el;
    this.bar = el.querySelector('.ph-fader-bar');
    this.mark = el.querySelector('.ph-fader-mark');
    this.meterEl = el.querySelector('.ph-fader-meter');
    this.labelEl = el.querySelector('.ph-fader-label');
    this.valueEl = el.querySelector('.ph-fader-value');
    // where the page puts what belongs to this fader: a button that sets it by itself, a switch
    this.tools = el.querySelector('.ph-fader-tools');
    // before the slider, not after it: there is code that looks for what follows a slider
    this.input.parentNode.insertBefore(el, this.input);
    this.input.classList.add('ph-faded');
    this.input.phFader = this;
};

Fader.prototype.range = function() {
    var min = parseFloat(this.input.min);
    var max = parseFloat(this.input.max);
    var step = parseFloat(this.input.step);
    if (isNaN(min)) min = 0;
    if (isNaN(max)) max = 100;
    if (!(step > 0)) step = 1;
    if (max <= min) max = min + step;
    return {min: min, max: max, step: step};
};

Fader.prototype.value = function() {
    var value = parseFloat(Fader.VALUE.get.call(this.input));
    return isNaN(value) ? this.range().min : value;
};

Fader.prototype.disabled = function() {
    return !!Fader.DISABLED.get.call(this.input);
};

Fader.prototype.usual = function() {
    var usual = this.options.usual;
    if (typeof(usual) === 'function') usual = usual(this.input);
    return typeof(usual) === 'number' && !isNaN(usual) ? usual : null;
};

// shows a value, without telling anybody
Fader.prototype.show = function(value) {
    var r = this.range();
    var at = Math.max(0, Math.min(1, (value - r.min) / (r.max - r.min)));
    // the stylesheet draws both the filled part and the line at its end from this
    this.bar.style.setProperty('--at', (at * 100) + '%');
    var usual = this.usual();
    if (usual !== null && usual >= r.min && usual <= r.max) {
        this.mark.style.display = '';
        this.bar.style.setProperty('--usual', ((usual - r.min) / (r.max - r.min) * 100) + '%');
    } else {
        this.mark.style.display = 'none';
    }
    var says = this.options.format ? this.options.format(value, this.input) : String(value);
    if (!this.options.bare) this.valueEl.textContent = says;
    this.bar.setAttribute('aria-valuemin', r.min);
    this.bar.setAttribute('aria-valuemax', r.max);
    this.bar.setAttribute('aria-valuenow', value);
    this.bar.setAttribute('aria-valuetext', says);
};

// The slider has been set by somebody else, or something else about it has changed. While a
// finger is on the fader, it is the finger that says where it is.
Fader.prototype.sync = function() {
    var label = this.options.label;
    if (typeof(label) === 'function') label = label(this.input);
    label = label || this.input.title || '';
    if (!this.options.bare && this.labelEl.textContent !== label) this.labelEl.textContent = label;
    this.bar.setAttribute('aria-label', label);
    var disabled = this.disabled();
    this.el.classList.toggle('ph-fader--off', disabled);
    this.bar.setAttribute('aria-disabled', disabled ? 'true' : 'false');
    if (!this.held) this.show(this.value());
};

// Takes a value from the finger: fits it to what the slider takes, and tells the slider.
Fader.prototype.set = function(raw) {
    var r = this.range();
    var value = r.min + Math.round((raw - r.min) / r.step) * r.step;
    value = Math.max(r.min, Math.min(r.max, value));
    value = parseFloat(value.toFixed(Fader.places(r.step)));
    if (value === this.value()) return false;
    Fader.VALUE.set.call(this.input, String(value));
    this.show(this.value());
    this.tell('input');
    if (this.options.live) this.tell('change');
    return true;
};

Fader.prototype.tell = function(type) {
    this.input.dispatchEvent(new Event(type, {bubbles: true}));
};

Fader.prototype.hold = function(on) {
    if (this.held === on) return;
    this.held = on;
    this.el.classList.toggle('ph-fader--held', on);
    if (on) {
        // there are sliders that want to know that somebody has hold of them
        this.input.dispatchEvent(new Event('pointerdown'));
    } else {
        this.tell('change');
        this.sync();
    }
};

// the level of something that this fader has to do with, shown in its bar: 0 to 1, or null for none
Fader.prototype.meter = function(at, over) {
    if (at === null || typeof(at) !== 'number' || isNaN(at)) {
        this.meterEl.style.display = 'none';
        return;
    }
    this.meterEl.style.display = 'block';
    this.meterEl.style.width = (Math.max(0, Math.min(1, at)) * 100) + '%';
    this.meterEl.classList.toggle('over', !!over);
};

Fader.prototype.listen = function() {
    var self = this;
    var bar = this.bar;

    var release = function(d) {
        clearTimeout(d.timer);
        self.el.classList.remove('ph-fader--grip');
    };

    bar.addEventListener('pointerdown', function(e) {
        if (self.disabled() || (e.pointerType === 'mouse' && e.button !== 0)) return;
        if (self.drag) {
            // another finger takes over from one that had hold of it: that one has let go
            if (self.drag.moved) self.hold(false);
            release(self.drag);
        }
        var d = self.drag = {
            id: e.pointerId,
            type: e.pointerType,
            // where it went down, which is what its meaning is judged from
            x0: e.clientX,
            y0: e.clientY,
            // where the fader starts to follow it from
            x: e.clientX,
            from: self.value(),
            width: bar.getBoundingClientRect().width || 1,
            span: self.range(),
            means: null,
            grip: false,
            moved: false,
            timer: null
        };
        if (d.type === 'touch') {
            d.timer = setTimeout(function() {
                if (self.drag !== d || d.means) return;
                d.grip = true;
                self.el.classList.add('ph-fader--grip');
            }, Fader.GRIP);
        }
        try { bar.setPointerCapture(e.pointerId); } catch (err) { /* gone already */ }
    });

    bar.addEventListener('pointermove', function(e) {
        var d = self.drag;
        if (!d || e.pointerId !== d.id) return;
        if (!d.means) d.means = Fader.judge(d, e.clientX, e.clientY, Fader.SLOP);
        if (d.means !== 'fader') return;
        if (!d.moved) {
            d.moved = true;
            // from where the finger is now: what it took to be sure does not count
            d.x = e.clientX;
            self.hold(true);
        }
        self.set(d.from + (e.clientX - d.x) / d.width * (d.span.max - d.span.min));
    });

    // What keeps the page from scrolling under a finger that moves the fader: the browser asks
    // before it scrolls, and is told no. It asks once, when the finger has left the spot, so
    // this is where it is settled, by the same rule as above and from the same two points.
    bar.addEventListener('touchmove', function(e) {
        var d = self.drag;
        if (!d || d.type !== 'touch') return;
        var touch = e.targetTouches[0] || e.changedTouches[0];
        if (!d.means && touch) d.means = Fader.judge(d, touch.clientX, touch.clientY, 2);
        if (d.means === 'fader' && e.cancelable) e.preventDefault();
    }, {passive: false});

    var end = function(e) {
        var d = self.drag;
        if (!d || e.pointerId !== d.id) return;
        self.drag = null;
        release(d);
        if (d.moved) {
            self.hold(false);
            self.lastTap = 0;
            return;
        }
        if (e.type !== 'pointerup' || d.means === 'scroll') return;
        // a tap changes nothing. Two of them put it back to where it usually is.
        var now = Date.now();
        var usual = self.usual();
        if (usual !== null && now - self.lastTap < Fader.DOUBLE) {
            self.lastTap = 0;
            self.hold(true);
            self.set(usual);
            self.hold(false);
        } else {
            self.lastTap = now;
        }
    };
    bar.addEventListener('pointerup', end);
    bar.addEventListener('pointercancel', end);

    bar.addEventListener('keydown', function(e) {
        if (self.disabled()) return;
        var r = self.range();
        var to = null;
        if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') to = self.value() - r.step;
        else if (e.key === 'ArrowRight' || e.key === 'ArrowUp') to = self.value() + r.step;
        else if (e.key === 'Home') to = r.min;
        else if (e.key === 'End') to = r.max;
        if (to === null) return;
        e.preventDefault();
        self.hold(true);
        self.set(to);
        self.hold(false);
    });

    Array.prototype.forEach.call(this.el.querySelectorAll('.ph-nudge'), function(button) {
        var dir = parseInt(button.getAttribute('data-dir'));
        Fader.repeating(button, function() {
            if (self.disabled()) return;
            self.set(self.value() + dir * self.range().step);
        }, function(on) {
            if (!self.disabled() || !on) self.hold(on);
        });
    });
};

// A button that does something once when it is let go, and again and again while it is held.
// It does nothing when it is pressed: a finger that comes down on it to scroll the page has
// not pressed it. `holding`, if given, is told when that begins and ends.
Fader.repeating = function(button, what, holding) {
    var press = null;
    var said = function(on) { if (holding) holding(on); };
    var stop = function() {
        if (!press) return null;
        var was = press;
        press = null;
        clearTimeout(was.timer);
        return was;
    };
    button.addEventListener('pointerdown', function(e) {
        if (e.pointerType === 'mouse' && e.button !== 0) return;
        stop();
        var mine = press = {again: false, timer: null};
        var again = function() {
            if (press !== mine) return;
            // it went off under the finger (the narrowest view, the end of a range): a browser
            // may say nothing more of a finger on a button that cannot be pressed
            if (button.disabled) {
                stop();
                if (mine.again) said(false);
                return;
            }
            if (!mine.again) {
                mine.again = true;
                said(true);
            }
            what();
            mine.timer = setTimeout(again, Fader.REPEAT_EVERY);
        };
        mine.timer = setTimeout(again, Fader.REPEAT_AFTER);
    });
    button.addEventListener('pointerup', function() {
        var was = stop();
        if (!was) return;
        if (!was.again) {
            said(true);
            what();
        }
        said(false);
    });
    // taken away by the browser, which scrolls with it, or gone off the button: not pressed
    ['pointercancel', 'pointerleave'].forEach(function(type) {
        button.addEventListener(type, function() {
            var was = stop();
            if (was && was.again) said(false);
        });
    });
    // a keyboard presses a button without a pointer
    button.addEventListener('click', function(e) {
        if (e.detail !== 0) return;
        said(true);
        what();
        said(false);
    });
};

// What is done to the slider by others has to be seen here: its value and whether it can be
// set are properties, which nothing reports, so they are taken over; the rest are attributes.
Fader.prototype.watch = function() {
    var self = this;
    Object.defineProperty(this.input, 'value', {
        configurable: true,
        enumerable: true,
        get: function() { return Fader.VALUE.get.call(this); },
        set: function(v) { Fader.VALUE.set.call(this, v); self.sync(); }
    });
    Object.defineProperty(this.input, 'disabled', {
        configurable: true,
        enumerable: true,
        get: function() { return Fader.DISABLED.get.call(this); },
        set: function(v) { Fader.DISABLED.set.call(this, v); self.sync(); }
    });
    new MutationObserver(function() { self.sync(); })
        .observe(this.input, {attributes: true, attributeFilter: ['min', 'max', 'step', 'disabled', 'title']});
};

Fader.enhance = function(input, options) {
    return input.phFader || new Fader(input, options);
};

Fader.of = function(input) {
    return input && input.phFader || null;
};
