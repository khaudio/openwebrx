//
// User Interface functions
//

function UI() {}

// We start with these values
UI.theme = 'default';
UI.theme0 = 'default';
UI.wfTheme = null;
UI.frame = false;
UI.opacity = 100;
UI.volume = -1;
UI.volumeMuted = -1;
UI.nrThreshold = -20;
UI.nrEnabled = false;
UI.wheelSwap = false;
UI.spectrum = false;
UI.bandplan = false;
UI.cwOffset = null;
UI.opacityBump = false;
UI.opBumped = null;
UI.waterfall = true;
UI.free = false;
UI.bandMoves = false;
// Whether the receiver lets listeners make its band wider and narrower
UI.rateChanges = false;

// Foldable UI sections and their initial states
UI.sections = {
    'modes'   : true,
    'controls': true,
    'gain'    : false,
    'settings': false,
    'display' : true
};

// Load UI settings from local storage.
UI.loadSettings = function() {
    this.setTheme(LS.has('ui_theme')? LS.loadStr('ui_theme') : this.theme0);
    this.setOpacity(LS.has('ui_opacity')? LS.loadInt('ui_opacity') : 100);
    this.toggleOpacity(LS.has('ui_opacityBump')? LS.loadBool('ui_opacityBump') : false);
    this.toggleCrossFreq(LS.has('ui_crossfreq')? LS.loadBool('ui_crossfreq') : false);
    this.loadTags();
    this.toggleFrame(LS.has('ui_frame')? LS.loadBool('ui_frame') : false);
    this.toggleWheelSwap(LS.has('ui_wheel')? LS.loadBool('ui_wheel') : false);
    this.toggleBandplan(LS.has('ui_bandplan')? LS.loadBool('ui_bandplan') : false);
    this.loadVisualization();
    this.toggleFree(LS.has('ui_free')? LS.loadBool('ui_free') : false);
    this.setWfTheme(LS.has('wf_theme')? LS.loadStr('wf_theme') : 'default');
    this.setNR(LS.has('nr_threshold')? LS.loadInt('nr_threshold') : 0);
    this.toggleNR(LS.has('nr_enabled')? LS.loadBool('nr_enabled') : false);

    // Toggle UI sections
    for (section in this.sections) {
        var id = 'openwebrx-section-' + section;
        var el = document.getElementById(id);
        if (el) this.toggleSection(el,
            LS.has(id)? LS.loadBool(id) : this.sections[section]
        );
    }
};

// Load audio settings from local storage.
UI.loadAudioSettings = function() {
    // Must have running audio engine
    if (!audioEngine.isStarted()) return;

    // Get volume and mute
    var volume = LS.has('volume')? LS.loadInt('volume') : 100;
    var muted  = LS.has('volumeMuted')? LS.loadInt('volumeMuted') : -1;
    if (muted >= 0) {
        if (this.volumeMuted >= 0) {
            this.volumeMuted = muted;
        } else {
            this.volume = muted;
            this.toggleMute(true);
        }
    } else {
        if (this.volumeMuted < 0) {
            this.setVolume(volume);
        } else {
            this.volumeMuted = volume;
            this.toggleMute(false);
        }
    }
}

//
// Floating message bubble
//

UI.showBubble = function(message) {
    var $bubble = $('#openwebrx-message-bubble');
    if ($bubble) {
        $bubble.html(message);
        $bubble.show();
        $bubble.addClass('shown');
        if (this.bubbleTimeout) {
            clearTimeout(this.bubbleTimeout);
            this.bubbleTimeout = null;
        }
        this.bubbleTimeout = setTimeout(() => {
            $bubble.one('transitionend', () => { $bubble.hide(); });
            $bubble.removeClass('shown');
            this.bubbleTimeout = null;
        }, 3000);
    }
};

//
// Modulation Controls
//

UI.getDemodulatorPanel = function() {
    return $('#openwebrx-panel-receiver').demodulatorPanel();
};

UI.getDemodulator = function() {
    return this.getDemodulatorPanel().getDemodulator();
}

UI.getModulation = function() {
    var demod = this.getDemodulator();
    var mode1 = demod? demod.get_secondary_demod() : null;
    var mode2 = demod? demod.get_modulation() : null;
    return !!mode1? mode1 : !mode2? '' : mode2;
};

UI.getUnderlying = function() {
    var demod = this.getDemodulator();
    var mode1 = demod? demod.get_secondary_demod() : null;
    var mode2 = demod? demod.get_modulation() : null;
    return !mode1? '' : !mode2? '' : mode2;
};

UI.setModulation = function(mode, underlying) {
    this.getDemodulatorPanel().setMode(mode, underlying);
};

//
// Frequency Controls
//

UI.getCwOffset = function() {
    // If no value cached yet...
    if (this.cwOffset == null) {
        // First, try getting CW bandpass from local storage
        var bp = this.loadBandpass('cw');
        // If no saved bandpass, try getting the default one
        if (!bp) {
            var mode = Modes.findByModulation('cw');
            bp = mode? mode.bandpass : null;
        }
        // Center offset within bandpass, if present, else assume 800Hz
        this.cwOffset = bp? Math.round((bp.low_cut + bp.high_cut) / 2) : 800;
    }

    // Return cached value
    return this.cwOffset;
};

