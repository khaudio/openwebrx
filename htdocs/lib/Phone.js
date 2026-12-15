// The receiver page, laid out for a phone.
//
// On a desk the page shows everything at once, on panels that float over the waterfall. On a
// phone that is small type and controls no finger can get hold of. This lays the same page out
// anew before the receiver's code starts: what the receiver is on at the top, the waterfall, and
// under it the controls, one page of them at a time (Tune, Channels, Mixer, Gain, Display), as
// tall as they are wanted. The stylesheet is css/phone.css, and all of it hangs on the class
// "ph" of the document, which is set here or not.
//
// The controls are the ones the receiver's code knows, moved to where a finger gets to them.
// None is copied, so what they do is what they did. They stay inside the panels they were in:
// the code of those panels listens for them there.
//
// Where the layout has to know what the receiver's code has just done, it runs after the
// function that did it ("after" below), and the rest of the code knows nothing of the layout.
// A function that is followed and is no longer there is said in Phone.problems, which
// devtools/phone_check.js and test/test_phone.py look at.
//
// What is the layout's own is kept under names that start with "ph-".
var Phone = {
    // Which layout this browser has chosen: 'auto', 'mobile' or 'desktop'. On the page they are
    // called Mobile and Desktop; in here the one for a small touch screen is the phone's, which is
    // what this file and its stylesheet are named after. What a browser stored before they were
    // renamed, and an address that asks for one by the old name, still say the same thing.
    KEY: 'ui_layout',
    NAMES: {mobile: 'mobile', phone: 'mobile', desktop: 'desktop', desk: 'desktop'},
    active: false,
    problems: [],

    page: 'tune',
    back: 'tune',
    detent: 'half',
    detentBack: 'half',
    list: 'now',
    mixer: false,
    now: false,

    PAGES: ['tune', 'channels', 'mixer', 'gain', 'display', 'more'],
    DETENTS: ['peek', 'half', 'full'],

    choice: function() {
        try {
            return Phone.NAMES[localStorage.getItem(Phone.KEY)] || 'auto';
        } catch (e) {
            return 'auto';
        }
    },

    // A phone is something that is touched and is small. A tablet is touched too, and has room
    // for the page of a desk: it gets that unless somebody chooses otherwise.
    isPhone: function() {
        var coarse = !!(window.matchMedia && window.matchMedia('(pointer: coarse)').matches);
        return coarse && Math.min(screen.width, screen.height) <= 600;
    },

    wanted: function() {
        // For a look at the other one without choosing it: ?layout=mobile, ?layout=desktop.
        // The names they had before, phone and desk, are taken as well.
        var asked = /[?&]layout=(mobile|desktop|phone|desk)\b/.exec(location.search);
        var choice = asked ? Phone.NAMES[asked[1]] : Phone.choice();
        return choice === 'auto' ? Phone.isPhone() : choice === 'mobile';
    },

    // somebody picks a layout: it is what the page is built as, so the page is loaded anew
    choose: function(choice) {
        try {
            if (Phone.NAMES[choice]) localStorage.setItem(Phone.KEY, Phone.NAMES[choice]);
            else localStorage.removeItem(Phone.KEY);
        } catch (e) { /* not kept, then */ }
        // without what may have asked for one of the two in the address, which would go before this
        if (/[?&]layout=/.test(location.search)) location.replace(location.pathname + location.hash);
        else location.reload();
    },

    // Called from the head of the page, after its stylesheets and what it says about the screen:
    // what of that is different on a phone. Before anything is drawn, so that nothing flickers.
    head: function() {
        if (!Phone.active) return;
        // What a theme is, is said in css/phone.css for this layout. The stylesheet of the
        // themes paints the page of the desk, and a good part of it is in the way here.
        var themes = document.getElementById('openwebrx-css-themes');
        if (themes && themes.parentNode) themes.parentNode.removeChild(themes);
        // drawn at its own size, up to the edges of the screen, and nothing zooms the page as a whole
        var viewport = document.querySelector('meta[name=viewport]');
        if (viewport) {
            viewport.setAttribute('content', 'width=device-width, initial-scale=1, maximum-scale=1, '
                + 'user-scalable=no, viewport-fit=cover, interactive-widget=overlays-content');
        }
        // added to the Home Screen of an iPhone, it opens without the bars of the browser
        [['apple-mobile-web-app-capable', 'yes'], ['mobile-web-app-capable', 'yes'],
            ['apple-mobile-web-app-status-bar-style', 'black-translucent']].forEach(function(pair) {
            var meta = document.createElement('meta');
            meta.setAttribute('name', pair[0]);
            meta.setAttribute('content', pair[1]);
            document.head.appendChild(meta);
        });
    },

    store: {
        get: function(key, fallback) {
            try {
                var value = localStorage.getItem('ph-' + key);
                return value === null ? fallback : JSON.parse(value);
            } catch (e) {
                return fallback;
            }
        },
        set: function(key, value) {
            try { localStorage.setItem('ph-' + key, JSON.stringify(value)); } catch (e) { /* not kept, then */ }
        }
    },

    problem: function(text) {
        Phone.problems.push(text);
        console.warn('phone: ' + text);
    },

    // runs something of ours after a function of the page has run
    after: function(object, name, then) {
        var original = object && object[name];
        if (typeof(original) !== 'function') {
            Phone.problem('the page has no ' + name + ' to follow');
            return;
        }
        object[name] = function() {
            var result = original.apply(this, arguments);
            try {
                then.apply(this, arguments);
            } catch (e) {
                Phone.problem('after ' + name + ': ' + e);
            }
            return result;
        };
    },

    inZones: function() {
        try {
            var panel = UI.getDemodulatorPanel();
            return !!panel && panel.inZones();
        } catch (e) {
            return false;
        }
    },

    // what the line is called that says how wide the band of the receiver is
    RATE: 'Sample rate',

    // -72 dB, with a minus that is one
    dB: function(value) {
        return (value < 0 ? '\u2212' + Math.abs(value) : String(value)) + ' dB';
    },

    say: function(text) {
        UI.showBubble($('<div>').text(text).html());
    }
};

Phone.active = Phone.wanted();
if (Phone.active) document.documentElement.classList.add('ph');

// ------------------------------------------------------------------ pages, and how tall they are

Phone.setDetent = function(name, keep) {
    if (Phone.DETENTS.indexOf(name) < 0) name = 'half';
    Phone.detent = name;
    document.body.setAttribute('data-ph-detent', name);
    var deck = document.getElementById('openwebrx-panels-container');
    if (deck) deck.style.height = '';
    if (keep !== false) Phone.store.set('detent', name);
    // the bar for all of the band is not there behind controls that take all of the page
    if (Phone.band.bar) Phone.band.later();
};

Phone.setPage = function(name) {
    if (Phone.PAGES.indexOf(name) < 0 || (name === 'mixer' && !Phone.mixer)) name = 'tune';
    if (name !== 'more' && Phone.page === 'more') {
        // back from More, which is as tall as the page: as tall as it was before
        Phone.setDetent(Phone.detentBack, false);
    }
    if (name === 'more' && Phone.page !== 'more') {
        Phone.back = Phone.page;
        Phone.detentBack = Phone.detent;
        Phone.setDetent('full', false);
        $('.ph-more-button').removeClass('alert');
    }
    Phone.page = name;
    document.body.setAttribute('data-ph-page', name);
    $('.ph-tabs button').each(function() {
        $(this).toggleClass('active', this.getAttribute('data-page') === name);
    });
    $('.ph-more-button').toggleClass('active', name === 'more');
    // the receiver says what the meters of the mixer show only while somebody looks at them
    Mixer.show(name === 'mixer');
    if (name !== 'more') Phone.store.set('page', name);
    if (name === 'tune') Phone.showModeInView();
};

Phone.setList = function(name) {
    Phone.list = name === 'bookmarks' ? 'bookmarks' : 'now';
    document.body.setAttribute('data-ph-list', Phone.list);
    $('.ph-seg button[data-list]').each(function() {
        $(this).toggleClass('active', this.getAttribute('data-list') === Phone.list);
    });
};

// Which of the receiver's panels are shown is the receiver's to say: the zones while the mode is
// Zones, who is talking while a decoder runs, what a decoder has read. Next to the bookmarks,
// that is what the page Channels has.
Phone.nowChanged = function() {
    var has = $('#openwebrx-panels-container-left > .openwebrx-panel').filter(function() {
        return this.style.display !== 'none';
    }).length > 0;
    if (has && !Phone.now) Phone.setList('now');
    Phone.now = has;
    document.body.setAttribute('data-ph-now', has ? '1' : '0');
    $('.ph-seg [data-list=now]').text(Phone.inZones() ? 'Zones' : 'Decoded');
};

// ------------------------------------------------------------------ the shell

