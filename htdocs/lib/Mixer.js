// The mixer for what is heard of the zones.
//
// The mix is made on the receiver, for every listener their own, and comes as the one stream of
// audio that there has always been. This panel is what it is set with: for all of it, how far a
// channel has to stand out of the noise to open ("Threshold") and how long it stays open, where
// the limiter keeps the sum, and, behind the dots of what goes out, whether the channels are
// turned down by how many are talking ("Scale", which is on unless somebody switches it off); for
// each channel, how loud it is in the mix, how much further than the others it has to stand out,
// and whether it is held open. What is set here is heard when the audio that is on its way has
// been played: a moment later, not at once.
//
// What a zone gives its channels (settings, "Zones") is where they start. What is changed here is
// kept by this browser, and goes before it.
var Mixer = {
    // how far the meters go: a channel over its noise, and audio below full scale, in dB
    OVER: 40,
    DEPTH: 40,
    shown: false,
    table: null,
    waiting: [],

    panel: function() {
        return $('#openwebrx-panel-mixer');
    },

    // The button at the top is there while the mode is Zones, which is when there is something to mix.
    available: function(on) {
        $('#openwebrx-mixer-button').css('display', on ? 'block' : 'none');
        if (!on) this.show(false);
    },

    show: function(on) {
        if (this.shown === on) return;
        this.shown = on;
        toggle_panel('openwebrx-panel-mixer', on);
        $('body').toggleClass('openwebrx-mixer-shown', on);
        // the receiver says what the meters show only while somebody looks at them
        Zones.meters = on;
        if (Zones.listening()) Zones.send();
        if (on) this.render();
    },

    // the receiver has said what is on the channels
    channels: function(data) {
        this.table = data;
        if (this.shown) this.render();
    },

    // How long what is heard now has been on its way: what the meters show is of the moment it was
    // mixed, and is shown when it is heard.
    delay: function() {
        try {
            var seconds = audioEngine.getBuffersize() / audioEngine.getSampleRate();
            return isFinite(seconds) ? Math.max(0, Math.min(1.5, seconds)) * 1000 : 300;
        } catch (e) {
            return 300;
        }
    },

    meters: function(data) {
        var self = this;
        if (!this.shown) return;
        this.waiting.push(data);
        setTimeout(function() {
            var due = self.waiting.shift();
            if (due && self.shown) self.draw(due);
        }, this.delay());
    },

    part: function(value, of) {
        return typeof(value) === 'number' ? Math.max(0, Math.min(1, value / of)) * 100 + '%' : '0%';
    },

    draw: function(data) {
        var self = this;
        var $panel = this.panel();
        var opens = this.table && this.table.margin ? this.table.margin[0] : Zones.mix().margin;
        $panel.find('.openwebrx-mixer-channel').each(function() {
            var $row = $(this);
            var meter = data.meters[$row.attr('data-frequency')];
            if (!meter) return;
            // how far it stands out of its noise, against how far it has to; and how loud it is in the mix
            $row.find('.key').css('width', self.part(meter[0], self.OVER)).toggleClass('open', !!meter[1]);
            $row.find('.mark').css('left', self.part(opens + (parseFloat($row.attr('data-squelch')) || 0), self.OVER));
            $row.find('.audio').css('width', self.part(meter[2] === null ? null : self.DEPTH + meter[2], self.DEPTH));
        });
        var out = data.out || [null, 0];
        $panel.find('.openwebrx-mixer-out .audio').css('width', this.part(out[0] === null ? null : this.DEPTH + out[0], this.DEPTH));
        $panel.find('.openwebrx-mixer-reduction').text(out[1] > 0.05 ? '-' + out[1].toFixed(1) + ' dB' : '');
    },

    dB: function(value) {
        return (value > 0 ? '+' : '') + value + ' dB';
    },

    render: function() {
        var self = this;
        var $panel = this.panel();
        var mix = Zones.mix();
        var table = this.table || {channels: []};

        // ---- all of it
        var busy = function(el) { return document.activeElement === el; };
        var set = function(name, value, says) {
            var $input = $panel.find('[data-mix=' + name + ']');
            if ($input.is(':checkbox')) $input.prop('checked', !!value);
            else if (!busy($input[0])) $input.val(value);
            // a switch says nothing next to itself, and what stands in its line is somebody else's
            if (typeof(says) !== 'undefined') $input.closest('.openwebrx-mixer-line').find('.value').text(says);
        };
        var opens = table.margin ? table.margin[0] : mix.margin;
        set('margin', mix.margin, mix.margin + ' dB' + (opens !== mix.margin ? ' (' + opens + ' now)' : ''));
        set('hold', mix.hold, mix.hold > 0 ? mix.hold + ' s' : 'off');
        set('limiter', mix.limit !== null);
        set('limit', mix.limit === null ? -3 : mix.limit, mix.limit === null ? 'off' : mix.limit + ' dB');
        $panel.find('[data-mix=limit]').prop('disabled', mix.limit === null);
        set('auto', mix.auto);
        Zones.fold($panel.find('.openwebrx-zone-divider[data-section="mixer:all"]'));

        // ---- the channels, by their zones: only what something is done with
        var groups = [];
        table.channels.forEach(function(channel) {
            if (channel.off) return;
            var name = channel.zone || '';
            if (!groups.length || groups[groups.length - 1].name !== name) groups.push({name: name, id: channel.id || '', channels: []});
            groups[groups.length - 1].channels.push(channel);
        });
        var $zones = $panel.find('.openwebrx-mixer-zones');
        var same = groups.map(function(g) {
            return g.name + ':' + g.channels.map(function(c) { return c.frequency; }).join(',');
        }).join('|');
        if ($zones.attr('data-channels') !== same) {
            $zones.empty().attr('data-channels', same);
            groups.forEach(function(group) {
                var $divider = $('<div class="openwebrx-section-divider openwebrx-zone-divider">'
                    + '<span class="arrow"></span><span class="name"></span><span class="what"></span></div>');
                $divider.attr('data-section', 'mixer:' + group.name).attr('data-zone', group.id);
                $divider.find('.name').text(group.name || 'Channels');
                var $section = $('<div class="openwebrx-section"></div>');
                group.channels.forEach(function(channel) {
                    var analog = !('calls' in channel);
                    var $row = $('<div class="openwebrx-mixer-channel">'
                        + '<span class="name"></span>'
                        + '<span class="openwebrx-mixer-meter"><span class="key"></span><span class="mark"></span><span class="audio"></span></span>'
                        + '<input type="range" class="openwebrx-panel-slider" data-channel="level" min="-30" max="12" step="1" title="How loud this channel is in the mix">'
                        + '<span class="value"></span>'
                        + '<span class="openwebrx-button openwebrx-mixer-more" title="Squelch of this channel, and holding it open">&hellip;</span>'
                        + '<div class="openwebrx-mixer-extra">'
                        + '<span class="label">Squelch</span>'
                        + '<input type="range" class="openwebrx-panel-slider" data-channel="squelch" min="-10" max="30" step="1" title="How much further than the others this channel has to stand out of the noise">'
                        + '<span class="value"></span>'
                        + '<span class="openwebrx-button openwebrx-mixer-open" title="Hear this channel whether somebody is on it or not">Open</span>'
                        + '<span class="openwebrx-button openwebrx-mixer-reset" title="Back to what its zone gives this channel">Reset</span>'
                        + '</div></div>');
                    $row.attr('data-frequency', channel.frequency).toggleClass('digital', !analog);
                    $row.find('.name').text(channel.name || (channel.frequency / 1e6).toFixed(5));
                    $section.append($row);
                });
                $zones.append($divider, $section);
                Zones.fold($divider);
            });
        }
        var rows = {};
        $zones.find('.openwebrx-mixer-channel').each(function() { rows[$(this).attr('data-frequency')] = $(this); });
        table.channels.forEach(function(channel) {
            var $row = rows[channel.frequency];
            if (!$row) return;
            var level = channel.trim || 0;
            var squelch = channel.sq || 0;
            $row.attr('data-squelch', squelch);
            var $level = $row.find('[data-channel=level]');
            if (!busy($level[0])) $level.val(level);
            $level.next('.value').text(self.dB(level));
            var $squelch = $row.find('[data-channel=squelch]');
            if (!busy($squelch[0])) $squelch.val(squelch);
            $squelch.next('.value').text(self.dB(squelch));
            $row.find('.openwebrx-mixer-open').toggleClass('highlighted', !!channel.open);
            // what the listener has made of it in the list of the zone shows here, too
            $row.toggleClass('muted', !!channel.muted).toggleClass('aside', !!channel.aside);
            // changed from what its zone gives it
            var mine = (channel.frequency in mix.levels) || (channel.frequency in mix.squelch);
            $row.find('.openwebrx-mixer-reset').toggleClass('disabled', !mine);
        });
    },

    // somebody moves or touches something
    change: function(name, value) {
        var mix = Zones.mix();
        if (name === 'limiter') mix.limit = value ? Zones.USUAL.limit : null;
        else mix[name] = value;
        Zones.saveMix(mix);
        Zones.sendSoon();
        this.render();
        // the slider of the receiver panel says the same
        if (name === 'margin') {
            var panel = UI.getDemodulatorPanel();
            if (panel && panel.showSquelch) panel.showSquelch();
        }
    },

    changeChannel: function(frequency, name, value) {
        var mix = Zones.mix();
        var target = name === 'level' ? mix.levels : mix.squelch;
        target[frequency] = value;
        Zones.saveMix(mix);
        Zones.sendSoon();
        // said at once: the receiver will say it again when it has it
        if (this.table) {
            this.table.channels.forEach(function(channel) {
                if (channel.frequency === frequency) channel[name === 'level' ? 'trim' : 'sq'] = value;
            });
        }
        this.render();
    },

    init: function() {
        var self = this;
        var $panel = this.panel();
        $('#openwebrx-mixer-button').on('click', function() { self.show(!self.shown); });
        $panel.on('click', '.openwebrx-zone-divider', function() {
            Zones.fold($(this), !$(this).next('.openwebrx-section').hasClass('closed'));
        });
        $panel.on('input change', '[data-mix]', function() {
            var $input = $(this);
            self.change($input.attr('data-mix'), $input.is(':checkbox') ? $input.prop('checked') : parseFloat($input.val()));
        });
        $panel.on('input change', '[data-channel]', function() {
            var $input = $(this);
            var frequency = parseInt($input.closest('.openwebrx-mixer-channel').attr('data-frequency'));
            self.changeChannel(frequency, $input.attr('data-channel'), parseFloat($input.val()));
        });
        // what is seldom set is behind the dots: of a channel, and of what goes out
        $panel.on('click', '.openwebrx-mixer-more', function() {
            $(this).closest('.openwebrx-mixer-channel, .openwebrx-mixer-line').toggleClass('open');
        });
        $panel.on('click', '.openwebrx-mixer-open', function() {
            var frequency = parseInt($(this).closest('.openwebrx-mixer-channel').attr('data-frequency'));
            if (Zones.open[frequency]) delete Zones.open[frequency]; else Zones.open[frequency] = true;
            Zones.send();
        });
        $panel.on('click', '.openwebrx-mixer-reset', function() {
            var frequency = parseInt($(this).closest('.openwebrx-mixer-channel').attr('data-frequency'));
            var mix = Zones.mix();
            delete mix.levels[frequency];
            delete mix.squelch[frequency];
            delete Zones.open[frequency];
            Zones.saveMix(mix);
            Zones.send();
        });
    }
};

$(function() {
    Mixer.init();
});