UI.getCwBandpass = function() {
    var cwOffset = this.getCwOffset();
    return { low_cut: cwOffset - 100, high_cut: cwOffset + 100 };
};

UI.getOffsetFrequency = function(x) {
    return this.getFrequency(x) - center_freq;
};

UI.getFrequency = function(x) {
    if (typeof(x) === 'undefined') {
        // When in CW mode, offset by 800Hz
        var delta = this.getModulation() === 'cw'? this.getCwOffset() : 0;
        // No argument: return currently tuned frequency
        var demod = this.getDemodulator();
        return demod? demod.get_offset_frequency() + center_freq + delta : 0;
    } else {
        // Pointer position: return frequency under pointer
        x = x / canvas_container.clientWidth;
        x = center_freq + (bandwidth * x) - (bandwidth / 2);
        return Utils.snapFrequency(x, tuning_step);
    }
};

UI.setOffsetFrequency = function(offset) {
    return this.setFrequency(center_freq + offset);
};

UI.setFrequency = function(freq, snap = true) {
    // When in CW mode, offset by 800Hz
    var delta = this.getModulation() === 'cw'? this.getCwOffset() : 0;
    // Snap frequency to the tuning step
    if (snap) freq = Utils.snapFrequency(freq, tuning_step);
    // Tune to the frequency offset
    var demod = this.getDemodulator();
    return demod? demod.set_offset_frequency(freq - delta - center_freq) : false;
};

UI.tuneBookmark = function(b) {
    // Bookmark must have frequency and modulation
    if (!b || !b.frequency || !b.modulation) return false;

    //console.log("TUNE: " + b.name + " at " + b.frequency + ": " + b.modulation);

    // Tune to the bookmark frequency, do not snap
    UI.setModulation(b.modulation, b.underlying);
    UI.setFrequency(b.frequency, false);

    // Show bookmark name in a bubble
    UI.showBubble(
        '<div style="text-align:center;">' + b.name +
        (!b.description? '' : '<div style="font-size:75%;">' + b.description + '</div>') +
        '</div>'
    );

    // Done
    return true;
};

//
// Volume Controls
//

// Set audio volume in 0..150 range.
UI.setVolume = function(x) {
    // Must have running audio engine
    if (!audioEngine.isStarted()) return;

    x = Math.min(150, Math.max(0, Math.round(parseFloat(x))));
    if (this.volume != x) {
        this.volume = x;
        LS.save('volume', x);
        $('#openwebrx-panel-volume').val(x)
        if (audioEngine) {
            // Map 0-150 to -55..+5db gain
            gain = x > 0? Math.pow(10, ((x / 2.5) - 55) / 20) : 0;
            audioEngine.setVolume(gain);
        }
    }
};

// Toggle audio muting.
UI.toggleMute = function(on) {
    // Must have running audio engine
    if (!audioEngine.isStarted()) return;

    // If no argument given, toggle mute
    var toggle = typeof(on) === 'undefined';
    var $muteButton = $('.openwebrx-mute-button');
    var $volumePanel = $('#openwebrx-panel-volume');

    if ((this.volumeMuted >= 0) && (toggle || !on)) {
        this.setVolume(this.volumeMuted);
        this.volumeMuted = -1;
        $muteButton.removeClass('muted');
        $volumePanel.prop('disabled', false);
        LS.save('volumeMuted', this.volumeMuted);
    } else if (toggle || on) {
        this.volumeMuted = this.volume;
        this.setVolume(0);
        $muteButton.addClass('muted');
        $volumePanel.prop('disabled', true);
        LS.save('volumeMuted', this.volumeMuted);
    }
};

//
// Bandpass Controls
//

// Clear saved bandpasses
UI.resetAllBandpasses = function() {
    // Get current frequency
    var freq = this.getFrequency();

    // Delete all saved bandpass data
    Modes.getModes().forEach(function(mode, i) {
        LS.delete('bp-' + mode.modulation);
    });

    // Reset current bandpass to default
    var mode = Modes.findByModulation(this.getModulation());
    var bp = mode? mode.bandpass : null;
    if (bp) this.getDemodulator().setBandpass(bp);

    // Clear cached CW offset
    this.cwOffset = null;

    // Update current frequency (may shift in CW mode)
    this.setFrequency(freq, false);
};

// Set bandpass for given modulation.
UI.saveBandpass = function(mode, low, high, width) {
    // Get current frequency
    var cwFreq = mode === 'cw'? this.getFrequency() : null;

    // Save new bandpass boundaries: for the service that is tuned to, if there is one
    var bp = { low_cut: low, high_cut: high };
    LS.save('bp-' + mode + (width ? '@' + width.key : ''), JSON.stringify(bp));

    // If changing CW bandpass...
    if (cwFreq != null) {
        // Clear cached CW offset
        this.cwOffset = null;
        // Current CW frequency has shifted
        this.setFrequency(cwFreq, false);
    }
};

// Get saved bandpass for given modulation.
UI.loadBandpass = function(mode, width) {
    // Load bandpass from storage as needed: for the service that is tuned to, if there is one
    try {
        var bp = JSON.parse(LS.loadStr('bp-' + mode + (width ? '@' + width.key : '')));
        return bp && typeof(bp.low_cut) === 'number' && typeof(bp.high_cut) === 'number' ? bp : null;
    } catch (e) {
        return null;
    }
};