Phone.shell = function() {
    var $page = $('#webrx-page-container');
    var $deck = $('#openwebrx-panels-container');
    var $left = $('#openwebrx-panels-container-left');

    // What the receiver is on. What is touched is large: the frequency, the profile, the dots.
    // What is only read is small, and stands under the frequency.
    $page.prepend(
        '<div class="ph-top">' +
            '<div class="ph-now">' +
                '<button type="button" class="ph-freq" aria-label="Frequency. Touch to enter one.">' +
                    '<span class="ph-freq-n">\u2013</span><span class="ph-freq-u">MHz</span>' +
                '</button>' +
                '<div class="ph-sub"><span class="ph-mode"></span><span class="ph-level"></span></div>' +
            '</div>' +
            '<label class="ph-profile"><span class="ph-profile-name"></span></label>' +
            '<button type="button" class="ph-more-button" aria-label="More"><i class="ph-badge"></i></button>' +
            '<div class="ph-smeter"><i></i></div>' +
        '</div>');
    $('.ph-profile').append($('#openwebrx-sdr-profiles-listbox').attr('aria-label', 'Profile'));
    $('.ph-level').append($('#openwebrx-smeter-db'));

    $deck.prepend('<div class="ph-handle" role="button" tabindex="0" aria-label="Make the controls taller or shorter"><i></i></div>');
    $deck.append('<div class="ph-box ph-mixer-box"></div><div class="ph-box ph-more-box"></div>');
    $('.ph-mixer-box').append($('#openwebrx-panel-mixer'));
    Phone.band.build();

    // The mixer stands next to the channels: both are about the channels of the zones, and
    // whoever is at one of the two is often on the way to the other. It is there while the mode
    // is Zones, and what comes after it moves along for that.
    $page.append(
        '<nav class="ph-tabs">' +
            '<button type="button" data-page="tune">Tune</button>' +
            '<button type="button" data-page="channels">Channels</button>' +
            '<button type="button" data-page="mixer" hidden>Mixer</button>' +
            '<button type="button" data-page="gain">Gain</button>' +
            '<button type="button" data-page="display">Display</button>' +
        '</nav>');

    // ---- Channels: what the mode shows, and the bookmarks
    $left.prepend(
        '<div class="ph-seg">' +
            '<button type="button" data-list="now">Zones</button>' +
            '<button type="button" data-list="bookmarks">Bookmarks</button>' +
        '</div>');
    $left.append(
        '<div class="ph-bookmarks">' +
            '<div class="ph-bm-tools">' +
                '<input type="search" class="ph-bm-filter" placeholder="Find a bookmark" aria-label="Find a bookmark" autocomplete="off" autocapitalize="off" spellcheck="false">' +
                '<button type="button" class="ph-chip ph-bm-add">Add</button>' +
            '</div>' +
            '<div class="ph-bm-tags" hidden></div>' +
            '<div class="ph-bm-list"></div>' +
            '<p class="ph-empty ph-bm-none" hidden></p>' +
        '</div>');

    // ---- More: what is not set while listening. The links are those of the header.
    var link = function(target, fallback) {
        return $('.openwebrx-main-buttons a[target=' + target + ']').attr('href') || fallback;
    };
    var $more = $('.ph-more-box');
    $more.append(
        '<div class="ph-rx-name"></div><div class="ph-rx-desc"></div>' +
        '<div class="ph-links">' +
            '<a data-link="openwebrx-map" target="openwebrx-map">Map</a>' +
            '<a data-link="openwebrx-files" target="openwebrx-files">Files</a>' +
            '<a data-link="openwebrx-settings" target="openwebrx-settings">Settings</a>' +
            '<a data-link="openwebrx-help" target="openwebrx-help" rel="noopener">Help</a>' +
        '</div>' +
        '<div class="ph-row ph-record-row"><span class="ph-row-label">Recording</span></div>' +
        '<div class="ph-heading">Status</div>');
    $more.find('[data-link]').each(function() {
        var target = this.getAttribute('data-link');
        this.setAttribute('href', link(target, target.replace('openwebrx-', '')));
    });
    $more.find('.ph-record-row').append($('.openwebrx-record-button'));
    $more.append($('#openwebrx-panel-status'));
    $more.append('<div class="ph-heading">Log</div>');
    $more.append($('#openwebrx-panel-log'));
    $more.append($('#openwebrx-clock-utc'));
    // the panels that have a place of their own here are always there
    ['openwebrx-panel-mixer', 'openwebrx-panel-status', 'openwebrx-panel-log'].forEach(function(id) {
        var el = document.getElementById(id);
        if (el) el.style.display = '';
    });
};

// ------------------------------------------------------------------ all of the band, and moving it with nothing of it shown

// With neither the waterfall nor the spectrum shown, nothing was left to move the band by: a drag on
// the scale tunes. So the waterfall's place does not go altogether. What stays of it is the scale
// carried on downwards, which is moved, pinched and touched the way the waterfall is: it is the
// waterfall's own element, empty, that takes the touches, and what is drawn lies under it.
//
// Under that, or under the waterfall while that is shown, is a bar for all of the band with what
// is seen marked on it ("Overview" on the page Display, on unless somebody switches it off). The
// bar says that there is more to either side, and how much; it is moved itself, and has what makes
// the view wider and narrower at its ends, for a thumb that has no second finger.
Phone.band = {
    // the least that what is seen is wide on the bar, in pixels: it has to be got hold of
    LEAST: 40,
    ruler: null,
    bar: null,
    // whether the bar is wanted
    on: true,

    build: function() {
        var $waterfall = $('#webrx-canvas-background');
        $waterfall.prepend(
            '<div class="ph-ruler" aria-hidden="true">' +
                '<i class="ph-ruler-band"></i><i class="ph-ruler-pass"></i><i class="ph-ruler-tuned"></i>' +
            '</div>');
        $waterfall.after(
            '<div class="ph-overview-row">' +
                '<button type="button" class="ph-key" data-view="out" aria-label="Show more of the band">\u2212</button>' +
                '<div class="ph-overview" role="scrollbar" aria-orientation="horizontal" aria-valuemin="0" aria-valuemax="100" ' +
                        'aria-label="What is shown of the band" tabindex="0">' +
                    '<i class="ph-overview-marks"></i>' +
                    '<div class="ph-overview-window"><i></i></div>' +
                    '<i class="ph-overview-tuned"></i>' +
                    '<span class="ph-overview-from"></span><span class="ph-overview-to"></span>' +
                '</div>' +
                '<button type="button" class="ph-key" data-view="in" aria-label="Show less of the band, larger">+</button>' +
            '</div>');
        this.ruler = $waterfall.find('.ph-ruler')[0];
        this.bar = document.querySelector('.ph-overview');
        this.listen();
    },

    // The bar is there or it is not, wherever the page is at: that is what its switch says
    set: function(on, keep) {
        this.on = !!on;
        document.body.setAttribute('data-ph-overview', this.on ? '1' : '0');
        $('#ph-overview-checkbox').prop('checked', this.on);
        if (keep !== false) Phone.store.set('overview', this.on);
        this.later();
    },

    // drawn once the page has been laid out anew: what was not there has no size before that
    later: function() {
        var self = this;
        window.requestAnimationFrame(function() { self.draw(); });
    },

    // the scale carried on is there while nothing of the band is shown
    ruled: function() {
        return document.body.classList.contains('openwebrx-visualization-off');
    },

    // where the middle of what is seen is, in Hz from the middle of the band
    middle: function() {
        return get_visible_freq_range().center - center_freq;
    },

    // Puts the middle of what is seen there. What the band has no room for is kept, if the band
    // may be taken along, and asked of the receiver when the finger lets go.
    setView: function(rel) {
        var seen = get_visible_freq_range();
        if (!seen) return;
        var half = Math.max(0, (bandwidth - seen.bw) / 2);
        zoom_center_where = 0.5;
        zoom_center_rel = Math.max(-half, Math.min(half, rel));
        free_to(UI.movesBand() ? rel - zoom_center_rel : 0);
        free_redraw();
    },

    // Wider or narrower by a step, about what is tuned to: that is what somebody who listens
    // looks at. It was about the middle of what is seen, as a map's buttons have it, and a map
    // has nothing that is listened to. What is tuned to stays where it is on the screen, so that
    // nothing jumps as it gets wider or narrower; where it is not seen at all, or nothing is
    // tuned to, the middle of what is seen stays in the middle, as before. This is KiwiSDR's way.
    // A zoom never moves the band, which is everybody's: near an edge of the band what is seen
    // stops at the edge, and what is tuned to moves on the screen with it.
    zoom: function(out) {
        this.zoomTo(zoom_level + (out ? -1 : 1));
    },

    zoomTo: function(level) {
        if (level < 0 || level > zoom_levels.length - 1 || level === zoom_level) return;
        var seen = get_visible_freq_range();
        var tuned = this.tuned();
        var hz = tuned === null ? null : center_freq + tuned;
        if (!seen || !seen.bw || hz === null || hz < seen.start || hz > seen.end) {
            // not seen: about the middle of what is seen
            this.showAt(level, this.middle(), false);
            return;
        }
        // Where it is on the screen now is where it stays. What is seen is kept inside the band
        // by what works out where the view begins (zoom_calc), not here.
        zoom_level = level;
        zoom_center_rel = tuned;
        zoom_center_where = (hz - seen.start) / seen.bw;
        free_to(0);
        free_redraw();
    },

    // what is tuned to, in Hz from the middle of the band, or null
    tuned: function() {
        var demodulator = UI.getDemodulator();
        var offset = demodulator ? demodulator.get_offset_frequency() : null;
        return typeof(offset) === 'number' && isFinite(offset) ? offset : null;
    },

    // What is seen at one of the widths the page has, with its middle at a place of the band, in
    // Hz from the middle of the band. `past`: what the band has no room for is kept, to take the
    // band along; without it the view stays inside the band.
    showAt: function(level, rel, past) {
        level = Math.max(0, Math.min(zoom_levels.length - 1, level));
        var half = Math.max(0, (bandwidth - bandwidth / zoom_levels[level]) / 2);
        zoom_level = level;
        zoom_center_where = 0.5;
        zoom_center_rel = Math.max(-half, Math.min(half, rel));
        free_to(past ? rel - zoom_center_rel : 0);
        free_redraw();
    },

    draw: function() {
        if (!this.ruler || !bandwidth) return;
        var seen = get_visible_freq_range();
        if (!seen || !seen.bw) return;
        var demodulator = UI.getDemodulator();
        var tuned = demodulator ? center_freq + demodulator.get_offset_frequency() : null;
        if (this.ruled()) this.drawRuler(seen, demodulator, tuned);
        this.drawBar(seen, tuned);
    },

    // ---- the lines of the scale, carried on
    drawRuler: function(seen, demodulator, tuned) {
        var width = this.ruler.clientWidth;
        if (!width) return;
        var perHz = width / seen.bw;
        var at = function(hz) { return (hz - seen.start) * perHz; };

        // those that have a number all the way down, the others a little way
        var spacing = get_scale_mark_spacing(seen);
        var small = spacing.smallbw;
        var large = spacing.params.large_marker_per_hz;
        var first = function(step) { return at(Math.ceil(seen.start / step) * step); };
        var style = this.ruler.style;
        style.backgroundSize = (large * perHz) + 'px 100%, ' + (small * perHz) + 'px 16px';
        style.backgroundPosition = first(large) + 'px 0, ' + first(small) + 'px 0';

        // where the receiver looks: past its edges there is nothing to tune to
        var band = this.ruler.children[0];
        band.style.left = at(center_freq - bandwidth / 2) + 'px';
        band.style.width = (bandwidth * perHz) + 'px';

        // what is tuned to, and how wide it is
        var pass = this.ruler.children[1];
        var line = this.ruler.children[2];
        line.hidden = pass.hidden = tuned === null;
        if (tuned !== null) {
            var cut = demodulator.getBandpass ? demodulator.getBandpass() : null;
            var low = cut && typeof(cut.low_cut) === 'number' ? cut.low_cut : -1500;
            var high = cut && typeof(cut.high_cut) === 'number' ? cut.high_cut : 1500;
            line.style.transform = 'translateX(' + (at(tuned) - 1) + 'px)';
            pass.style.transform = 'translateX(' + at(tuned + low) + 'px)';
            pass.style.width = Math.max(2, (high - low) * perHz) + 'px';
        }
    },

    // ---- all of the band, and what is seen of it
    drawBar: function(seen, tuned) {
        var bar = this.bar;
        var long = bar.clientWidth;
        // not there: switched off, or behind controls that take all of the page
        if (!long) return;
        var from = center_freq - bandwidth / 2;
        var share = function(hz) { return (hz - from) / bandwidth; };
        var a = Math.max(0, Math.min(1, share(seen.start)));
        var b = Math.max(0, Math.min(1, share(seen.end)));
        var wide = Math.max(Math.min(this.LEAST, long), (b - a) * long);
        var left = Math.max(0, Math.min(long - wide, (a + b) / 2 * long - wide / 2));
        var win = bar.children[1];
        win.style.width = wide + 'px';
        win.style.transform = 'translateX(' + left + 'px)';
        bar.setAttribute('aria-valuenow', Math.round((a + b) / 2 * 100));
        var mark = bar.children[2];
        mark.hidden = tuned === null || share(tuned) < 0 || share(tuned) > 1;
        if (!mark.hidden) mark.style.transform = 'translateX(' + (share(tuned) * long - 1) + 'px)';
        var edge = function(hz) { return (hz / 1e6).toFixed(3).replace(/\.?0+$/, ''); };
        var ends = edge(from) + ' ' + edge(from + bandwidth);
        if (bar.getAttribute('data-ends') !== ends) {
            bar.setAttribute('data-ends', ends);
            bar.children[3].textContent = edge(from);
            bar.children[4].textContent = edge(from + bandwidth);
            this.marks();
        }
        $('.ph-overview-row [data-view=out]').prop('disabled', zoom_level <= 0);
        $('.ph-overview-row [data-view=in]').prop('disabled', zoom_level >= zoom_levels.length - 1);
    },

    // The bookmarks of the band, as lines along the bar: where in the band there is something to go to.
    marks: function() {
        if (!this.bar || !bandwidth) return;
        var from = center_freq - bandwidth / 2;
        var stops = [];
        Phone.bookmarkList.forEach(function(b) {
            // the bar is the band: a bookmark whose tags are all switched off is not on it either
            if (!UI.bookmarkShown(b)) return;
            var p = (b.frequency - from) / bandwidth * 100;
            if (!(p >= 0 && p <= 100)) return;
            p = p.toFixed(3) + '%';
            stops.push('transparent calc(' + p + ' - 1px)', 'var(--ph-muted) calc(' + p + ' - 1px)',
                'var(--ph-muted) calc(' + p + ' + 1px)', 'transparent calc(' + p + ' + 1px)');
        });
        this.bar.children[0].style.backgroundImage = stops.length ? 'linear-gradient(to right, ' + stops.join(', ') + ')' : 'none';
    },

    listen: function() {
        var self = this;
        var bar = this.bar;
        var drag = null;
        // where on the band, in Hz from its middle, a place on the bar is
        var relAt = function(x) {
            var r = bar.getBoundingClientRect();
            return ((x - r.left) / r.width - 0.5) * bandwidth;
        };
        bar.addEventListener('pointerdown', function(e) {
            if ((e.pointerType === 'mouse' && e.button !== 0) || !bandwidth) return;
            var win = bar.children[1].getBoundingClientRect();
            // a touch beside what is seen brings it there, and it follows the finger from there
            if (e.clientX < win.left || e.clientX > win.right) self.setView(relAt(e.clientX));
            drag = {id: e.pointerId, x: e.clientX, from: self.middle(), width: bar.getBoundingClientRect().width};
            bar.classList.add('held');
            try { bar.setPointerCapture(e.pointerId); } catch (err) { /* gone already */ }
            e.preventDefault();
        });
        bar.addEventListener('pointermove', function(e) {
            if (!drag || e.pointerId !== drag.id) return;
            self.setView(drag.from + (e.clientX - drag.x) / drag.width * bandwidth);
        });
        var end = function(e) {
            if (!drag || e.pointerId !== drag.id) return;
            drag = null;
            bar.classList.remove('held');
            free_ask();
        };
        bar.addEventListener('pointerup', end);
        bar.addEventListener('pointercancel', end);
        bar.addEventListener('keydown', function(e) {
            var way = e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0;
            if (!way || !bandwidth) return;
            self.setView(self.middle() + way * get_visible_freq_range().bw / 4);
            free_ask();
            e.preventDefault();
        });
        Array.prototype.forEach.call(document.querySelectorAll('.ph-overview-row [data-view]'), function(button) {
            var out = button.getAttribute('data-view') === 'out';
            Fader.repeating(button, function() { self.zoom(out); });
        });
    }
};

