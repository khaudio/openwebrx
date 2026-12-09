function DemodulatorPanel(el) {
    var self = this;
    self.el = el;
    self.demodulator = null;
    self.mode = null;
    self.squelchMargin = 10;
    self.initialParams = {};

    var displayEl = el.find('.webrx-actual-freq')
    this.tuneableFrequencyDisplay = displayEl.tuneableFrequencyDisplay();
    displayEl.on('frequencychange', function(event, freq) {
        var demod = self.getDemodulator();
        var delta = demod.get_modulation() === 'cw'? UI.getCwOffset() : 0;
        demod.set_offset_frequency(freq - self.center_freq - delta);
    });

    this.mouseFrequencyDisplay = el.find('.webrx-mouse-freq').frequencyDisplay();

    Modes.registerModePanel(this);
    el.on('click', '.openwebrx-demodulator-button', function() {
        var modulation = $(this).data('modulation');
        if (modulation) {
            if (self.mode && self.mode.type === 'digimode' && self.mode.underlying.indexOf(modulation) >= 0) {
                // keep the mode, just switch underlying modulation
                self.setMode(self.mode.modulation, modulation)
            } else {
                self.setMode(modulation);
            }
        } else {
            self.disableDigiMode();
        }
    });
    el.on('change', '.openwebrx-secondary-demod-listbox', function() {
        var value = $(this).val();
        if (value === 'none') {
            self.disableDigiMode();
        } else {
            self.setMode(value);
        }
    });
    el.on('click', '.openwebrx-squelch-auto', function() {
        if (!self.squelchAvailable()) return;
        if (self.inZones()) {
            // back to what it is if nobody sets it
            Mixer.change('margin', Zones.USUAL.margin);
            return;
        }
        el.find('.openwebrx-squelch-slider').val(getLogSmeterValue(smeter_level) + self.getSquelchMargin());
        self.updateSquelch();
    });
    el.on('change', '.openwebrx-squelch-slider', function() {
        self.updateSquelch();
    });
    window.addEventListener('hashchange', function() {
        self.onHashChange();
    });
};

DemodulatorPanel.prototype.render = function() {
    var analogModes = Modes.getModes()
        .filter(function(m){ return m.type === 'analog'; });

    // a button for what works wherever one tunes to a signal of its kind. What only works where the
    // receiver has been set up for it is kept in the list, where long names have room, too.
    // Zones is the first of them. It is about all of the band, where the others are about where one
    // is tuned to, and on a phone the buttons are a row that is moved sideways: the last of them is
    // the furthest away.
    var first = function(m){ return m.modulation === 'zones' ? 0 : 1; };
    var normalModes = analogModes.filter(function(m){ return m.button; })
        .map(function(m, i){ return [m, i]; })
        .sort(function(a, b){ return (first(a[0]) - first(b[0])) || (a[1] - b[1]); })
        .map(function(pair){ return pair[0]; });
    var listedModes = analogModes.filter(function(m){ return !m.button; });

    var digiModes = Modes.getModes()
        .filter(function(m){ return m.type === 'digimode'; })
        .sort(function(a, b){ return a.name.localeCompare(b.name) });

    var option = function(m) {
        return '<option value="' + m.modulation + '">' + m.name + '</option>';
    };
    var group = function(label, modes) {
        return '<optgroup label="' + label + '">' + modes.map(option).join('') + '</optgroup>';
    };

    var html = []

    var buttons = normalModes.map(function(m){
        return $(
            '<div ' +
                'class="openwebrx-button openwebrx-demodulator-button" ' +
                'data-modulation="' + m.modulation + '" ' +
                'id="openwebrx-button-' + m.modulation + '" r' +
            '>' + m.name + '</div>'
        );
    });

    var $modegrid = $('<div class="openwebrx-modes-grid"></div>');
    $modegrid.append.apply($modegrid, buttons);
    html.push($modegrid);

    html.push($(
        '<div class="openwebrx-panel-line openwebrx-panel-flex-line">' +
            '<div class="openwebrx-button openwebrx-demodulator-button openwebrx-button-dig">DIG</div>' +
            '<select class="openwebrx-secondary-demod-listbox">' +
                '<option value="none"></option>' +
                // the first are listened to in place of what the buttons offer, the others decode next to it
                (listedModes.length
                    ? group('Digital voice', listedModes) + group('Decoders', digiModes)
                    : digiModes.map(option).join('')) +
            '</select>' +
        '</div>'
    ));

    this.el.find(".openwebrx-modes").html(html);
};