//
// How wide the channels of a service are (owrx.widths): what the receiver says of the services
// in the band it receives. A filter starts at that width where it is tuned into one of them.
//

UI.widths = [];

// SAM is AM to a filter
UI.widthMode = function(mode) {
    return mode === 'sam' ? 'am' : mode;
};

// The receiver has said which services there are in the band. What is tuned to follows.
UI.setWidths = function(entries) {
    this.widths = Array.isArray(entries) ? entries : [];
    var demodulator = this.getDemodulator();
    if (demodulator) demodulator.followWidth();
};

// the entry a frequency is in for a mode: a single channel before a range, a narrow range first
UI.widthAt = function(mode, frequency) {
    mode = this.widthMode(mode);
    var NEAR = 1500;
    var found = null, span = Infinity;
    this.widths.forEach(function(w) {
        if (w.mode !== mode) return;
        var holds = w.channels
            ? w.channels.some(function(c) { return Math.abs(frequency - c) <= NEAR; })
            : frequency >= w.low && frequency <= w.high;
        var s = w.channels ? 0 : w.high - w.low;
        if (holds && s < span) {
            found = w;
            span = s;
        }
    });
    return found;
};

// What the filter is in a service: what a listener set there, or the service's own width.
UI.bandpassFor = function(mode, width) {
    var bp = this.loadBandpass(mode, width);
    if (bp) return bp;
    return {low_cut: -Math.round(width.width / 2), high_cut: Math.round(width.width / 2)};
};

//
// Noise Reduction Controls
//

// Set noise reduction threshold in decibels.
UI.setNR = function(x) {
    x = Math.round(parseFloat(x));
    if (this.nrThreshold != x) {
        this.nrThreshold = x;
        LS.save('nr_threshold', x);
        $('#openwebrx-panel-nr').attr('title', 'Noise reduction level (' + x + ' dB)').val(x);
        this.updateNR();
    }
};

// Toggle noise reduction function.
UI.toggleNR = function(on) {
    var $nrPanel = $('#openwebrx-panel-nr');

    // If no argument given, toggle NR
    this.nrEnabled = !!(typeof(on)==='undefined'? $nrPanel.prop('disabled') : on);

    LS.save('nr_enabled', this.nrEnabled);
    $nrPanel.prop('disabled', !this.nrEnabled);
    this.updateNR();
}

// Send changed noise reduction parameters to the server.
UI.updateNR = function() {
    ws.send(JSON.stringify({
        'type': 'connectionproperties',
        'params': {
            'nr_enabled': this.nrEnabled,
            'nr_threshold': this.nrThreshold
        }
    }));
}

//
// Audio Recording Controls
//

UI.toggleRecording = function(on) {
    // If no argument given, toggle audio recording
    var toggle = typeof(on) === 'undefined';

    var $recButton = $('.openwebrx-record-button');

    if ($recButton.is(':visible')) {
        if (audioEngine.recording && (toggle || !on)) {
            audioEngine.stopRecording();
            $recButton.css('animation-name', '');
        } else if (toggle || on) {
            audioEngine.startRecording();
            $recButton.css('animation-name', 'openwebrx-record-animation');
        }
    }
};

//
// Scanner Controls
//

UI.toggleScanner = function(on) {
    // If no argument given, toggle scanner
    if (typeof(on) === 'undefined') on = !scanner.isRunning();

    // Do not change scanner state if not needed
    if (scanner.isRunning() == on) return;

    // The scanner finds signals in what the waterfall and the spectrum
    // are drawn from, which is not sent while neither is shown
    if (on && !this.waterfall && !this.spectrum) {
        this.showBubble('The scanner needs Visualization, which is switched off.');
        return;
    }

    // Start or stop scanner as needed
    if (on) scanner.start(); else scanner.stop();

    // Get current scanner state
    on = scanner.isRunning();

    // Update UI elements
    var $scanButton = $('.openwebrx-squelch-auto');
    $scanButton.css('animation-name', on? 'openwebrx-scan-animation' : '');
    if (on) {
        $scanButton.addClass('highlighted');
    } else {
        $scanButton.removeClass('highlighted');
    }
};

//
// Look & Feel Controls
//

UI.toggleSection = function(el, on) {
    // If no argument given, toggle section
    var toggle = typeof(on) === 'undefined';

    var next_el = el.nextElementSibling;
    if (next_el) {
        if ((next_el.classList.contains('closed')) && (toggle || on)) {
            el.innerHTML = el.innerHTML.replace('\u25B4', '\u25BE');
            next_el.classList.remove('closed');
            LS.save(el.id, true);
        } else if (toggle || !on) {
            el.innerHTML = el.innerHTML.replace('\u25BE', '\u25B4');
            next_el.classList.add('closed');
            LS.save(el.id, false);
        }
    }
};

//
// Visualization: the waterfall and the spectrum
//
// What the receiver sees of the band is shown two ways, as the waterfall
// and as the spectrum, and both are drawn from the same data. That data
// is nearly all of what a listener is sent, so with neither shown the
// receiver is told not to send it: that is the point of this on a phone,
// and on a slow line. "Visualization" is the two together. It is on
// while either is on; switched off, both go; switched on again, what was
// on when it was last on comes back. What reads the data besides the
// eye goes with it: the scanner, and tuning to the next signal.
//