// ------------------------------------------------------------------ the receiver panel, in pages

Phone.control = function($input) {
    return $('<div class="ph-control"></div>').append($input);
};

// one of the receiver's own buttons, as a small button with a word on it
Phone.chip = function($button, label) {
    return $button.addClass('ph-chip').attr('data-ph-label', label);
};

Phone.selectRow = function(label, $select) {
    var $row = $('<label class="ph-row"><span class="ph-row-label"></span><span class="ph-select"></span></label>');
    $row.find('.ph-row-label').text(label);
    $row.find('.ph-select').append($select);
    return $row;
};

Phone.switchRow = function(label, $input) {
    var $row = $('<label class="ph-row"><span class="ph-row-label"></span></label>');
    $row.find('.ph-row-label').text(label);
    return $row.append($input.addClass('ph-switch'));
};

Phone.receiverPanel = function() {
    var $rx = $('#openwebrx-panel-receiver');
    var page = function(name) {
        return $('<div class="ph-page" data-page="' + name + '"></div>').appendTo($rx);
    };
    var $tune = page('tune');
    var $gain = page('gain');
    var $display = page('display');

    // ---- Tune: the mode, and what is set most while listening
    $tune.append($rx.find('.openwebrx-modes'));
    $tune.append(Phone.control($rx.find('.openwebrx-squelch-slider')));
    $tune.append(Phone.control($('#openwebrx-panel-volume')));
    $tune.append(
        '<div class="ph-row ph-step-row">' +
            '<span class="ph-row-label">Step</span>' +
            '<button type="button" class="ph-key" data-steps="-1" aria-label="One step down">\u2212</button>' +
            '<span class="ph-select ph-step-select"></span>' +
            '<button type="button" class="ph-key" data-steps="1" aria-label="One step up">+</button>' +
        '</div>');
    $tune.find('.ph-step-select').append($('#openwebrx-tuning-step-listbox').attr('aria-label', 'Tuning step'));
    // How wide what is listened to is. A slider of our own: on the page of a desk the two edges
    // are dragged on the scale, where a finger tunes.
    $tune.append(Phone.control($('<input type="range" id="ph-bandwidth" min="100" max="12000" step="50" value="100" disabled>')));
    $tune.append(Phone.control($('#openwebrx-panel-nr')));
    $tune.append(
        '<div class="ph-row ph-band-row" hidden>' +
            '<span class="ph-row-label">Band</span>' +
            '<button type="button" class="ph-key" data-jump="-1" aria-label="Move the band down">\u2212</button>' +
            '<button type="button" class="ph-key" data-jump="1" aria-label="Move the band up">+</button>' +
            '<button type="button" class="ph-chip ph-free" title="Moving past an edge of the band takes the band along">Free</button>' +
        '</div>' +
        // where the band is, which is also where to touch to say where it is to be
        '<div class="ph-row ph-band-row" hidden>' +
            '<span class="ph-row-label">Center</span>' +
            '<button type="button" class="ph-field ph-center" aria-label="The middle of the band. Touch to enter one.">' +
                '<span class="ph-center-n">\u2013</span><span class="ph-center-u">MHz</span>' +
            '</button>' +
        '</div>' +
        '<p class="ph-hint ph-band-row" hidden>Moves what the receiver looks at, for everybody who listens. ' +
        'With Free, so does moving past an edge of the band.</p>');
    // How wide the band is, where the receiver lets listeners choose: with where it is, which it
    // belongs to. The list is the page's own, which says what is set whoever set it.
    $tune.find('p.ph-band-row').before(
        Phone.selectRow(Phone.RATE, $('#openwebrx-samp-rate-listbox').attr('aria-label', Phone.RATE))
            .addClass('ph-rate-row').prop('hidden', true)
            .attr('title', 'How wide the band is that the receiver looks at, for everybody who listens'));

    // ---- Gain
    $gain.append($('#openwebrx-gain'));
    $gain.append(
        '<p class="ph-empty ph-gain-none">This receiver does not let listeners set its gain. ' +
        'Whoever runs it can allow that in the settings, under General.</p>');
    $gain.attr('data-allowed', '0');

    // ---- Display: what is shown of the band, and how the page looks
    // one switch for both ways of showing it, and under it one for each
    $display.append(Phone.switchRow('Visualization', $('#openwebrx-visualization-checkbox')));
    $display.append($('<div class="ph-under"></div>').append(
        Phone.switchRow('Waterfall', $('#openwebrx-waterfall-checkbox')),
        Phone.switchRow('Spectrum', $('#openwebrx-spectrum-checkbox'))));
    $display.append(
        '<p class="ph-hint">With both off, the receiver stops sending what they are drawn from, which is nearly ' +
        'all of the data. The scanner needs one of them.</p>' +
        '<div class="ph-row">' +
            '<span class="ph-row-label">Zoom</span>' +
            '<button type="button" class="ph-key" data-zoom="out" aria-label="Zoom out">\u2212</button>' +
            '<button type="button" class="ph-key" data-zoom="in" aria-label="Zoom in">+</button>' +
            '<button type="button" class="ph-chip" data-zoom="all">All</button>' +
            '<button type="button" class="ph-chip" data-zoom="max">Max</button>' +
        '</div>');
    // what the zoom is seen and set by without coming here: the bar for all of the band
    $display.append(Phone.switchRow('Overview', $('<input type="checkbox" id="ph-overview-checkbox">'))
        .attr('title', 'A bar for all of the band under what is shown of it, with what is seen marked on it'));
    $display.append(
        '<div class="ph-row">' +
            '<span class="ph-row-label">Levels</span>' +
            '<button type="button" class="ph-chip" data-levels="auto" title="Fits the colours to what is there now">Auto</button>' +
            '<button type="button" class="ph-chip ph-levels-follow" data-levels="follow" title="Keeps fitting the colours to what is there">Follow</button>' +
            '<button type="button" class="ph-chip" data-levels="usual" title="Back to what the receiver is set up with">Reset</button>' +
        '</div>');
    $display.append(Phone.control($('#openwebrx-waterfall-color-min')));
    $display.append(Phone.control($('#openwebrx-waterfall-color-max')));
    $display.append(Phone.selectRow('Colours', $('#openwebrx-wf-themes-listbox')));
    $display.append(Phone.selectRow('Theme', $('#openwebrx-themes-listbox')));
    $display.append(Phone.switchRow('Band plan', $('#openwebrx-bandplan-checkbox')));
    // which layout: said in a word here, where the line it stands in says what it is
    var $layout = $('#openwebrx-layout-listbox');
    $layout.find('option').each(function() {
        $(this).text($(this).attr('data-short') || $(this).text());
    });
    $display.append(Phone.selectRow('Layout', $layout));

    Phone.enhance($rx[0]);

    // what sets a fader by itself, or switches what it sets on and off, stands in its heading
    var tools = function(selector) {
        var fader = Fader.of($(selector)[0]);
        return fader ? $(fader.tools) : $();
    };
    tools('.openwebrx-squelch-slider').append(
        Phone.chip($rx.find('.openwebrx-squelch-auto'), 'Auto'),
        '<button type="button" class="ph-chip ph-scan" title="Goes to whichever bookmark has a signal">Scan</button>');
    tools('#openwebrx-panel-volume').append(Phone.chip($rx.find('.openwebrx-mute-button'), 'Mute'));
    tools('#openwebrx-panel-nr').append(Phone.chip($rx.find('.openwebrx-nr-toggle'), 'On'));
};