DemodulatorPanel.prototype.setMode = function(requestedModulation, underlyingModulation) {
    var mode = Modes.findByModulation(requestedModulation);
    if (!mode) {
        return;
    }

    if (this.mode === mode && this.underlyingModulation === underlyingModulation) {
        return;
    }

    var modulation;
    if (mode.type !== 'digimode') {
        // analog modes have no underlying modulation
        underlyingModulation = undefined;
        modulation = mode.modulation;
    } else if (underlyingModulation) {
        // use given underlying modulation
        modulation = underlyingModulation;
    } else if (mode.underlying.indexOf(this.underlyingModulation) >= 0) {
        // use current underlying modulation if it fits
        modulation = underlyingModulation = this.underlyingModulation;
    } else if (this.mode && mode.underlying.indexOf(this.mode.modulation) >= 0) {
        // use current mode modulation if it fits
        modulation = underlyingModulation = this.mode.modulation;
    } else {
        // use mode's default underlying modulation
        modulation = underlyingModulation = mode.underlying[0];
    }

    var current = this.collectParams();
    if (this.demodulator) {
        current.offset_frequency = this.demodulator.get_offset_frequency();
        current.squelch_level = this.demodulator.getSquelch();
    }

    this.stopDemodulator();
    this.demodulator = new Demodulator(current.offset_frequency, modulation);
    this.demodulator.setSquelch(current.squelch_level);

    var self = this;
    var updateFrequency = function(freq) {
        var delta = self.demodulator.get_modulation() === 'cw'? UI.getCwOffset() : 0;
        self.tuneableFrequencyDisplay.setFrequency(self.center_freq + freq + delta);
        self.updateHash();
    };
    this.demodulator.on("frequencychange", updateFrequency);
    updateFrequency(this.demodulator.get_offset_frequency());
    var updateSquelch = function(squelch) {
        if (modulation === 'zones') {
            self.showSquelch();
        } else {
            self.el.find('.openwebrx-squelch-slider')
                .attr({min: -150, max: 0})
                .val(squelch)
                .attr('title', 'Squelch (' + squelch + ' dB)');
        }
        self.updateHash();
    };
    this.demodulator.on('squelchchange', updateSquelch);
    updateSquelch(this.demodulator.getSquelch());

    if (mode.type === 'digimode') {
        this.demodulator.set_secondary_demod(mode.modulation);
        var uMode = Modes.findByModulation(underlyingModulation);
        var bandpass = mode.bandpass || (uMode && uMode.bandpass);
        if (bandpass) {
            this.demodulator.setBandpass(bandpass);
        } else {
            this.demodulator.disableBandpass();
        }
        var ifRate = mode.ifRate || (uMode && uMode.ifRate);
        this.demodulator.setIfRate(ifRate);
    } else {
        this.demodulator.set_secondary_demod(false);
    }

    // which zones to listen to has to be known before the mode is
    if (modulation === 'zones') Zones.send();
    this.demodulator.start();
    this.mode = mode;
    this.underlyingModulation = underlyingModulation;

    // where to go back to from what is picked from the list
    var listenedTo = Modes.findByModulation(modulation);
    if (listenedTo && listenedTo.type === 'analog' && listenedTo.button) {
        this.lastButton = modulation;
    }

    this.updateButtons();
    this.updatePanels();
    this.updateHash();
    // the slider says something else while many channels are listened to, and there is a mixer then
    updateSquelch(this.demodulator.getSquelch());
    Mixer.available(modulation === 'zones');
};

DemodulatorPanel.prototype.disableDigiMode = function() {
    var modulation = this.getDemodulator().get_modulation();
    var mode = Modes.findByModulation(modulation);
    // a decoder works on what a button has set, and that stays. A mode from the list is what is listened
    // to itself, and some decoders work on nothing one could listen to: back to the last button then.
    if (!mode || !mode.button) {
        modulation = this.lastButton || 'nfm';
    }
    this.setMode(modulation);
};