// Whether this browser has the waterfall switched on. It has, unless somebody switched it off.
UI.wantsWaterfall = function() {
    return LS.has('ui_waterfall')? LS.loadBool('ui_waterfall') : true;
};

// Whether this browser has the spectrum switched on. It has not, unless somebody switched it on.
UI.wantsSpectrum = function() {
    return LS.has('ui_spectrum')? LS.loadBool('ui_spectrum') : false;
};

// What this browser was left with: both are set at once, since setting
// one stores the other as it is at that moment.
UI.loadVisualization = function() {
    this.setVisualization(this.wantsWaterfall(), this.wantsSpectrum());
};

// Show the waterfall, or do without it
UI.toggleWaterfall = function(on) {
    // If no argument given, toggle waterfall
    if (typeof(on) === 'undefined') on = !this.waterfall;
    this.setVisualization(on, this.spectrum);
};

// Show or hide spectrum display
UI.toggleSpectrum = function(on) {
    // If no argument given, toggle spectrum
    if (typeof(on) === 'undefined') on = !this.spectrum;
    this.setVisualization(this.waterfall, on);
};

// Both at once: off, or back to what was on when it was last on
UI.toggleVisualization = function(on) {
    var shown = this.waterfall || this.spectrum;
    // If no argument given, toggle visualization
    if (typeof(on) === 'undefined') on = !shown;

    if (!on) {
        this.setVisualization(false, false);
    } else if (shown) {
        // It is on already; the switches may not say so
        this.setVisualization(this.waterfall, this.spectrum);
    } else {
        // The waterfall, if this browser has never had either
        var last = LS.has('ui_visualization')? LS.loadStr('ui_visualization') : 'w';
        var spectrum = last.indexOf('s') >= 0;
        this.setVisualization(last.indexOf('w') >= 0 || !spectrum, spectrum);
    }
};

UI.setVisualization = function(wf, sp) {
    wf = !!wf;
    sp = !!sp;

    var shown = this.waterfall || this.spectrum;
    var show = wf || sp;
    var cleared = this.waterfall && !wf;

    this.waterfall = wf;
    this.spectrum = sp;
    LS.save('ui_waterfall', wf);
    LS.save('ui_spectrum', sp);
    // What comes back when it is switched on again
    if (show) LS.save('ui_visualization', (wf? 'w' : '') + (sp? 's' : ''));

    $('#openwebrx-visualization-checkbox').prop('checked', show);
    $('#openwebrx-waterfall-checkbox').prop('checked', wf);
    $('#openwebrx-spectrum-checkbox').prop('checked', sp);
    $('body').toggleClass('openwebrx-waterfall-off', !wf)
        .toggleClass('openwebrx-visualization-off', !show);
    if (spectrum) spectrum.toggle(sp);

    // What is on the page is of a moment that is over
    if (cleared) waterfall_clear();

    if (shown && !show) {
        // Nothing arrives any more for these to read
        if (scanner && scanner.isRunning()) this.toggleScanner(false);
        wf_data = null;
    }

    if (shown !== show) this.sendWaterfall();
};

// Tell the receiver whether this listener looks at what the waterfall
// and the spectrum are drawn from. Every connection is told anew: a
// receiver takes a new one to want it.
UI.sendWaterfall = function() {
    if (typeof(ws) === 'undefined' || !ws || ws.readyState !== 1) return;
    ws.send(JSON.stringify({
        'type': 'waterfall',
        'params': { 'on': this.wantsWaterfall() || this.wantsSpectrum() }
    }));
};

// Take the band along when the view is moved past an edge of it ("Free").
// The band is the receiver's, so this moves it for everybody who listens,
// and does so only where the receiver lets listeners move its band.
UI.toggleFree = function(on) {
    // If no argument given, toggle
    if (typeof(on) === 'undefined') on = !this.free;

    this.free = !!on;
    LS.save('ui_free', this.free);
};

// Whether moving past an edge of the band takes the band along
UI.movesBand = function() {
    // Its switch is on the page Tune of a phone. A browser that switched it on there and opens
    // the page of a desk would move the band for everybody with nothing on the page to say so.
    return this.free && this.bandMoves && !!(window.Phone && Phone.active);
};

// Show or hide bandplan display
UI.toggleBandplan = function(on) {
    // If no argument given, toggle bandplan
    if (typeof(on) === 'undefined') on = !this.bandplan;

    if (this.bandplan != on) {
        this.bandplan = on;
        LS.save('ui_bandplan', on);
        $('#openwebrx-bandplan-checkbox').attr('checked', on);
        if (bandplan) bandplan.toggle(on);
    }
};

// Show or hide frame around receiver and other panels.
UI.toggleFrame = function(on) {
    // If no argument given, toggle frame
    if (typeof(on) === 'undefined') on = !this.frame;

    if (this.frame != on) {
        this.frame = on;
        LS.save('ui_frame', on);
        $('#openwebrx-frame-checkbox').attr('checked', on);

        var border = on ? '2px solid white' : '2px solid transparent';
        $('#openwebrx-panel-receiver').css( 'border', border);
        $('#openwebrx-dialog-bookmark').css('border', border);
        $('#openwebrx-dialog-search-bookmarks').css('border', border);
//        $('#openwebrx-digimode-canvas-container').css('border', border);
//        $('.openwebrx-message-panel').css('border', border);
//        $('.openwebrx-plugin-window').css('border', border);
    }
};