// ------------------------------------------------------------------ faders in place of sliders

Phone.describe = function(input) {
    var $input = $(input);
    var dB = Phone.dB;
    // how much of the waterfall shows through the panels: there is nothing to see through here
    if (input.id === 'openwebrx-opacity-slider') return null;
    if (input.id === 'openwebrx-panel-volume') {
        return {label: 'Volume', usual: 100, format: function(v) { return v + '%'; }};
    }
    if ($input.hasClass('openwebrx-squelch-slider')) {
        return {
            // while many channels are listened to, it is how far over the noise one has to stand
            label: function() { return Phone.inZones() ? 'Threshold' : 'Squelch'; },
            usual: function() { return Phone.inZones() ? Zones.USUAL.margin : null; },
            format: function(v, el) { return !Phone.inZones() && v <= parseFloat(el.min) ? 'off' : dB(v); },
            // heard while it is moved: where a signal comes through is found by ear
            live: true
        };
    }
    if (input.id === 'openwebrx-panel-nr') {
        return {label: 'Noise reduction', usual: 0, format: function(v, el) { return el.disabled ? 'off' : dB(v); }};
    }
    if (input.id === 'ph-bandwidth') {
        return {
            label: 'Bandwidth',
            // what the mode has it at if nobody sets it
            usual: function() { return Phone.passband.usual(); },
            format: function(v, el) { return el.disabled ? '\u2013' : Phone.passband.says(v); },
            // heard while it is moved: how wide is right is found by ear
            live: true
        };
    }
    if (input.id === 'openwebrx-waterfall-color-min') return {label: 'Darkest at', format: dB, live: true};
    if (input.id === 'openwebrx-waterfall-color-max') return {label: 'Brightest at', format: dB, live: true};
    if ($input.hasClass('openwebrx-gain-slider')) {
        return {label: input.id.replace('openwebrx-gain-', ''), format: dB};
    }
    // the mixer has a line of its own over each: what it is, and what it is at
    var mix = $input.attr('data-mix');
    if (mix) {
        return {bare: true, usual: mix === 'margin' ? Zones.USUAL.margin : mix === 'limit' ? Zones.USUAL.limit : 0};
    }
    if ($input.attr('data-channel')) return {bare: true, usual: 0};
    return {};
};

Phone.enhance = function(root) {
    var $root = $(root);
    $root.find('input[type=range]').addBack('input[type=range]').each(function() {
        if (this.phFader) return;
        var options = Phone.describe(this);
        if (!options) return;
        Fader.enhance(this, options);
        $(this).closest('.openwebrx-gain-line').addClass('ph-has-fader');
    });
    $root.find('.openwebrx-gain-switch, #openwebrx-panel-mixer input[type=checkbox]')
        .addBack('.openwebrx-gain-switch').addClass('ph-switch');
};

// ------------------------------------------------------------------ how wide what is listened to is

// The passband of what is tuned to, as one number: how wide it is ("Bandwidth" on the page Tune).
// On the page of a desk its two edges are dragged on the scale, which a finger cannot do: a
// touch there tunes. The edges are moved the way they are moved there
// (Demodulator.moveBandpass), so what is set is kept for the mode by this browser, as it is
// there, and a mode whose passband is not to be moved cannot be moved here either.
Phone.passband = {
    demodulator: function() {
        try { return UI.getDemodulator(); } catch (e) { return null; }
    },

    // the two edges, in Hz from what is tuned to, where there are two that can be moved
    edges: function() {
        var d = this.demodulator();
        if (!d || typeof(d.low_cut) !== 'number' || typeof(d.high_cut) !== 'number' || !d.filter) return null;
        return {low: d.low_cut, high: d.high_cut};
    },

    // What kind of passband it is, which says what stays where it is when it gets wider or
    // narrower. One that lies to both sides of what is tuned to keeps its share to either side.
    // One that lies to one side keeps the edge that is nearer, where the carrier of a sideband
    // is. In CW it keeps its middle, where the tone is, and with it the frequency that is shown.
    kind: function(e, d) {
        if (e.low < 0 && e.high > 0) return 'around';
        if (d.get_modulation() === 'cw') return 'middle';
        return e.low >= 0 ? 'above' : 'below';
    },

    // where the edges are for a width
    forWidth: function(width) {
        var e = this.edges();
        if (!e) return null;
        var kind = this.kind(e, this.demodulator());
        var low;
        if (kind === 'around') low = e.low * width / (e.high - e.low);
        else if (kind === 'middle') low = (e.low + e.high) / 2 - width / 2;
        else if (kind === 'above') low = e.low;
        else low = e.high - width;
        low = Math.round(low);
        return {low: low, high: low + Math.round(width)};
    },

    // the widest it can be, with its edges within what the filter of the mode takes
    widest: function() {
        var e = this.edges();
        if (!e) return 0;
        var d = this.demodulator();
        var limits = d.filter.limits;
        var kind = this.kind(e, d);
        var width = e.high - e.low;
        if (kind === 'around') return Math.floor(Math.min(limits.high / (e.high / width), limits.low / (e.low / width)));
        if (kind === 'middle') return Math.floor(2 * Math.min(limits.high - (e.low + e.high) / 2, (e.low + e.high) / 2 - limits.low));
        return kind === 'above' ? limits.high - e.low : e.high - limits.low;
    },

    // what the mode has it at if nobody sets it, or the service that is tuned to
    usual: function() {
        var d = this.demodulator();
        if (!d || !this.edges()) return null;
        if (d.width && !d.get_secondary_demod()) return d.width.width;
        var mode = d.get_secondary_demod() && Modes.findByModulation(d.get_secondary_demod());
        var pass = mode && mode.bandpass;
        if (!pass) {
            mode = Modes.findByModulation(d.get_modulation());
            pass = mode && mode.bandpass;
        }
        return pass ? pass.high_cut - pass.low_cut : null;
    },

    // 500 Hz, 8 kHz, 12.5 kHz
    says: function(hz) {
        return hz < 1000 ? Math.round(hz) + ' Hz' : parseFloat((hz / 1000).toFixed(2)) + ' kHz';
    },

    // what the fader is at and takes, from what the demodulator has
    sync: function() {
        var input = document.getElementById('ph-bandwidth');
        if (!input) return;
        var e = this.edges();
        if (!e) {
            if (!input.disabled) input.disabled = true;
            return;
        }
        var widest = Math.max(this.widest(), e.high - e.low);
        var step = widest <= 15000 ? 50 : widest <= 60000 ? 250 : 1000;
        // on the grid of the step, or every width it stops at is off by what the least is off
        var least = Math.ceil(this.demodulator().filter.min_passband / step) * step;
        var set = function(name, value) {
            if (input.getAttribute(name) !== String(value)) input.setAttribute(name, value);
        };
        set('min', least);
        set('max', widest);
        set('step', step);
        if (parseFloat(input.value) !== e.high - e.low) input.value = e.high - e.low;
        if (input.disabled) input.disabled = false;
    },

    // the fader has been moved
    set: function(width) {
        var d = this.demodulator();
        var to = this.forWidth(width);
        if (!d || !to) return;
        d.moveBandpass(to.low, to.high);
    }
};

// ------------------------------------------------------------------ bookmarks, as a list

Phone.frequencyText = function(hz) {
    if (!hz || isNaN(hz)) return {n: '\u2013', u: 'MHz'};
    var unit = hz < 1e6 ? 'kHz' : 'MHz';
    var text = (hz / (hz < 1e6 ? 1e3 : 1e6)).toFixed(hz < 1e6 ? 3 : 6);
    // down to the kilohertz at least, and further as far as there is something to say
    text = text.replace(/0+$/, '');
    var dot = text.indexOf('.');
    var least = hz < 1e6 ? 0 : 3;
    while (text.length - dot - 1 < least) text += '0';
    if (text.charAt(text.length - 1) === '.') text = text.slice(0, -1);
    return {n: text, u: unit};
};

Phone.modeName = function(modulation, underlying) {
    var mode = Modes.findByModulation(modulation);
    var name = mode ? mode.name : (modulation || '').toUpperCase();
    var under = underlying && Modes.findByModulation(underlying);
    return under ? name + ' on ' + under.name : name;
};

Phone.bookmarkList = [];

// a bookmark as a line to touch: in the list of the page Channels, and where several are to choose from
Phone.bookmarkRow = function(b, tuned) {
    var f = Phone.frequencyText(b.frequency);
    var $b = $('<button type="button" class="ph-bm"><span class="ph-bm-name"></span><span class="ph-bm-what"></span></button>');
    $b.find('.ph-bm-name').text(b.name);
    $b.find('.ph-bm-what').text(f.n + ' ' + f.u + (b.modulation ? ', ' + Phone.modeName(b.modulation) : ''));
    $b.attr('data-frequency', b.frequency).toggleClass('current', b.frequency === tuned);
    if (b.description) $b.attr('title', b.description);
    $b.data('bookmark', b);
    return $b;
};

