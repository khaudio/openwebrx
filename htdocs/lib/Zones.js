// The zones of the receiver, and which of them this listener has switched on.
//
// A zone is a list of channels that the receiver keeps (settings, "Zones"). The mode "Zones" listens
// to every channel of the zones that are switched on, as far as they lie in the band the receiver is
// on. The server says which zones there are and how much of each is in the band; which are switched
// on is this browser's to remember and to tell the server.
var Zones = {
    KEY: 'zones',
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
        if (hint) $panel.find('.openwebrx-channels').hide().empty();
    }
};

$(function() {
    Zones.render();
});