// Show or hide crosshair pointer with frequency
UI.toggleCrossFreq = function(on) {
    // Get current crosshair frequency display
    var $freq = $('.webrx-cross-freq');

    // If no argument given, toggle frame
    if (typeof(on) === 'undefined') on = $freq.length == 0;

    // If setting changed...
    if (($freq.length > 0) != on) {
        $('#openwebrx-crossfreq-checkbox').attr('checked', on);
        LS.save('ui_crossfreq', on);

        // What watches the pointer goes with the setting: switched on and off and on again, it
        // was bound once more every time, and what had been bound before went on running on a
        // display that had been taken off the page.
        $('#webrx-canvas-container').off('.crossfreq');

        // Remove crosshair display when disabling
        if (!on) {
            $freq.remove();
        } else {
            $freq = $('<div class="webrx-cross-freq"></div>').appendTo('body');

            $("#webrx-canvas-container").on("mousedown.crossfreq mouseup.crossfreq mouseleave.crossfreq", () => {
                $freq.hide();
            }).on('mousemove.crossfreq', (e) => {
                // If mouse button pressed, it is dragging, cannot display.
                // A finger is not a pointer that hovers (touch_made_mouse): it showed this while
                // the band was moved, over whatever lay there, and left it behind where the finger
                // went up, since a finger that goes up is no mouseleave. Mouseup hides it too, so
                // that nothing stays on the page that no pointer is on.
                if (!e.buttons && !window.touch_made_mouse) {
                    var x = get_relative_x(e) / canvas_container.clientWidth;
                    x = center_freq + (bandwidth * x) - (bandwidth / 2);
                    $freq.text(Utils.printFreq(Math.round(x)));
                    $freq.show();
                    $freq.css({
                        'left': (e.pageX + 5) + 'px',
                        'top': (e.pageY + 5) + 'px'
                    });
                }
            });
        }
    }
};

// Get current mouse wheel function
UI.getWheelSwap = function() {
    return this.wheelSwap;
};

// Set mouse wheel function (zooming when swapped)
UI.toggleWheelSwap = function(on) {
    // If no argument given, toggle wheel swap
    if (typeof(on) === 'undefined') on = !this.wheelSwap;

    if (this.wheelSwap != on) {
        this.wheelSwap = on;
        LS.save('ui_wheel', on);
        $('#openwebrx-wheel-checkbox').attr('checked', on);
    }
};

// Set user interface opacity in 10..100% range.
UI.setOpacity = function(x) {
    // Limit opacity to 10..100% range
    x = x<10? 10 : x>100? 100 : x;

    if (this.opacity != x) {
        this.opacity = x;
        LS.save('ui_opacity', x);
        $('.openwebrx-panel, .openwebrx-plugin-window').css('opacity', x / 100);
        $('#openwebrx-opacity-slider')
            .attr('title', 'Opacity (' + Math.round(x) + '%)')
            .val(x);
    }
};

// Set temporary user interface 100% opacity bump.
UI.toggleOpacity = function(on) {
    if (typeof(on) === 'undefined') on = !this.opacityBump;

    if (this.opacityBump != on) {
        this.opacityBump = on;
        LS.save('ui_opacityBump', on);
        var $bumpButton = $('.openwebrx-opacity-button');
        if (on) {
            $bumpButton.addClass('bumped');
            this.bumpOpacity();
        } else {
            $bumpButton.removeClass('bumped');
            $('.openwebrx-panel').css('opacity', this.opacity / 100);
        }
    }
};

// Bump user interface opacity to 100%, for a while.
UI.bumpOpacity = function() {
    if (this.opacityBump && this.opBumped === null && this.opacity < 100) {
        // Bump opacity to 100%
        $('.openwebrx-panel, .openwebrx-plugin-window').css('opacity', 1);
        // Return back to transparency after a while
        this.opBumped = setTimeout(function(that) {
            $('.openwebrx-panel, .openwebrx-plugin-window').css('opacity', that.opacity / 100);
            that.opBumped = null;
        }, 3000, this);
    }
};

// Set initial user interface theme.
UI.setDefaultTheme = function(theme) {
    this.theme0 = theme;
};

// Set user interface theme.
UI.setTheme = function(theme) {
    // Do not set twice
    if (this.theme === theme) return;

    // Save current theme name
    this.theme = theme;
    LS.save('ui_theme', theme);

    // Set selector
    var lb = $('#openwebrx-themes-listbox');
    lb.val(theme);

    // Use the initial theme if not provided with one
    if (!theme) theme = this.theme0;

    // Remove existing theme
    var opts = lb[0].options;
    for(j=0 ; j<opts.length ; j++) {
        $('body').removeClass('theme-' + opts[j].value);
    }
    $('body').removeClass('has-theme');

    // Apply new theme
    if (theme && (theme != '') && (theme != 'default')) {
        $('body').addClass('theme-' + theme);
        $('body').addClass('has-theme');
    }

    // The theme that is actually showing, which is the default
    // theme of the receiver if the user has not picked one
    var colorsBefore = this.getDefaultWfColors();
    this.activeTheme = theme;

    // A theme may bring waterfall colors of its own. Those take
    // the place of the default colors for as long as it is in use.
    var colors = this.getDefaultWfColors();
    if ((this.wfTheme === 'default') && (colors !== colorsBefore)) {
        Waterfall.setTheme(colors);
        // What is on the waterfall has been drawn in the colors of the
        // other theme, and would stay around like that for a while
        waterfall_clear();
    }

    // A theme may also have a say in the color of the browser's own
    // bars, which is what phones draw around the page
    var chrome = window.getComputedStyle(document.body).getPropertyValue('--theme-chrome').trim();
    $('meta[name=theme-color]').attr('content', chrome || '#222');
};

