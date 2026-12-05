// The zones of the receiver, and which of them this listener has switched on.
//
// A zone is a list of channels that the receiver keeps (settings, "Zones"). The mode "Zones" listens
// to every channel of the zones that are switched on, as far as they lie in the band the receiver is
// on. The server says which zones there are and how much of each is in the band; which are switched
// on is this browser's to remember and to tell the server.
var Zones = {
    KEY: 'zones',
    FOLDED: 'zones-folded',
    // as the server last told: [{id, name, on, channels, here}]. null: not told yet.
    zones: null,

    // What is switched on: what this browser has chosen, or, until it has chosen, the zones the
    // receiver has on by themselves.
    selection: function() {
        var stored = null;
        try {
            stored = LS.has(this.KEY) ? JSON.parse(LS.loadStr(this.KEY)) : null;
        } catch (e) {
            stored = null;
        }
        if (Array.isArray(stored)) return stored.filter(function(id) { return typeof(id) === 'string'; });
        return (this.zones || []).filter(function(z) { return z.on; }).map(function(z) { return z.id; });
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
        ws.send(JSON.stringify({type: 'dspcontrol', params: {zones: this.selection().join(',')}}));
    },

    toggle: function(id) {
        var selected = this.selection();
        var at = selected.indexOf(id);
        if (at >= 0) selected.splice(at, 1); else selected.push(id);
        // in the order the receiver has them, which is the order the channels are shown in
        var order = (this.zones || []).map(function(z) { return z.id; });
        selected.sort(function(a, b) { return order.indexOf(a) - order.indexOf(b); });
        LS.save(this.KEY, JSON.stringify(selected));
        this.render();
        this.send();
    },

    // The box has sections that fold away, like those of the receiver panel: the zones to choose from,
    // and the channels of every zone that is listened to. Which are folded is remembered.
    folded: function() {
        try {
            var stored = JSON.parse(LS.loadStr(this.FOLDED) || '[]');
            return Array.isArray(stored) ? stored : [];
        } catch (e) {
            return [];
        }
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
        $divider.find('.arrow').text(fold ? '\u25B4' : '\u25BE');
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
            chip.on('click', function() { self.toggle(z.id); });
            $zones.append(chip);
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
        if (hint) $panel.find('.openwebrx-zone-sections').empty();

        // with the zones folded away, their heading still says which are on
        var $divider = $panel.find('.openwebrx-zone-divider[data-section=zones]');
        $divider.find('.what').text(here.filter(function(z) {
            return selected.indexOf(z.id) >= 0;
        }).map(function(z) { return z.name; }).join(', '));
        this.fold($divider);
    }
};

$(function() {
    $('#openwebrx-panel-metadata-channels').on('click', '.openwebrx-zone-divider', function() {
        var $divider = $(this);
        Zones.fold($divider, !$divider.next('.openwebrx-section').hasClass('closed'));
    });
    Zones.render();
});