Phone.renderBookmarks = function() {
    var $list = $('.ph-bm-list');
    if (!$list.length) return;
    var find = ($('.ph-bm-filter').val() || '').trim().toLowerCase();
    var tuned = Phone.tuned();
    var shown = Phone.bookmarkList.filter(function(b) {
        if (!UI.bookmarkShown(b)) return false;
        return !find || String(b.name || '').toLowerCase().indexOf(find) >= 0;
    });
    $list.empty();
    shown.forEach(function(b) {
        var $b = Phone.bookmarkRow(b, tuned);
        if (b.editable) {
            var $row = $('<div class="ph-bm-row"></div>').append($b,
                '<button type="button" class="ph-chip" data-bm="edit">Edit</button>',
                '<button type="button" class="ph-chip" data-bm="delete">Delete</button>');
            $list.append($row);
        } else {
            $list.append($b);
        }
    });
    // Looking for a bookmark looks through the ones that are switched off as well, and says how
    // many of them there are: a search that finds nothing because of a switch further up is worse
    // than one that says where the thing is.
    var alsoOff = !find? 0 : Phone.bookmarkList.filter(function(b) {
        return !UI.bookmarkShown(b) && String(b.name || '').toLowerCase().indexOf(find) >= 0;
    }).length;
    var none = '';
    if (!Phone.bookmarkList.length) none = 'There are no bookmarks in this band.';
    else if (alsoOff) none = alsoOff + ' with that in the name are switched off above.';
    else if (!shown.length && find) none = 'No bookmark of this band has that in its name.';
    else if (!shown.length) none = 'Every bookmark of this band is switched off above.';
    $('.ph-bm-none').text(none).prop('hidden', !none);
};

// ------------------------------------------------------------------ the tags of the bookmarks
//
// Which sets of bookmarks are drawn on the band, as a chip each: lit while the set is drawn,
// struck through and a step back in colour while it is not. Not dimmed, since these are what is
// touched to get the bookmarks back. The chips say how many bookmarks each tag has here, and how
// many of the band's are not drawn, so that a thin band does not read as a receiver that lost
// them. Where everything in the band is one thing there is nothing to choose, and no chips.

Phone.renderTags = function() {
    var $box = $('.ph-bm-tags');
    if (!$box.length) return;
    var list = UI.tagList();
    $box.empty();
    Phone.tagsHidden();
    if (list.length < 2) {
        $box.prop('hidden', true);
        return;
    }
    $box.prop('hidden', false);
    list.forEach(function(t) {
        $('<button type="button" class="ph-chip ph-bm-tag"></button>')
            .attr('data-tag', t.name)
            .attr('aria-pressed', t.on? 'true' : 'false')
            .toggleClass('off', !t.on)
            .text(t.name + ' ' + t.count)
            .appendTo($box);
    });
    var hidden = UI.tagsHiddenCount();
    if (hidden) {
        $('<button type="button" class="ph-chip ph-bm-all">All</button>').appendTo($box);
        $('<span class="ph-bm-hidden"></span>').text(hidden + ' hidden').appendTo($box);
    }
};

// How many bookmarks of the band are not drawn, on the button that opens the list of them: the
// chips are in the list, and the state has to be readable from outside it, the way a zone says how
// many of its channels are muted while it is folded away. It is not on every page of the layout;
// what speaks against that is in docs/ux-notes.md.
Phone.tagsHidden = function() {
    var $seg = $('.ph-seg [data-list=bookmarks]');
    if (!$seg.length) return;
    var hidden = UI.tagsHiddenCount();
    $seg.empty().append(document.createTextNode('Bookmarks'));
    if (hidden) $seg.append($('<span class="ph-seg-count"></span>').text(hidden + ' off'));
};

// Which bookmark is tuned to: its line in the list, and its flag over the scale, which then
// stands out and lies over the others. By the frequency, so that it is the same whether the
// list was touched, the flag, or a frequency entered that a bookmark is on; and no flag stays
// marked when something else is tuned to.
Phone.markBookmark = function(hz) {
    $('.ph-bm').each(function() {
        $(this).toggleClass('current', parseFloat(this.getAttribute('data-frequency')) === hz);
    });
    $('#openwebrx-bookmarks-container .bookmark').each(function() {
        var $flag = $(this);
        $flag.toggleClass('selected', $flag.data('frequency') === hz);
    });
    // a flag that stands for several is named after the one that is tuned to
    Phone.flags.lay();
};

// what is tuned to, or nothing while nothing is
Phone.tuned = function() {
    try { return UI.getFrequency(); } catch (e) { return 0; }
};

// ------------------------------------------------------------------ the bookmarks over the scale