// Get the colors that the default waterfall theme stands for right now.
UI.getDefaultWfColors = function() {
    return this.themeWfColors[this.activeTheme] || this.wfThemes['default'];
};

// Set waterfall color theme.
UI.setWfTheme = function(theme) {
    // Theme name must be valid
    if (!(theme in this.wfThemes)) return;

    // Do not set twice
    if (this.wfTheme === theme) return;

    // Save current theme name
    this.wfTheme = theme;
    LS.save('wf_theme', theme);

    // Set selector
    $('#openwebrx-wf-themes-listbox').val(theme);

    // Set new colors in the waterfall
    Waterfall.setTheme(theme === 'default'? this.getDefaultWfColors() : this.wfThemes[theme]);
};

// Set default waterfall color theme.
UI.setDefaultWfTheme = function(colors) {
    // Update default waterfall theme with new colors
    this.wfThemes['default'] = colors;

    // If default theme currently used, update waterfall
    if (this.wfTheme === 'default') {
        Waterfall.setTheme(this.getDefaultWfColors());
    }
};

// Waterfall colors of the user interface themes that have some. A
// waterfall in all the colors of the rainbow would not go with a theme
// that is all about a single one, and the waterfall is most of the page.
// From nothing to a strong signal, they go from black through the color
// of the theme to a lighter shade of it.
//
// The same colors are in owrx/waterfall.py, for the waterfall themes
// of the same names that a receiver can be given in its settings.
// test/test_themes.py checks that the two agree.
UI.themeWfColors = {
    'phosphor-green'  : [0x000000, 0x002B0B, 0x006B1B, 0x00B830, 0x00FF41, 0xC4FFCE],
    'phosphor-red'    : [0x000000, 0x2E0300, 0x6E0A04, 0xC01A10, 0xFF3B30, 0xFFA595],
    'phosphor-yellow' : [0x000000, 0x2B2300, 0x6B5700, 0xB89608, 0xFFD21F, 0xFFF2B8],
    'phosphor-blue'   : [0x000000, 0x06182B, 0x103C6B, 0x2A72B8, 0x4DA6FF, 0xCFE6FF],
    'phosphor-white'  : [0x000000, 0x242424, 0x5C5C5C, 0xA3A3A3, 0xE6E6E6, 0xFFFFFF]
};