DemodulatorPanel.prototype.updatePanels = function() {
    var modulation = this.getDemodulator().get_secondary_demod();
    $('#openwebrx-panel-digimodes').attr('data-mode', modulation);
    var mode = Modes.findByModulation(modulation);
    toggle_panel("openwebrx-panel-digimodes", modulation && (!mode || mode.secondaryFft));
    // WSJT-X modes share the same panel
    toggle_panel("openwebrx-panel-wsjt-message", ['ft8', 'wspr', 'jt65', 'jt9', 'ft4', 'fst4', 'fst4w', "q65", "msk144"].indexOf(modulation) >= 0);
    // Aeronautic modes share the same panel
    toggle_panel("openwebrx-panel-hfdl-message", ['hfdl', 'vdl2', 'acars', 'uat'].indexOf(modulation) >= 0);
    // Packet modes share the same panel
    toggle_panel("openwebrx-panel-packet-message", ['packet', 'ais', 'lora-aprs', 'sonde-rs41', 'sonde-mts01', 'sonde-m10', 'sonde-m20', 'sonde-dfm9', 'sonde-dfm17'].indexOf(modulation) >= 0);
    // ISM modes share the same panel
    toggle_panel("openwebrx-panel-ism-message", ['ism', 'wmbus'].indexOf(modulation) >= 0);
    // Skimmer modes share the same panel
    toggle_panel("openwebrx-panel-skimmer-message", ['cwskimmer', 'rttyskimmer'].indexOf(modulation) >= 0);
    // These modes come with their own panels
    ['js8', 'page', 'pocsag', 'sstv', 'fax', 'dsc', 'adsb', 'meshtastic'].forEach(function(m) {
        toggle_panel('openwebrx-panel-' + m + '-message', modulation === m);
    });

    modulation = this.getDemodulator().get_modulation();
    var showing = 'openwebrx-panel-metadata-' + MetaPanel.nameFor(modulation);
    var metaPanels = $(".openwebrx-meta-panel");
    metaPanels.each(function (_, p) {
        toggle_panel(p.id, p.id === showing && !p.classList.contains('disabled'));
    });
    metaPanels.metaPanel().each(function() {
        this.clear();
    });
};

DemodulatorPanel.prototype.getDemodulator = function() {
    return this.demodulator;
};

DemodulatorPanel.prototype.collectParams = function() {
    var defaults = {
        offset_frequency: 0,
        squelch_level: -150,
        mod: 'nfm'
    }
    return $.extend(new Object(), defaults, this.validateInitialParams(this.initialParams), this.transformHashParams(this.parseHash()));
};

DemodulatorPanel.prototype.startDemodulator = function() {
    var params = this.collectParams();

    if ("magic_key" in params)
        this.setMagicKey(params.magic_key);

    if (Modes.initComplete() && this.center_freq)
        this._apply(params);
};

DemodulatorPanel.prototype.stopDemodulator = function() {
    if (!this.demodulator) {
        return;
    }
    this.demodulator.stop();
    this.demodulator = null;
    this.mode = null;
}

DemodulatorPanel.prototype._apply = function(params) {
    if (params.secondary_mod) {
        this.setMode(params.secondary_mod, params.mod)
    } else {
        this.setMode(params.mod);
    }
    this.getDemodulator().set_offset_frequency(params.offset_frequency);
    this.getDemodulator().setSquelch(params.squelch_level);
    this.updateButtons();
};

DemodulatorPanel.prototype.setInitialParams = function(params) {
    $.extend(this.initialParams, params);
};

DemodulatorPanel.prototype.resetInitialParams = function() {
    this.initialParams = {};
};

DemodulatorPanel.prototype.setMagicKey = function(key) {
    this.magic_key = key;
};

DemodulatorPanel.prototype.getMagicKey = function() {
    return this.magic_key;
};

DemodulatorPanel.prototype.onHashChange = function() {
    this._apply(this.transformHashParams(this.parseHash()));
};

DemodulatorPanel.prototype.transformHashParams = function(params) {
    var ret = {
        mod: params.mod
    };
    if (typeof(params.secondary_mod) !== 'undefined') ret.secondary_mod = params.secondary_mod;
    if (typeof(params.offset_frequency) !== 'undefined') ret.offset_frequency = params.offset_frequency;
    if (typeof(params.sql) !== 'undefined') ret.squelch_level = parseInt(params.sql);
    if (typeof(params.key) !== 'undefined') ret.magic_key = params.key;
    return ret;
};

DemodulatorPanel.prototype.squelchAvailable = function () {
    return this.mode && this.mode.squelch;
}

DemodulatorPanel.prototype.updateButtons = function() {
    var $buttons = this.el.find(".openwebrx-demodulator-button");
    $buttons.removeClass("highlighted").removeClass('same-mod');
    var demod = this.getDemodulator()
    if (!demod) return;
    this.el.find('[data-modulation=' + demod.get_modulation() + ']').addClass("highlighted");
    var secondary_demod = demod.get_secondary_demod()
    var listenedTo = Modes.findByModulation(demod.get_modulation());
    if (!secondary_demod && listenedTo && listenedTo.type === 'analog' && !listenedTo.button) {
        // a mode that has no button: the list is where it was picked, and where it shows
        this.el.find(".openwebrx-button-dig").addClass("highlighted");
        this.el.find('.openwebrx-secondary-demod-listbox').val(listenedTo.modulation);
    } else if (secondary_demod) {
        this.el.find(".openwebrx-button-dig").addClass("highlighted");
        this.el.find('.openwebrx-secondary-demod-listbox').val(secondary_demod);
        var mode = Modes.findByModulation(secondary_demod);
        if (mode) {
            var self = this;
            mode.underlying.filter(function(m) {
                return m !== demod.get_modulation();
            }).forEach(function(m) {
                self.el.find('[data-modulation=' + m + ']').addClass('same-mod')
            });
        }
    } else {
        this.el.find('.openwebrx-secondary-demod-listbox').val('none');
    }
    var squelch_disabled = !this.squelchAvailable();
    this.el.find('.openwebrx-squelch-slider').prop('disabled', squelch_disabled);
    this.el.find('.openwebrx-squelch-auto')[squelch_disabled ? 'addClass' : 'removeClass']('disabled');
}