// Bookmarks that are close to each other lay over each other over the scale: of thirty within
// a few pixels, one could be read and touched. Flags that would touch are shown as one, which
// has a name and says how many it stands for, and a touch on it brings them up to choose from.
// A flag that has room stands by itself, and a touch on it tunes, as it did.
//
// Which ones go together is read off the gaps between neighbours, over all of the band and
// not only what is seen of it. So they part only as what is seen gets narrower and join only
// as it gets wider, and nothing changes while the view is moved sideways: what is shown
// depends on where the view is, not on how it got there. Nothing comes and goes under a finger
// that only moves along the band.
Phone.flags = {
    // flags that would be nearer to each other than this go together, in pixels
    GAP: 8,
    // the flags the page has made, by frequency, and how they are grouped as the view is
    all: [],
    groups: [],
    // the flags for several, which are ours: made once and used again
    made: [],

    box: function() {
        return document.getElementById('openwebrx-bookmarks-container');
    },

    // The flags as the page has made them, each with how wide it is by itself. Read when they
    // are made: one that is not shown has no width to ask for.
    read: function() {
        var box = this.box();
        if (!box) return;
        var all = [];
        var before = null;
        Array.prototype.forEach.call(box.querySelectorAll('.bookmark'), function(el) {
            el.classList.remove('ph-grouped');
            var b = $(el).data();
            var name = String(b.name || '');
            // the same bookmark from two places is one
            if (before && before.hz === b.frequency && before.name === name) {
                el.classList.add('ph-grouped');
                return;
            }
            before = {el: el, hz: b.frequency, name: name, bookmark: b, w: el.offsetWidth || 60, x: 0};
            all.push(before);
        });
        this.all = all;
        this.lay();
    },

    // what the names of some bookmarks begin with alike, if that says anything
    common: function(group) {
        var name = group[0].name;
        for (var i = 1; i < group.length && name; i++) {
            var other = group[i].name;
            var n = 0;
            while (n < name.length && n < other.length && name.charAt(n) === other.charAt(n)) n++;
            name = name.slice(0, n);
        }
        // not half of a number, and nothing that only hangs on its end
        name = name.replace(/[\d\s\-_.#:\/]+$/, '');
        return name.length >= 2 ? name : '';
    },

    flag: function(n) {
        var box = this.box();
        while (this.made.length <= n) {
            var el = document.createElement('button');
            el.type = 'button';
            el.className = 'ph-cluster';
            el.innerHTML = '<span class="ph-cluster-name"></span><span class="ph-cluster-count"></span>';
            var span = document.createElement('i');
            span.className = 'ph-cluster-span';
            this.made.push({el: el, span: span, says: '', w: 0, ticks: ''});
        }
        var made = this.made[n];
        // the page clears its flags out of here when it makes them anew, and may take ours along
        if (made.el.parentNode !== box) box.appendChild(made.el);
        if (made.span.parentNode !== box) box.appendChild(made.span);
        return made;
    },

    lay: function() {
        var box = this.box();
        if (!box) return;
        var range = get_visible_freq_range();
        var gap = this.GAP;
        var groups = [];
        var last = null;
        if (range) {
            this.all.forEach(function(f) {
                f.x = scale_px_from_freq(f.hz, range);
                if (last && (f.x - f.w / 2) - (last.x + last.w / 2) < gap) groups[groups.length - 1].push(f);
                else groups.push([f]);
                last = f;
            });
        }
        this.groups = groups;
        var tuned = Phone.tuned();
        var wide = box.clientWidth;
        var used = 0;
        var self = this;
        groups.forEach(function(group) {
            if (group.length === 1) {
                group[0].el.classList.remove('ph-grouped');
                return;
            }
            var on = null;
            group.forEach(function(f) {
                f.el.classList.add('ph-grouped');
                if (f.hz === tuned) on = f;
            });
            var made = self.flag(used++);
            var common = self.common(group);
            // Named after what is tuned to, if that is one of them. Else after what their names
            // have in common, with how many they are; else after the first, with how many more.
            var name = on ? on.name : (common || group[0].name);
            var count = on || !common ? '+' + (group.length - 1) : String(group.length);
            var says = name + '|' + count + '|' + (on ? 1 : 0);
            if (made.says !== says) {
                made.says = says;
                made.el.children[0].textContent = name;
                made.el.children[1].textContent = count;
                made.el.classList.toggle('selected', !!on);
                made.el.setAttribute('aria-label', name + ', ' + group.length + ' bookmarks. Touch to choose one.');
                made.el.hidden = made.span.hidden = false;
                made.w = made.el.offsetWidth;
            }
            made.el.hidden = made.span.hidden = false;
            made.group = group;
            var first = group[0].x;
            var end = group[group.length - 1].x;
            // Over what is tuned to, if it stands for that. Else in the middle of what it stands
            // for, and in sight as long as any of that is.
            var x = on ? on.x : (first + end) / 2;
            if (!on) {
                var half = made.w / 2 + 4;
                if (end >= 0 && first <= wide) x = Math.max(half, Math.min(wide - half, x));
                x = Math.max(first, Math.min(end, x));
            }
            made.el.style.left = x + 'px';
            // from the first of them to the last, with a line for each
            made.span.style.left = first + 'px';
            made.span.style.width = Math.max(1, end - first) + 'px';
            var ticks = group.map(function(f) { return Math.round(f.x - first); }).join();
            if (made.ticks !== ticks) {
                made.ticks = ticks;
                made.span.style.backgroundImage = group.map(function() {
                    return 'linear-gradient(var(--ph-flag-tick), var(--ph-flag-tick))';
                }).join(', ');
                made.span.style.backgroundPosition = group.map(function(f) { return Math.round(f.x - first) + 'px 0'; }).join(', ');
            }
        });
        for (var n = used; n < this.made.length; n++) {
            this.made[n].el.hidden = this.made[n].span.hidden = true;
            this.made[n].group = null;
        }
    },

    // the bookmarks a flag of ours stands for
    of: function(el) {
        for (var n = 0; n < this.made.length; n++) {
            if (this.made[n].el === el) return this.made[n].group;
        }
        return null;
    }
};

// Several bookmarks to choose from: those that one flag over the scale stands for. A sheet from
// the lower edge, where a thumb is, with a line for each as the list of the page Channels has
// them; a touch on one tunes to it, and the sheet has done its work.
Phone.chooser = {
    group: null,

    build: function() {
        this.$el = $(
            '<div class="ph-sheet" hidden><div class="ph-sheet-card" role="dialog" aria-label="Bookmarks to choose from">' +
                '<div class="ph-sheet-head"><span class="ph-sheet-title"></span><span class="ph-sheet-sub"></span></div>' +
                '<div class="ph-sheet-list"></div>' +
                '<div class="ph-sheet-foot">' +
                    '<button type="button" class="ph-chip" data-sheet="zoom" title="Shows this part of the band so wide that these begin to stand apart">Zoom in</button>' +
                    '<button type="button" class="ph-chip" data-sheet="close">Close</button>' +
                '</div>' +
            '</div></div>').appendTo(document.body);
        var self = this;
        // a touch next to it puts it away
        this.$el.on('click', function(e) { if (e.target === self.$el[0]) self.close(); });
        this.$el.on('click', '[data-sheet=close]', function() { self.close(); });
        this.$el.on('click', '[data-sheet=zoom]', function() { self.zoom(); });
        // a line is tuned to the way the lines of the list are, by what listens for those
        this.$el.on('click', '.ph-bm', function() { self.close(); });
    },

    open: function(group) {
        if (!group || !group.length) return;
        this.group = group;
        var tuned = Phone.tuned();
        var $list = this.$el.find('.ph-sheet-list').empty();
        group.forEach(function(f) { $list.append(Phone.bookmarkRow(f.bookmark, tuned)); });
        var from = Phone.frequencyText(group[0].hz);
        var to = Phone.frequencyText(group[group.length - 1].hz);
        this.$el.find('.ph-sheet-title').text(Phone.flags.common(group) || group.length + ' bookmarks');
        this.$el.find('.ph-sheet-sub').text(group[0].hz === group[group.length - 1].hz
            ? from.n + ' ' + from.u
            : from.n + ' to ' + to.n + ' ' + to.u);
        // nothing to gain where they are on one frequency, or the view is as narrow as it gets
        this.$el.find('[data-sheet=zoom]').prop('hidden', this.level() === null);
        this.$el.prop('hidden', false);
        var on = this.$el.find('.ph-bm.current')[0];
        if (on && on.scrollIntoView) on.scrollIntoView({block: 'center'});
    },

    close: function() {
        this.$el.prop('hidden', true);
    },

    // How narrow what is seen has to be for these to begin to stand apart: the widest gap among
    // them is what parts first. The least narrow that does it, and narrower than now.
    level: function() {
        var g = this.group;
        var most = zoom_levels.length - 1;
        if (!g || zoom_level >= most) return null;
        var widest = 0;
        for (var i = 1; i < g.length; i++) widest = Math.max(widest, g[i].hz - g[i - 1].hz);
        if (!(widest > 0)) return null;
        var box = Phone.flags.box();
        var apart = (g[0].w + g[g.length - 1].w) / 2 + Phone.flags.GAP + 2;
        var seen = widest * (box.clientWidth || window.innerWidth) / apart;
        var level = most;
        for (var l = most; l > zoom_level; l--) {
            if (bandwidth / zoom_levels[l] <= seen) level = l;
        }
        return level;
    },

    zoom: function() {
        var g = this.group;
        var level = this.level();
        this.close();
        if (!g || level === null) return;
        Phone.band.showAt(level, (g[0].hz + g[g.length - 1].hz) / 2 - center_freq, false);
    }
};

// ------------------------------------------------------------------ what the receiver is on

Phone.showFrequency = function(hz) {
    var f = Phone.frequencyText(hz);
    $('.ph-freq-n').text(f.n);
    $('.ph-freq-u').text(f.u);
    Phone.markBookmark(hz);
};

// where the middle of the band is: next to what moves the band
Phone.showCenter = function(hz) {
    var f = Phone.frequencyText(hz);
    $('.ph-center-n').text(f.n);
    $('.ph-center-u').text(f.u);
};

// Which profile the receiver is on. A band that has been moved is no profile's, and the place
// of the name is empty: what is touched there is still the way to a profile, and choosing the
// one that was on puts the band back.
Phone.showProfile = function() {
    var $chosen = $('#openwebrx-sdr-profiles-listbox option:selected');
    var none = $chosen.hasClass('openwebrx-no-profile');
    $('.ph-profile-name').text(none ? '' : ($chosen.text() || 'Profile'));
    $('#openwebrx-sdr-profiles-listbox').attr('aria-label', none ? 'Profile: none, the band is not as a profile has it' : 'Profile');
};

Phone.showMode = function() {
    var name = '';
    try {
        if (UI.getDemodulator()) name = Phone.modeName(UI.getModulation(), UI.getUnderlying());
    } catch (e) { /* no mode yet */ }
    $('.ph-mode').text(name);
    Phone.showModeInView();
};

// the modes are a row that is pushed sideways: the one that is on is where it can be seen
Phone.showModeInView = function() {
    var row = document.querySelector('.openwebrx-modes');
    var on = row && row.querySelector('.highlighted');
    if (!row || !on || !row.clientWidth) return;
    var left = on.offsetLeft - row.offsetLeft;
    if (left < row.scrollLeft + 8 || left + on.offsetWidth > row.scrollLeft + row.clientWidth - 8) {
        row.scrollLeft = Math.max(0, left - (row.clientWidth - on.offsetWidth) / 2);
    }
};

// What the receiver has to say for a moment (the name of a bookmark, something that went wrong)
// is shown over the top of the waterfall: under the scale and its bookmarks, which the next
// touch may be meant for, and over the controls only when there is no waterfall to be seen.
Phone.placeBubble = function() {
    var bubble = document.getElementById('openwebrx-message-bubble');
    var waterfall = document.getElementById('webrx-canvas-background');
    if (!bubble || !waterfall) return;
    bubble.style.top = Math.round(waterfall.getBoundingClientRect().top + 8) + 'px';
};

// ------------------------------------------------------------------ entering a frequency

// Keys of our own for a frequency. What is entered is tuned to. Where the receiver lets its band
// be moved, what is entered can be the middle of the band instead ("Center"), and a frequency
// outside of the band is not turned away: under it is the offer to move the band there.
//
// The keys always come up for tuning. What they are for is chosen each time, and seen while it
// is: left over from the last time, it would move the band for everybody when somebody only
// meant to tune. For the same reason a frequency outside of the band moves nothing by itself.
Phone.keypad = {
    entry: '',
    // what the number is for: 'tune' or 'center'
    what: 'tune',
    // a frequency outside of the band that was entered, and that the band can be moved for
    offered: null,
    // the receiver has been asked to move its band, and has not said that it has
    waiting: null,

    build: function() {
        var keys = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '.', '0', 'back'].map(function(key) {
            return '<button type="button" data-key="' + key + '"' + (key === 'back' ? ' aria-label="Delete"' : '') + '>' +
                (key === 'back' ? '\u232b' : key) + '</button>';
        }).join('');
        this.$el = $(
            '<div class="ph-keypad" hidden><div class="ph-keypad-sheet">' +
                '<div class="ph-seg ph-keypad-what" hidden>' +
                    '<button type="button" data-what="tune" title="What is entered is tuned to">Tune</button>' +
                    '<button type="button" data-what="center" title="What is entered is where the middle of the band is put">Center</button>' +
                '</div>' +
                '<div class="ph-keypad-head"><span class="ph-keypad-entry"></span><span class="ph-keypad-unit"></span></div>' +
                '<div class="ph-keypad-says">' +
                    '<span class="ph-keypad-text"></span>' +
                    '<button type="button" class="ph-chip ph-keypad-move" hidden>Move the band</button>' +
                '</div>' +
                '<div class="ph-keypad-keys">' + keys + '</div>' +
                '<div class="ph-keypad-go">' +
                    '<button type="button" data-go="0">Cancel</button>' +
                    '<button type="button" class="go" data-go="1000">kHz</button>' +
                    '<button type="button" class="go" data-go="1000000">MHz</button>' +
                '</div>' +
            '</div></div>').appendTo(document.body);
        var self = this;
        this.$el.on('click', 'button[data-key]', function() { self.key(this.getAttribute('data-key')); });
        this.$el.on('click', 'button[data-go]', function() { self.go(parseFloat(this.getAttribute('data-go'))); });
        this.$el.on('click', 'button[data-what]', function() { self.set(this.getAttribute('data-what')); });
        this.$el.on('click', '.ph-keypad-move', function() { self.move(); });
        // a touch next to the keys puts them away
        this.$el.on('click', function(e) { if (e.target === self.$el[0]) self.close(); });
    },

    band: function() {
        if (typeof(center_freq) !== 'number' || typeof(bandwidth) !== 'number') return null;
        return {from: center_freq - bandwidth / 2, to: center_freq + bandwidth / 2};
    },

    // how wide something is, in as few digits as say it: 10 MHz, 2.4 MHz, 250 kHz
    wide: function(hz) {
        return hz < 1e6 ? parseFloat((hz / 1e3).toFixed(3)) + ' kHz' : parseFloat((hz / 1e6).toFixed(3)) + ' MHz';
    },

    open: function(what) {
        if (!UI.getDemodulator()) return;
        this.entry = '';
        // what else a frequency can be for is there where the receiver lets its band be moved
        this.$el.find('.ph-keypad-what').prop('hidden', !UI.bandMoves);
        this.set(what === 'center' && UI.bandMoves ? 'center' : 'tune');
        this.$el.prop('hidden', false);
    },

    close: function() {
        this.$el.prop('hidden', true);
    },

    // what the number is for. What has been entered so far stays: it may be why somebody changes this.
    set: function(what) {
        this.what = what === 'center' ? 'center' : 'tune';
        var now = this.what;
        this.$el.attr('data-what', now);
        this.$el.find('.ph-keypad-what button').each(function() {
            var on = this.getAttribute('data-what') === now;
            $(this).toggleClass('active', on).attr('aria-pressed', on ? 'true' : 'false');
        });
        this.show();
        this.usual();
    },

    says: function(text, wrong, offer) {
        this.$el.find('.ph-keypad-text').text(text);
        this.$el.find('.ph-keypad-says').toggleClass('wrong', !!wrong).toggleClass('offer', !!offer);
        this.$el.find('.ph-keypad-move').prop('hidden', !offer);
    },

    // what stands under the number while nothing is wrong with it
    usual: function() {
        this.offered = null;
        var band = this.band();
        if (!band) return this.says('');
        if (this.what === 'center') return this.says('The band is ' + this.wide(bandwidth) + ' wide. Moving it affects every listener.');
        this.says('The receiver is on ' + (band.from / 1e6).toFixed(3) + ' to ' + (band.to / 1e6).toFixed(3) + ' MHz.');
    },

    show: function(unit) {
        var was = Phone.frequencyText(this.what === 'center' ? center_freq : UI.getFrequency());
        this.$el.find('.ph-keypad-entry').text(this.entry || was.n).toggleClass('was', !this.entry);
        // What stands there before anything is entered says what it is in. What is entered is in
        // what the key says that ends it, and says so once that key has been touched.
        this.$el.find('.ph-keypad-unit').text(this.entry ? (unit || '') : was.u);
    },

    key: function(key) {
        if (key === 'back') this.entry = this.entry.slice(0, -1);
        else if (key === '.') { if (this.entry.indexOf('.') < 0) this.entry += this.entry ? '.' : '0.'; }
        else if (this.entry.length < 12) this.entry += key;
        this.show();
        // what was wrong with it, or offered for it, was about what it was before
        this.usual();
    },

    go: function(unit) {
        if (!unit) return this.close();
        var hz = Math.round(parseFloat(this.entry) * unit);
        if (!this.entry || isNaN(hz) || hz <= 0) return this.says('Enter a frequency first.', true);
        this.show(unit === 1000 ? 'kHz' : 'MHz');
        if (this.what === 'center') return this.center(hz);
        var band = this.band();
        if (band && (hz < band.from || hz > band.to)) {
            if (!UI.bandMoves) {
                return this.says('That is outside of ' + (band.from / 1e6).toFixed(3) + ' to ' + (band.to / 1e6).toFixed(3) + ' MHz, where the receiver is.', true);
            }
            // Offered, not done: a finger that slipped would have moved the band for everybody.
            // Where the band would be is said, which is where a wrong unit shows.
            this.offered = hz;
            var to = this.around(hz).center;
            var edge = function(f) { return parseFloat((f / 1e6).toFixed(3)); };
            return this.says('Outside of the band. The band would be ' + edge(to - bandwidth / 2) + ' to ' + edge(to + bandwidth / 2) +
                ' MHz, for every listener.', false, true);
        }
        $('.webrx-actual-freq').trigger('frequencychange', hz);
        UI.toggleScanner(false);
        this.close();
    },

    // Where the band is put for a frequency outside of it: to where that frequency is as far
    // from the middle of the band as what is tuned to is now. So what is seen stays as it is laid
    // out, with the line of what is tuned to where it was, and the numbers are other ones; and
    // what was not on the middle of the band, where many receivers have a line of their own,
    // is not put there. To the kilohertz, as the band is put anywhere else: what is tuned to is
    // counted from there.
    around: function(hz) {
        var demodulator = UI.getDemodulator();
        var offset = demodulator ? demodulator.get_offset_frequency() : 0;
        // what is shown as the frequency is not what the demodulator is on in every mode
        var shownOver = demodulator ? UI.getFrequency() - center_freq - offset : 0;
        var center = Math.round((hz - shownOver - offset) / 1000) * 1000;
        return {center: Math.max(center, Math.ceil(bandwidth / 2)), tune: hz - shownOver};
    },

    // the offer taken
    move: function() {
        if (this.offered === null || !bandwidth) return;
        var to = this.around(this.offered);
        this.ask(to.center, to.tune);
    },

    // The middle of the band, as entered. What is tuned to stays if it is still in the band;
    // if it is not, it stays where it is in the band, and its mode and squelch with it.
    center: function(hz) {
        var least = Math.ceil(bandwidth / 2);
        if (hz < least) {
            var f = Phone.frequencyText(least);
            return this.says('A band this wide has its middle at ' + f.n + ' ' + f.u + ' or above.', true);
        }
        if (hz === center_freq) return this.close();
        var demodulator = UI.getDemodulator();
        var offset = demodulator ? demodulator.get_offset_frequency() : 0;
        this.ask(hz, Math.abs(center_freq + offset - hz) > bandwidth / 2 ? hz + offset : null);
    },

    // Asks the receiver for its band around a frequency. What is tuned to once the band has moved
    // is what the address of the page says, if that is in the band, as after any move of the
    // band: so a frequency to be tuned to there is written into the address before.
    ask: function(center, tune) {
        if (typeof(ws) === 'undefined' || !ws || ws.readyState !== 1) {
            return this.says('The receiver cannot be reached just now.', true);
        }
        var panel = UI.getDemodulatorPanel();
        var was = center_freq;
        if (tune !== null) this.address(tune);
        ws.send(JSON.stringify({
            "type": "setfrequency", "params": { "frequency": center, "key": panel.getMagicKey() }
        }));
        UI.toggleScanner(false);
        // A receiver that does not move says nothing
        clearTimeout(this.waiting);
        this.waiting = setTimeout(function() {
            if (center_freq !== was) return;
            // the address says again where the page is
            panel.updateHash();
            Phone.say('The receiver did not move its band.');
        }, 3000);
        this.close();
    },

    // The frequency in the address of the page, without the page being told that its address
    // has changed: told, it would try to tune there now, where the band is not yet.
    address: function(hz) {
        var parts = location.hash.replace(/^#/, '').split(',').filter(function(part) {
            return part && part.indexOf('freq=') !== 0;
        });
        parts.unshift('freq=' + hz);
        try {
            history.replaceState(null, '', '#' + parts.join(','));
        } catch (e) { /* the band moves all the same, and what is tuned to is where it takes it */ }
    }
};