// Waterfall color themes
UI.wfThemes = {
    'default' : [0x000000, 0xFFFFFF],
    'phosphor-green'  : UI.themeWfColors['phosphor-green'],
    'phosphor-red'    : UI.themeWfColors['phosphor-red'],
    'phosphor-yellow' : UI.themeWfColors['phosphor-yellow'],
    'phosphor-blue'   : UI.themeWfColors['phosphor-blue'],
    'phosphor-white'  : UI.themeWfColors['phosphor-white'],
    'teejeez' : [0x000000, 0x0000FF, 0x00FFFF, 0x00FF00, 0xFFFF00, 0xFF0000, 0xFF00FF, 0xFFFFFF],
    'ha7ilm'  : [0x000000, 0x2E6893, 0x69A5D0, 0x214B69, 0x9DC4E0, 0xFFF775, 0xFF8A8A, 0xB20000],
    'ocean'   : [0x000000, 0x000965, 0x00E0FF, 0x2EFF00, 0xFFEC00, 0xFF0000],
    'eclipse' : [
        0x000020, 0x000030, 0x000050, 0x000091, 0x1E90FF, 0xFFFFFF, 0xFFFF00, 0xFE6D16,
        0xFF0000, 0xC60000, 0x9F0000, 0x750000, 0x4A0000
    ],
    'wave'    : [
        0x020817, 0x061A38, 0x0B3B78, 0x0869B6, 0x1596D4, 0x7DD3ED, 0xF2F3E4, 0xF5D33A,
        0xF58A24, 0xE93D2F, 0xA91428, 0xD91F2F, 0xFFE7C2
    ],
    'turbo'   : [
        0x30123B, 0x311542, 0x33184A, 0x341B51, 0x351E58, 0x36215F, 0x372466, 0x38266C,
        0x392973, 0x3A2C79, 0x3B2F80, 0x3C3286, 0x3D358B, 0x3E3891, 0x3E3A97, 0x3F3D9C,
        0x4040A2, 0x4043A7, 0x4146AC, 0x4248B1, 0x424BB6, 0x434EBA, 0x4351BF, 0x4453C3,
        0x4456C7, 0x4559CB, 0x455BCF, 0x455ED3, 0x4561D7, 0x4663DA, 0x4666DD, 0x4669E1,
        0x466BE4, 0x466EE7, 0x4671E9, 0x4673EC, 0x4676EE, 0x4678F1, 0x467BF3, 0x467DF5,
        0x4680F7, 0x4682F9, 0x4685FA, 0x4587FC, 0x458AFD, 0x448CFE, 0x448FFE, 0x4391FF,
        0x4294FF, 0x4196FF, 0x3F99FF, 0x3E9BFF, 0x3D9EFE, 0x3BA1FD, 0x3AA3FD, 0x38A6FB,
        0x36A8FA, 0x35ABF9, 0x33ADF7, 0x31B0F6, 0x2FB2F4, 0x2DB5F2, 0x2CB7F0, 0x2AB9EE,
        0x28BCEC, 0x26BEEA, 0x25C0E7, 0x23C3E5, 0x21C5E2, 0x20C7E0, 0x1FC9DD, 0x1DCCDB,
        0x1CCED8, 0x1BD0D5, 0x1AD2D3, 0x19D4D0, 0x18D6CD, 0x18D8CB, 0x18DAC8, 0x17DBC5,
        0x17DDC3, 0x17DFC0, 0x18E0BE, 0x18E2BB, 0x19E3B9, 0x1AE5B7, 0x1BE6B4, 0x1DE8B2,
        0x1EE9AF, 0x20EAAD, 0x22ECAA, 0x24EDA7, 0x27EEA4, 0x29EFA1, 0x2CF09E, 0x2FF19B,
        0x32F298, 0x35F394, 0x38F491, 0x3CF58E, 0x3FF68B, 0x43F787, 0x46F884, 0x4AF980,
        0x4EFA7D, 0x51FA79, 0x55FB76, 0x59FC73, 0x5DFC6F, 0x61FD6C, 0x65FD69, 0x69FE65,
        0x6DFE62, 0x71FE5F, 0x75FF5C, 0x79FF59, 0x7DFF56, 0x80FF53, 0x84FF50, 0x88FF4E,
        0x8BFF4B, 0x8FFF49, 0x92FF46, 0x96FF44, 0x99FF42, 0x9CFE40, 0x9FFE3E, 0xA2FD3D,
        0xA4FD3B, 0xA7FC3A, 0xAAFC39, 0xACFB38, 0xAFFA37, 0xB1F936, 0xB4F835, 0xB7F835,
        0xB9F634, 0xBCF534, 0xBFF434, 0xC1F334, 0xC4F233, 0xC6F033, 0xC9EF34, 0xCBEE34,
        0xCEEC34, 0xD0EB34, 0xD2E934, 0xD5E835, 0xD7E635, 0xD9E435, 0xDBE236, 0xDDE136,
        0xE0DF37, 0xE2DD37, 0xE4DB38, 0xE6D938, 0xE7D738, 0xE9D539, 0xEBD339, 0xEDD139,
        0xEECF3A, 0xF0CD3A, 0xF1CB3A, 0xF3C93A, 0xF4C73A, 0xF5C53A, 0xF7C33A, 0xF8C13A,
        0xF9BF39, 0xFABD39, 0xFABA38, 0xFBB838, 0xFCB637, 0xFCB436, 0xFDB135, 0xFDAF35,
        0xFEAC34, 0xFEA933, 0xFEA732, 0xFEA431, 0xFFA12F, 0xFF9E2E, 0xFF9C2D, 0xFF992C,
        0xFE962B, 0xFE932A, 0xFE9028, 0xFE8D27, 0xFD8A26, 0xFD8724, 0xFC8423, 0xFC8122,
        0xFB7E20, 0xFB7B1F, 0xFA781E, 0xF9751C, 0xF8721B, 0xF86F1A, 0xF76C19, 0xF66917,
        0xF56616, 0xF46315, 0xF36014, 0xF25D13, 0xF05B11, 0xEF5810, 0xEE550F, 0xED530E,
        0xEB500E, 0xEA4E0D, 0xE94B0C, 0xE7490B, 0xE6470A, 0xE4450A, 0xE34209, 0xE14009,
        0xDF3E08, 0xDE3C07, 0xDC3A07, 0xDA3806, 0xD83606, 0xD63405, 0xD43205, 0xD23105,
        0xD02F04, 0xCE2D04, 0xCC2B03, 0xCA2903, 0xC82803, 0xC62602, 0xC32402, 0xC12302,
        0xBF2102, 0xBC1F01, 0xBA1E01, 0xB71C01, 0xB41B01, 0xB21901, 0xAF1801, 0xAC1601,
        0xAA1501, 0xA71401, 0xA41201, 0xA11101, 0x9E1001, 0x9B0F01, 0x980D01, 0x950C01,
        0x920B01, 0x8E0A01, 0x8B0901, 0x880801, 0x850701, 0x810602, 0x7E0502, 0x7A0402
    ]
};

//
// Tags on bookmarks: which sets of them this browser draws on the band
//
// A receiver with a few hundred bookmarks draws a few hundred flags over its scale. Every bookmark
// carries at least one tag (owrx.tags: its own, or the one its place in the band plan says), and a
// listener switches tags off. A bookmark is drawn while any of its tags is on, so one disappears
// only when nothing on the page wants it, and a bookmark that belongs to two things does not go
// away with one of them.
//
// Which tags are off is this listener's own, like what they have picked and muted, and is kept by
// their browser; the bookmarks themselves are the receiver's. What is off is said where the
// bookmarks are read, with a count, so that a thin band never reads as a receiver that lost them.
//

// the tags this browser has switched off, by name
UI.tagsOff = [];
// every tag of the bookmarks the receiver has sent for this band, with how many carry it
UI.tagCounts = {};