DemodulatorPanel.prototype.setCenterFrequency = function(center_freq) {
    var me = this;
    if (me.centerFreqTimeout) {
        clearTimeout(me.centerFreqTimeout);
        me.centerFreqTimeout = false;
    }
    this.centerFreqTimeout = setTimeout(function() {
        me.stopDemodulator();
        me.center_freq = center_freq;
        me.startDemodulator();
        me.centerFreqTimeout = false;
    }, 50);
};

DemodulatorPanel.prototype.parseHash = function() {
    if (!window.location.hash) {
        return {};
    }
    var params = window.location.hash.substring(1).split(",").map(function(x) {
        var harr = x.split('=');
        return [harr[0], harr.slice(1).join('=')];
    }).reduce(function(params, p){
        params[p[0]] = p[1];
        return params;
    }, {});

    return this.validateHash(params);
};

DemodulatorPanel.prototype.validateHash = function(params) {
    var self = this;
    params = Object.keys(params).filter(function(key) {
        if (key == 'freq' || key == 'mod' || key == 'secondary_mod' || key == 'sql') {
            return params.freq && Math.abs(params.freq - self.center_freq) <= bandwidth / 2;
        }
        return true;
    }).reduce(function(p, key) {
        p[key] = params[key];
        return p;
    }, {});

    if (params['freq']) {
        params['offset_frequency'] = params['freq'] - self.center_freq;
        delete params['freq'];
    }

    return params;
};

DemodulatorPanel.prototype.validateInitialParams = function(params) {
    return Object.fromEntries(
        Object.entries(params).filter(function(a) {
            if (a[0] == "offset_frequency") {
                return Math.abs(a[1]) <= bandwidth / 2;
            }
            return true;
        })
    );
};

DemodulatorPanel.prototype.updateHash = function() {
    var demod = this.getDemodulator();
    if (!demod) return;
    var self = this;
    window.location.hash = $.map({
        freq: demod.get_offset_frequency() + self.center_freq,
        mod: demod.get_modulation(),
        secondary_mod: demod.get_secondary_demod(),
        sql: demod.getSquelch(),
        key: self.magic_key
    }, function(value, key){
        if (typeof(value) === 'undefined' || value === false || value === '')
            return undefined;
        else
            return key + '=' + value;
    }).filter(function(v) {
        return !!v;
    }).join(',');
};

DemodulatorPanel.prototype.inZones = function() {
    return !!this.mode && this.mode.modulation === 'zones';
};

// Many channels at once: the receiver finds the noise, and what the slider says is how far over it
// a channel has to stand to open. That is a number of its own, kept with what is set at the mixer,
// and not the level a single channel is given.
DemodulatorPanel.prototype.showSquelch = function() {
    var margin = Zones.mix().margin;
    this.el.find('.openwebrx-squelch-slider')
        .attr({min: 0, max: 30})
        .val(margin)
        .attr('title', 'Threshold: a channel opens ' + margin + ' dB over the noise');
};

DemodulatorPanel.prototype.updateSquelch = function() {
    if (this.inZones()) {
        Mixer.change('margin', parseInt(this.el.find(".openwebrx-squelch-slider").val()));
        return;
    }
    var sliderValue = parseInt(this.el.find(".openwebrx-squelch-slider").val());
    var demod = this.getDemodulator();
    if (demod) demod.setSquelch(sliderValue);
};

DemodulatorPanel.prototype.setSquelchMargin = function(margin) {
    if (typeof(margin) === 'undefined' || this.squelchMargin == margin) return;
    this.squelchMargin = margin;
};

DemodulatorPanel.prototype.getSquelchMargin = function() {
    return this.squelchMargin;
};

DemodulatorPanel.prototype.setMouseFrequency = function(freq) {
    this.mouseFrequencyDisplay.setFrequency(freq);
};

DemodulatorPanel.prototype.setTuningPrecision = function(precision) {
    this.tuneableFrequencyDisplay.setTuningPrecision(precision);
    this.mouseFrequencyDisplay.setTuningPrecision(precision);
};

$.fn.demodulatorPanel = function(){
    if (!this.data('panel')) {
        this.data('panel', new DemodulatorPanel(this));
    }
    return this.data('panel');
};
