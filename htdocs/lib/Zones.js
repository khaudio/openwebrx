// The zones of the receiver, and what this listener has made of them.
//
// A zone is a list of channels that the receiver keeps (settings, "Zones"). The mode "Zones" listens
// to every channel of the zones that are switched on, as far as they lie in the band the receiver is
// on. The server says which zones there are and how much of each is in the band. What is switched on,
// which channels of a zone are picked or muted, and what is set at the mixer is this browser's to
// remember and to tell the server:
//
//   zones on, picks, mixer settings   remembered, so that they are there the next time
//   mutes, channels held open         for now: forgotten when the page is, as a scanner forgets them
var Zones = {
    KEY: 'zones',
    FOLDED: 'zones-folded',
    PICKS: 'zone-picks',
    MIX: 'zone-mix',
    // what a mix is like that nobody has touched. The receiver has the same, and limits to all of it.
    USUAL: {margin: 8, hold: 0, auto: true, limit: -3},
    // as the server last told: [{id, name, on, channels, here}]. null: not told yet.
    zones: null,
    mutes: {},
    open: {},
    // whether somebody is looking at meters, and the server is to say what they show
    meters: false,
    // The zones that what is heard right now is made of, as the server last said. Switching a zone
    // on or off takes the receiver a moment, in which it builds what it listens to anew; until it
    // says that it has, the zone shows as on its way in or out.
    confirmed: null,
    asked: 0,
    // how long a zone is shown as on its way at the most, in case the answer never comes
    PATIENCE: 8000,
    // What mutes a channel shows this, in the list of its zone and at the mixer: a loudspeaker,
    // which is crossed out while the channel is muted (the stylesheets do that, by the class
    // "muted" of the line it is in). It is drawn in the colour of the text around it.
    SPEAKER: '<svg class="openwebrx-speaker" viewBox="0 0 24 24" aria-hidden="true">'
        + '<path class="body" d="M3 9.5h4l5-4.5v14l-5-4.5H3z"/>'
        + '<path class="heard" d="M15.5 9a4.2 4.2 0 0 1 0 6M18 6.5a7.8 7.8 0 0 1 0 11"/>'
        + '<path class="crossed" d="M15.5 9.5l5.5 5.5M21 9.5l-5.5 5.5"/>'
        + '</svg>',

    // what is kept under a name, if it is the kind of thing that is expected there
    stored: function(key, fallback) {
        try {
            var value = LS.has(key) ? JSON.parse(LS.loadStr(key)) : null;
            if (value === null || typeof(value) !== 'object' || Array.isArray(value) !== Array.isArray(fallback)) return fallback;
            return value;
        } catch (e) {
            return fallback;
        }
    },

    // What is switched on: what this browser has chosen, or, until it has chosen, the zones the
    // receiver has on by themselves.
    selection: function() {
        if (LS.has(this.KEY)) return this.stored(this.KEY, []).filter(function(id) { return typeof(id) === 'string'; });
        return (this.zones || []).filter(function(z) { return z.on; }).map(function(z) { return z.id; });
    },

    // the channels of each zone that are picked: {zone: [frequency, ...]}
    picks: function() {
        return this.stored(this.PICKS, {});
    },

    // what is set at the mixer: for all of it, and per channel where the listener has changed
    // what the zone gives it ({frequency: dB})
    mix: function() {
        var stored = this.stored(this.MIX, {});
        var mix = $.extend({}, this.USUAL, stored);
        mix.levels = $.extend({}, stored.levels);
        mix.squelch = $.extend({}, stored.squelch);
        return mix;
    },

    saveMix: function(mix) {
        LS.save(this.MIX, JSON.stringify(mix));
    },

    listening: function() {
        var demodulator = UI.getDemodulator();
        return !!demodulator && demodulator.get_modulation() === 'zones';
    },

    // the server tells which zones there are: as the page opens, when the band changes, when somebody
    // changes the zones
    set: function(zones) {
        this.zones = zones;
        this.render();
        if (this.listening()) this.send();
    },

    send: function() {
        // not told yet: the server takes what is on by itself, which is what this would say
        if (this.zones === null) return;
        if (typeof(ws) === 'undefined' || !ws || ws.readyState !== 1) return;
        var numbers = function(set) { return Object.keys(set).map(Number); };
        var mix = this.mix();
        mix.picks = this.picks();
        mix.mutes = numbers(this.mutes);
        mix.open = numbers(this.open);
        mix.meters = this.meters;
        ws.send(JSON.stringify({type: 'dspcontrol', params: {zones: this.selection().join(','), zone_mix: JSON.stringify(mix)}}));
    },

    // for what is moved, not touched: a slider tells where it is many times a second
    sendSoon: function() {
        var self = this;
        if (this.sending) return;
        this.sending = setTimeout(function() {
            self.sending = null;
            self.send();
        }, 120);
    },

    toggle: function(id) {
        var self = this;
        var selected = this.selection();
        var at = selected.indexOf(id);
        if (at >= 0) selected.splice(at, 1); else selected.push(id);
        // in the order the receiver has them, which is the order the channels are shown in
        var order = (this.zones || []).map(function(z) { return z.id; });
        selected.sort(function(a, b) { return order.indexOf(a) - order.indexOf(b); });
        LS.save(this.KEY, JSON.stringify(selected));
        this.asked = Date.now();
        clearTimeout(this.waiting);
        this.waiting = setTimeout(function() { self.render(); }, this.PATIENCE + 100);
        this.render();
        this.send();
    },

    // the server says which zones what it listens to is made of
    heard: function(ids) {
        var before = JSON.stringify(this.confirmed);
        this.confirmed = Array.isArray(ids) ? ids : null;
        if (JSON.stringify(this.confirmed) !== before) this.render();
    },

    // whether a zone is on its way in or out: asked for and not there yet, or the other way round
    pending: function(id, selected) {
        if (this.confirmed === null || !this.listening() || Date.now() - this.asked > this.PATIENCE) return false;
        return (selected.indexOf(id) >= 0) !== (this.confirmed.indexOf(id) >= 0);
    },

    // A touch on a channel: it is picked, and its zone is heard on what is picked only. Another
    // touch lets go of it. A channel that is muted is heard again, and that is all the touch does.
    pick: function(zone, frequency) {
        if (this.mutes[frequency]) {
            delete this.mutes[frequency];
            this.muted(frequency, false);
        } else {
            var picks = this.picks();
            var picked = (Array.isArray(picks[zone]) ? picks[zone] : []).filter(function(f) { return typeof(f) === 'number'; });
            var at = picked.indexOf(frequency);
            if (at >= 0) picked.splice(at, 1); else picked.push(frequency);
            if (picked.length) picks[zone] = picked; else delete picks[zone];
            LS.save(this.PICKS, JSON.stringify(picks));
        }
        this.send();
    },

    // Not heard for now, whatever is picked: by the button at the end of its line, by the button
    // of its line at the mixer, or by a long touch on its line. The same thing wherever it is done.
    mute: function(frequency) {
        if (this.mutes[frequency]) delete this.mutes[frequency]; else this.mutes[frequency] = true;
        this.muted(frequency, !!this.mutes[frequency]);
        this.send();
    },

    // What mutes a channel is a button to a keyboard as well, and to whatever stands in for one:
    // the keys that press a button press it.
    pressed: function(e) {
        if (e.key !== 'Enter' && e.key !== ' ') return;
        e.preventDefault();
        $(this).trigger('click');
    },

    // Said at once wherever the channel is shown, which is in two places. The receiver says it
    // again when it has it; until then a button that was touched would look as if it had not been.
    muted: function(frequency, on) {
        $('#openwebrx-panel-metadata-channels .openwebrx-channel').each(function() {
            if (parseInt(this.getAttribute('data-frequency')) === frequency) MetaPanel.showMuted($(this), on);
        });
        Mixer.muted(frequency, on);
    },

    // all of a zone again: nothing picked, nothing muted
    all: function(zone, frequencies) {
        var self = this;
        var picks = this.picks();
        delete picks[zone];
        LS.save(this.PICKS, JSON.stringify(picks));
        frequencies.forEach(function(f) {
            if (!self.mutes[f]) return;
            delete self.mutes[f];
            self.muted(f, false);
        });
        this.send();
    },

    // The box has sections that fold away, like those of the receiver panel: the zones to choose from,
    // and the channels of every zone that is listened to. Which are folded is remembered.
    folded: function() {
        return this.stored(this.FOLDED, []);
    },

    // puts a section the way it is remembered, or, with `fold` given, the way it is asked for
    fold: function($divider, fold) {
        var id = $divider.attr('data-section');
        var folded = this.folded();
        if (typeof(fold) === 'undefined') {
            fold = folded.indexOf(id) >= 0;
        } else {
            folded = folded.filter(function(f) { return f !== id; });
            if (fold) folded.push(id);
            LS.save(this.FOLDED, JSON.stringify(folded));
        }
        $divider.find('.arrow').text(String.fromCharCode(fold ? 0x25B4 : 0x25BE));
        $divider.next('.openwebrx-section').toggleClass('closed', fold);
    },

    render: function() {
        var self = this;
        var $panel = $('#openwebrx-panel-metadata-channels');
        var $zones = $panel.find('.openwebrx-zones');
        var $hint = $panel.find('.openwebrx-zones-hint');
        if (!$zones.length) return;
        var zones = this.zones || [];
        var selected = this.selection();
        // only what has something to listen to where the receiver is
        var here = zones.filter(function(z) { return z.here > 0; });

        $zones.empty();
        here.forEach(function(z) {
            var chip = $('<div class="openwebrx-button openwebrx-zone"><span class="name"></span><span class="count"></span></div>');
            chip.find('.name').text(z.name);
            chip.find('.count').text(z.here);
            chip.attr('title', z.here === z.channels
                ? z.channels + (z.channels === 1 ? ' channel' : ' channels')
                : z.here + ' of its ' + z.channels + ' channels are in this band');
            chip.toggleClass('highlighted', selected.indexOf(z.id) >= 0);
            chip.toggleClass('pending', self.pending(z.id, selected));
            chip.on('click', function() { self.toggle(z.id); });
            $zones.append(chip);
        });
        // what is still shown of a zone that is on its way out steps back, here and in the mixer
        $('.openwebrx-zone-divider[data-zone]').each(function() {
            var id = $(this).attr('data-zone');
            var leaving = !!id && selected.indexOf(id) < 0 && self.pending(id, selected);
            $(this).toggleClass('leaving', leaving).next('.openwebrx-section').toggleClass('leaving', leaving);
        });

        var hint = '';
        if (this.zones === null) {
            hint = '';
        } else if (!zones.length) {
            hint = 'There are no zones yet. A zone is a list of channels to listen to at once; they are made in the settings, under Zones.';
        } else if (!here.length) {
            hint = 'None of the zones has a channel in this band.';
        } else if (!here.some(function(z) { return selected.indexOf(z.id) >= 0; })) {
            hint = 'Switch a zone on to listen to its channels.';
        }
        $hint.text(hint).toggle(!!hint);
        // lines of channels that are no longer listened to say nothing true
        if (hint) $panel.find('.openwebrx-zone-sections').empty().removeAttr('data-zones');

        // with the zones folded away, their heading still says which are on
        var $divider = $panel.find('.openwebrx-zone-divider[data-section=zones]');
        $divider.find('.what').text(here.filter(function(z) {
            return selected.indexOf(z.id) >= 0;
        }).map(function(z) { return z.name; }).join(', '));
        this.fold($divider);
    },

    // What a finger or a mouse does to a line of a channel: a touch picks it, and a touch on the
    // loudspeaker at its end mutes it. A long touch mutes it too, and so does the other button of a
    // mouse: that was the only way once, and nothing said that it was there. Listened for on what
    // holds the lines, which stays while the lines are told anew what is on them.
    HOLD: 550,
    listen: function($sections) {
        var self = this;
        var press = null;
        var done = function() {
            if (press) clearTimeout(press.timer);
            press = null;
        };
        var channel = function(el) {
            var $line = $(el).closest('.openwebrx-channel');
            return $line.length ? {zone: $line.attr('data-zone'), frequency: parseInt($line.attr('data-frequency'))} : null;
        };
        // the loudspeaker is a button of its own: it does what it does when it is let go, and the
        // line it stands in hears nothing of that touch
        $sections.on('click', '.openwebrx-channel-mute', function() {
            var which = channel(this);
            if (which) self.mute(which.frequency);
        });
        $sections.on('keydown', '.openwebrx-channel-mute', self.pressed);
        $sections.on('pointerdown', '.openwebrx-channel', function(e) {
            done();
            if (e.button > 0) return;
            if ($(e.target).closest('.openwebrx-channel-mute').length) return;
            press = channel(this);
            if (!press) return;
            press.x = e.clientX;
            press.y = e.clientY;
            press.mouse = e.pointerType === 'mouse';
            var mine = press;
            press.timer = setTimeout(function() {
                mine.held = true;
                self.mute(mine.frequency);
            }, self.HOLD);
        });
        $sections.on('pointermove', function(e) {
            // a finger that moves is scrolling
            if (press && (Math.abs(e.clientX - press.x) > 10 || Math.abs(e.clientY - press.y) > 10)) done();
        });
        $sections.on('pointerup', function() {
            if (press && !press.held) self.pick(press.zone, press.frequency);
            done();
        });
        $sections.on('pointercancel', done);
        $sections.on('contextmenu', '.openwebrx-channel', function(e) {
            e.preventDefault();
            // a long touch brings this up too, after it has done what it does
            var touched = press && !press.mouse;
            var which = channel(this);
            done();
            if (!touched && which) self.mute(which.frequency);
        });
    }
};

$(function() {
    var $panel = $('#openwebrx-panel-metadata-channels');
    // "All" in the heading of a zone: before the heading itself hears of it
    $panel.on('click', '.openwebrx-zone-all', function(e) {
        e.stopPropagation();
        var $divider = $(this).closest('.openwebrx-zone-divider');
        var frequencies = $divider.next().find('.openwebrx-channel').map(function() {
            return parseInt($(this).attr('data-frequency'));
        }).get();
        Zones.all($divider.attr('data-zone'), frequencies);
    });
    $panel.on('click', '.openwebrx-zone-divider', function() {
        var $divider = $(this);
        Zones.fold($divider, !$divider.next('.openwebrx-section').hasClass('closed'));
    });
    Zones.listen($panel.find('.openwebrx-zone-sections'));
    Zones.render();
});