// Whether the switches themselves are shown. Closed to begin with: a band may hold a dozen
// services, and the section they stand in is already as tall as a window can take. What is
// switched off is said on the line that opens them, so the state is read without opening it.
UI.tagListOpen = false;

UI.toggleTagList = function(open) {
    if (typeof(open) === 'undefined') open = !this.tagListOpen;
    this.tagListOpen = !!open;
    LS.save('ui_bm_tags_open', this.tagListOpen);
    this.renderTags();
};

UI.loadTags = function() {
    this.tagListOpen = LS.has('ui_bm_tags_open')? LS.loadBool('ui_bm_tags_open') : false;
    var off = [];
    try {
        if (LS.has('ui_bm_tags_off')) off = JSON.parse(LS.loadStr('ui_bm_tags_off')) || [];
    } catch (e) { off = []; }
    this.tagsOff = Array.isArray(off)? off.filter(function(t) { return typeof t === 'string'; }) : [];
};

// What a bookmark is shown under. The receiver tags its own; the two sets the page makes itself
// are tagged by where they come from, which is what somebody would switch off about them.
UI.bookmarkTags = function(b) {
    if (b && Array.isArray(b.tags) && b.tags.length) return b.tags;
    if (b && b.source === 'dial_frequencies') return ['Band plan'];
    if (b && b.source === 'local') return ['Mine'];
    return ['Other'];
};

UI.tagHidden = function(tag) {
    return this.tagsOff.indexOf(tag) >= 0;
};

// Shown while any of its tags is shown
UI.bookmarkShown = function(b) {
    var off = this.tagsOff;
    if (!off.length) return true;
    return this.bookmarkTags(b).some(function(t) { return off.indexOf(t) < 0; });
};

UI.toggleTag = function(tag, on) {
    if (typeof(on) === 'undefined') on = this.tagHidden(tag);
    var off = this.tagsOff.filter(function(t) { return t !== tag; });
    if (!on) off.push(tag);
    this.setTagsOff(off);
};

// Everything back, which is the way out of having switched too much off
UI.showAllTags = function() {
    this.setTagsOff([]);
};

UI.setTagsOff = function(off) {
    this.tagsOff = off;
    LS.save('ui_bm_tags_off', JSON.stringify(off));
    // the flags over the scale, the list beside them, and the switches themselves
    if (typeof(bookmarks) !== 'undefined' && bookmarks) bookmarks.render();
    if (typeof(Phone) !== 'undefined' && Phone.renderBookmarks) {
        Phone.renderBookmarks();
        // the bar for all of the band carries the same bookmarks
        if (Phone.band && Phone.band.marks) Phone.band.marks();
    }
    this.renderTags();
};

// What the receiver has in this band, which is what there is to switch: counted whenever the
// bookmarks change, since a band that does not hold a service has nothing to say about it.
UI.countTags = function(all) {
    var counts = {};
    var self = this;
    (all || []).forEach(function(b) {
        self.bookmarkTags(b).forEach(function(t) {
            counts[t] = (counts[t] || 0) + 1;
        });
    });
    this.tagCounts = counts;
    this.renderTags();
};

// The tags in the band, in order, with how many bookmarks each has and whether it is on
UI.tagList = function() {
    var self = this;
    return Object.keys(this.tagCounts).sort().map(function(t) {
        return {name: t, count: self.tagCounts[t], on: !self.tagHidden(t)};
    });
};

// How many bookmarks of this band are not drawn
UI.tagsHiddenCount = function() {
    var self = this;
    var n = 0;
    var all = (typeof(bookmarks) !== 'undefined' && bookmarks)? bookmarks.allBookmarks() : [];
    all.forEach(function(b) { if (!self.bookmarkShown(b)) n++; });
    return n;
};

// The switches, where this layout has them. The page of a desk has them on its Display section;
// the layout for phones makes its own out of the same list (Phone.renderTags).
UI.renderTags = function() {
    var $box = $('#openwebrx-bookmark-tags');
    // Nothing to choose where everything in the band is one thing: then there are no switches at
    // all, not switches that are there but not shown.
    var many = this.tagList().length > 1;
    if ($box.length) {
        var list = many? this.tagList() : [];
        $box.empty();
        list.forEach(function(t) {
            var $line = $('<div class="openwebrx-panel-line openwebrx-panel-subline"></div>');
            var $label = $('<label class="openwebrx-checkbox"></label>');
            var $box2 = $('<input type="checkbox">').prop('checked', t.on).on('change', function() {
                UI.toggleTag(t.name, this.checked);
            });
            $label.append($box2, document.createTextNode(' ' + t.name + ' (' + t.count + ')'));
            $line.append($label);
            $box.append($line);
        });
    }
    $('.openwebrx-bookmark-tags-line').toggle(many);
    $('#openwebrx-bookmark-tags').toggle(many && this.tagListOpen);
    $('.openwebrx-tags-caret').html(this.tagListOpen? '&blacktriangledown;' : '&blacktriangleright;');
    var hidden = this.tagsHiddenCount();
    $('.openwebrx-tags-hidden').text(hidden? hidden + ' hidden' : '').toggle(!!hidden);
    $('.openwebrx-tags-all').toggle(!!hidden);
    if (typeof(Phone) !== 'undefined' && Phone.renderTags) Phone.renderTags();
};