// ------------------------------------------------------------------ what a finger does

Phone.touches = function() {
    var $body = $(document.body);

    $body.on('click', '.ph-tabs button', function() {
        var name = this.getAttribute('data-page');
        if (name === Phone.page) {
            // the page that is open: a touch folds the controls away, and gets them back
            Phone.setDetent(Phone.detent === 'peek' ? 'half' : 'peek');
        } else {
            Phone.setPage(name);
            if (Phone.detent === 'peek') Phone.setDetent('half');
        }
    });
    $body.on('click', '.ph-more-button', function() {
        Phone.setPage(Phone.page === 'more' ? Phone.back : 'more');
    });
    $body.on('click', '.ph-seg button[data-list]', function() {
        Phone.setList(this.getAttribute('data-list'));
    });
    // the frequency, and what stands under it: all of that is where a finger goes to enter one
    $body.on('click', '.ph-now', function() { Phone.keypad.open(); });
    $body.on('change', '#openwebrx-sdr-profiles-listbox', Phone.showProfile);

    // ---- Tune
    $body.on('click', '.ph-scan', function() { UI.toggleScanner(); });
    Array.prototype.forEach.call(document.querySelectorAll('.ph-key[data-steps]'), function(button) {
        var steps = parseInt(button.getAttribute('data-steps'));
        Fader.repeating(button, function() {
            tuneBySteps(steps);
            UI.toggleScanner(false);
        });
    });
    $body.on('click', '.ph-key[data-jump]', function() {
        jumpBySteps(parseInt(this.getAttribute('data-jump')));
    });
    $body.on('click', '.ph-free', function() { UI.toggleFree(); });
    $body.on('click', '.ph-center', function() { Phone.keypad.open('center'); });
    $body.on('change', '#ph-bandwidth', function() { Phone.passband.set(parseFloat(this.value)); });

    // ---- Display
    $body.on('click', '[data-zoom]', function() {
        var what = this.getAttribute('data-zoom');
        // as the buttons of the bar do it: with what is tuned to in the middle
        if (what === 'in') Phone.band.zoom(false);
        else if (what === 'out') Phone.band.zoom(true);
        else if (what === 'all') zoomOutTotal();
        else Phone.band.zoomTo(zoom_levels.length - 1);
    });
    $body.on('change', '#ph-overview-checkbox', function() { Phone.band.set(this.checked); });
    $body.on('click', '[data-levels]', function() {
        var what = this.getAttribute('data-levels');
        if (what === 'auto') Waterfall.setAutoRange();
        else if (what === 'follow') Waterfall.toggleContinuousRange();
        else Waterfall.setDefaultRange();
    });

    // ---- Bookmarks
    $body.on('input', '.ph-bm-filter', Phone.renderBookmarks);
    $body.on('click', '.ph-bm-tag', function() { UI.toggleTag(this.getAttribute('data-tag')); });
    $body.on('click', '.ph-bm-all', function() { UI.showAllTags(); });
    $body.on('focus', '.ph-bm-filter', function() {
        // room to see what is found, with a keyboard over the lower half of the page
        if (Phone.detent !== 'full') Phone.setDetent('full', false);
    });
    $body.on('click', '.ph-bm-add', function() { bookmarks.showEditDialog(); });
    // a flag over the scale that stands for several: those are what there is to choose from
    $body.on('click', '.ph-cluster', function() { Phone.chooser.open(Phone.flags.of(this)); });
    $body.on('click', '.ph-bm', function() {
        var b = $(this).data('bookmark');
        if (UI.tuneBookmark(b)) UI.toggleScanner(false);
    });
    $body.on('click', '[data-bm]', function() {
        var b = $(this).closest('.ph-bm-row').find('.ph-bm').data('bookmark');
        if (!b) return;
        if (this.getAttribute('data-bm') === 'edit') {
            bookmarks.showEditDialog(b);
        } else if (window.confirm('Delete the bookmark \u201c' + b.name + '\u201d?')) {
            bookmarks.localBookmarks.deleteBookmark(b);
            bookmarks.loadLocalBookmarks();
        }
    });

    Phone.handle();
};

// The bar at the top of the controls: dragged, it makes them taller or shorter, and let go, they
// settle at the nearest of three heights. A touch on it folds them away or gets them back.
Phone.handle = function() {
    var el = document.querySelector('.ph-handle');
    var deck = document.getElementById('openwebrx-panels-container');
    var drag = null;
    var order = Phone.DETENTS;

    var heights = function() {
        var page = document.getElementById('webrx-page-container').getBoundingClientRect().height;
        var top = document.querySelector('.ph-top').getBoundingClientRect().height;
        var tabs = document.querySelector('.ph-tabs').getBoundingClientRect().height;
        var peek = parseFloat(getComputedStyle(document.body).getPropertyValue('--ph-handle-h')) || 30;
        var full = page - top - tabs;
        // what "half" comes to, measured: it is given as a share of the page
        var probe = document.createElement('div');
        probe.style.cssText = 'position:absolute;visibility:hidden;height:var(--ph-half)';
        document.body.appendChild(probe);
        var half = probe.getBoundingClientRect().height || full / 2;
        document.body.removeChild(probe);
        return {peek: peek, half: Math.min(half, full), full: full};
    };

    el.addEventListener('pointerdown', function(e) {
        if (e.pointerType === 'mouse' && e.button !== 0) return;
        drag = {
            id: e.pointerId,
            y: e.clientY,
            from: deck.getBoundingClientRect().height,
            h: heights(),
            moved: false,
            last: {y: e.clientY, t: e.timeStamp},
            speed: 0
        };
        try { el.setPointerCapture(e.pointerId); } catch (err) { /* gone already */ }
    });
    el.addEventListener('pointermove', function(e) {
        if (!drag || e.pointerId !== drag.id) return;
        var dy = e.clientY - drag.y;
        if (!drag.moved) {
            if (Math.abs(dy) < 4) return;
            drag.moved = true;
            document.body.setAttribute('data-ph-detent', 'free');
        }
        var dt = e.timeStamp - drag.last.t;
        if (dt > 0) drag.speed = (e.clientY - drag.last.y) / dt;
        drag.last = {y: e.clientY, t: e.timeStamp};
        deck.style.height = Math.max(drag.h.peek, Math.min(drag.h.full, drag.from - dy)) + 'px';
    });
    var end = function(e) {
        if (!drag || e.pointerId !== drag.id) return;
        var d = drag;
        drag = null;
        if (!d.moved) {
            if (e.type === 'pointerup') Phone.setDetent(Phone.detent === 'half' ? 'peek' : 'half');
            return;
        }
        var height = deck.getBoundingClientRect().height;
        var nearest = order.reduce(function(best, name) {
            return Math.abs(d.h[name] - height) < Math.abs(d.h[best] - height) ? name : best;
        }, 'half');
        // flung: one further in the way it was going (down is positive)
        if (Math.abs(d.speed) > 0.6) {
            var going = d.speed > 0 ? -1 : 1;
            var target = d.h[nearest];
            if ((going > 0 && target < height) || (going < 0 && target > height)) {
                nearest = order[Math.max(0, Math.min(order.length - 1, order.indexOf(nearest) + going))];
            }
        }
        // from where it is to where it settles, not from where it was
        deck.style.height = height + 'px';
        document.body.setAttribute('data-ph-detent', nearest);
        requestAnimationFrame(function() { Phone.setDetent(nearest); });
    };
    el.addEventListener('pointerup', end);
    el.addEventListener('pointercancel', end);
    el.addEventListener('keydown', function(e) {
        var at = order.indexOf(Phone.detent);
        if (e.key === 'ArrowUp') Phone.setDetent(order[Math.min(2, at + 1)]);
        else if (e.key === 'ArrowDown') Phone.setDetent(order[Math.max(0, at - 1)]);
        else if (e.key === 'Enter' || e.key === ' ') Phone.setDetent(Phone.detent === 'peek' ? 'half' : 'peek');
        else return;
        e.preventDefault();
    });
};

// ------------------------------------------------------------------ what the receiver's code tells us

Phone.follow = function() {
    var after = Phone.after;

    // A panel is shown or not. The receiver's own way turns it over in space, and waits for that
    // to end before it calls the panel gone; here a panel is there or it is not.
    window.toggle_panel = function(what, on) {
        var item = document.getElementById(what);
        if (!item) return;
        var shown = item.style.display !== 'none';
        if (typeof(on) === 'undefined') on = !shown;
        // these have a place of their own here, where they are always there
        if (/^openwebrx-panel-(mixer|status|log)$/.test(what)) on = true;
        item.style.display = on ? '' : 'none';
        item.style.transform = '';
        delete item.movement;
        Phone.nowChanged();
    };

    after(FrequencyDisplay.prototype, 'setFrequency', function(hz) {
        if (this.element && this.element.hasClass && this.element.hasClass('webrx-actual-freq')) Phone.showFrequency(hz);
    });

    after(DemodulatorPanel.prototype, 'updateButtons', function() {
        Phone.showMode();
        Phone.nowChanged();
        // what the squelch slider means depends on the mode
        var fader = Fader.of(document.querySelector('.openwebrx-squelch-slider'));
        if (fader) {
            fader.sync();
            if (Phone.inZones()) fader.meter(null);
        }
        // and with the mode, how wide what is listened to is, and can be
        Phone.passband.sync();
    });

    // the passband has been set: by the fader for it, by a mode that brings its own, by a decoder
    var passbandSet = function() {
        // of the demodulator that is listened to, not of one that is on its way out
        if (this === Phone.passband.demodulator()) Phone.passband.sync();
    };
    after(Demodulator.prototype, 'moveBandpass', passbandSet);
    after(Demodulator.prototype, 'setBandpass', passbandSet);
    after(Demodulator.prototype, 'disableBandpass', passbandSet);
    after(Demodulator.prototype, 'set_secondary_demod', passbandSet);
    // tuned into the channels of another service, whose width the filter takes
    after(Demodulator.prototype, 'followWidth', passbandSet);

    after(window, 'setSmeterRelativeValue', function(value) {
        var el = document.querySelector('.ph-smeter i');
        if (el) el.style.transform = 'scaleX(' + Math.max(0, Math.min(1, value || 0)) + ')';
    });

    // how strong what is tuned to is, against where the squelch is: in the bar of the squelch
    after(window, 'setSquelchSliderBackground', function(level) {
        var fader = Fader.of(document.querySelector('.openwebrx-squelch-slider'));
        if (!fader) return;
        if (Phone.inZones() || !isFinite(level)) return fader.meter(null);
        var r = fader.range();
        fader.meter((level - r.min) / (r.max - r.min), level >= fader.value());
    });

    after(BookmarkBar.prototype, 'render', function() {
        var all = [];
        var sources = this.bookmarks;
        Object.keys(sources).forEach(function(source) { all = all.concat(sources[source] || []); });
        all.sort(function(a, b) { return a.frequency - b.frequency; });
        Phone.bookmarkList = all;
        Phone.renderBookmarks();
        Phone.band.marks();
        // the flags are made anew with the list: which of them go together is found again, and
        // the one that is tuned to is marked again
        Phone.flags.read();
        Phone.markBookmark(Phone.tuned());
    });

    // the flags have been put where their frequencies are, as what is seen is now
    after(BookmarkBar.prototype, 'position', function() { Phone.flags.lay(); });

    // the bookmarks say which mode they are in by its name, which is known when the modes are
    after(Modes, 'setModes', Phone.renderBookmarks);

    after(Mixer, 'available', function(on) {
        Phone.mixer = !!on;
        $('.ph-tabs [data-page=mixer]').prop('hidden', !on);
        if (!on && Phone.page === 'mixer') Phone.setPage('channels');
    });

    after(UI, 'toggleScanner', function() {
        $('.ph-scan').toggleClass('on', !!(scanner && scanner.isRunning()));
    });

    after(UI, 'toggleNR', function() {
        $('.openwebrx-nr-toggle').toggleClass('on', !!UI.nrEnabled);
        var fader = Fader.of(document.getElementById('openwebrx-panel-nr'));
        if (fader) fader.sync();
    });

    after(UI, 'toggleFree', function() {
        $('.ph-free').toggleClass('on', !!UI.free);
    });

    // how wide the band is can be chosen where the receiver offers more than one width
    after(window, 'sample_rate_show', function() {
        $('.ph-rate-row').prop('hidden', !(UI.rateChanges && samp_rates.length > 1));
    });

    // whenever the scale is drawn anew, or what is tuned to has moved on it
    after(window, 'mkenvelopes', function() { Phone.band.draw(); });

    // the scale carried on is there while nothing of the band is shown, and has no size before it is
    after(UI, 'setVisualization', function() { Phone.band.later(); });

    after(UI, 'showBubble', Phone.placeBubble);

    after(Waterfall, 'toggleContinuousRange', function() {
        $('.ph-levels-follow').toggleClass('on', !!Waterfall.measure_minmax_continuous);
    });

    // every time the receiver says how it is set up
    after(Gain, 'configure', function(config) {
        if (config && 'allow_center_freq_changes' in config) {
            $('.ph-band-row').prop('hidden', !config.allow_center_freq_changes);
        }
        if (config && 'center_freq' in config) Phone.showCenter(config.center_freq);
        $('.ph-page[data-page=gain]').attr('data-allowed', Gain.allowed && Gain.stages.length ? '1' : '0');
        // which profile it is on is put into the list of them right after this
        setTimeout(Phone.showProfile, 0);
    });

    after(Header.prototype, 'setDetails', function() {
        $('.ph-rx-name').text(this.el.find('.webrx-rx-title').text());
        $('.ph-rx-desc').text(this.el.find('.webrx-rx-desc').text());
    });

    // what goes wrong is written to the log, which is not in sight here
    after(window, 'divlog', function(what, wrong) {
        if (!wrong) return;
        if (Phone.page !== 'more') $('.ph-more-button').addClass('alert');
        Phone.say($('<div>').html(String(what)).text());
    });

    // somebody has written in the chat, which is in the log
    after(Chat, 'recvMessage', function() {
        if (Phone.page !== 'more') $('.ph-more-button').addClass('alert');
    });

    // behind controls that take all of the page, the waterfall is not drawn
    var draw = window.waterfall_add;
    window.waterfall_add = function() {
        if (Phone.detent === 'full') return;
        return draw.apply(this, arguments);
    };

    // the profiles there are: the list is filled when the receiver says which
    new MutationObserver(Phone.showProfile)
        .observe(document.getElementById('openwebrx-sdr-profiles-listbox'), {childList: true});

    // sliders that come later: the stages of the gain, the channels of the mixer
    var deck = document.getElementById('openwebrx-panels-container');
    new MutationObserver(function(records) {
        records.forEach(function(record) {
            Array.prototype.forEach.call(record.addedNodes, function(node) {
                if (node.nodeType === 1 && !node.classList.contains('ph-fader')) Phone.enhance(node);
            });
        });
    }).observe(deck, {childList: true, subtree: true});
};

// ------------------------------------------------------------------ start

// Before the receiver's code starts, which is when the page has loaded: it finds the page
// laid out, and the controls where they are going to be.
$(function() {
    // which layout this browser has chosen is said by the list of them, in either layout
    $('#openwebrx-layout-listbox').val(Phone.choice());
    if (!Phone.active) return;
    try {
        Phone.shell();
        Phone.receiverPanel();
        Phone.enhance(document.getElementById('openwebrx-panels-container'));
        Phone.keypad.build();
        Phone.chooser.build();
        Phone.follow();
        Phone.touches();

        // without the waterfall its room is the controls': from the start, not once the receiver has spoken
        UI.loadVisualization();
        Phone.band.set(Phone.store.get('overview', true), false);
        Phone.setDetent(Phone.store.get('detent', 'half'), false);
        Phone.setList('now');
        Phone.nowChanged();
        Phone.setPage(Phone.store.get('page', 'tune'));
    } catch (e) {
        // better the page of a desk than half of this one
        Phone.problem('could not lay the page out: ' + e);
        Phone.active = false;
        document.documentElement.classList.remove('ph');
    }
});
