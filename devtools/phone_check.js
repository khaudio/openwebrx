// Checks, in a real page, the layout for phones (htdocs/lib/Phone.js, Fader.js): that the page is laid
// out, that a fader does what a finger means, that what is touched is large enough to be touched, what
// the keys for a frequency do (for tuning, for the middle of the band, for a frequency outside of the
// band), how wide the band is, what the switches for the waterfall and the spectrum do, how the band is moved while neither
// is shown and past its edge ("Free"), the bar for all of the band and its switch ("Overview"), how
// a line of the mixer opens, and muting a channel at the mixer and in the list of its zone.
// Run it in the page of a receiver with screenshot.js, at the size of a phone:
//
//     node devtools/screenshot.js "http://receiver:8073/?layout=mobile" out.jpg --width 390 --height 720 \
//         --scale 2 --mobile --wait 10000 --eval-file devtools/phone_check.js
//
// It tunes and sets the squelch of its own session and puts both back. It changes nothing for anybody
// else: not the profile, not the gain, and not where the band is (what the page would ask of the
// receiver for that is kept from it, and the page is told what a receiver would answer). This is Chromium: what a finger means is worked out by our own
// code, which is what is checked here, and whether Safari then leaves the page alone is not.
(async function() {
    var results = [];
    var check = function(what, ok, detail) {
        results.push((ok ? 'ok    ' : 'FAIL  ') + what + (ok || detail === undefined ? '' : '  -> ' + JSON.stringify(detail)));
    };
    var sleep = function(ms) { return new Promise(function(r) { setTimeout(r, ms); }); };
    var size = function(el) { var r = el.getBoundingClientRect(); return {w: Math.round(r.width), h: Math.round(r.height)}; };

    if (typeof(Phone) === 'undefined') return ['FAIL  this receiver has no layout for phones'];
    check('the page is laid out for a phone', Phone.active && document.documentElement.classList.contains('ph'));
    if (!Phone.active) {
        results.push('      asked for with ?layout=mobile, or by a screen that is small and touched');
        return results;
    }
    check('every function of the page that the layout follows is there', Phone.problems.length === 0, Phone.problems);
    check('the stylesheet of the themes is out of the way', !document.getElementById('openwebrx-css-themes'));
    check('the page is drawn at its own size', /initial-scale=1\b/.test($('meta[name=viewport]').attr('content')), $('meta[name=viewport]').attr('content'));

    // ---- the pages
    var pages = ['tune', 'channels', 'gain', 'display'];
    var shownIn = function(page) {
        $('.ph-tabs [data-page=' + page + ']').click();
        var box = {tune: '.ph-page[data-page=tune]', gain: '.ph-page[data-page=gain]', display: '.ph-page[data-page=display]',
            channels: '#openwebrx-panels-container-left'}[page];
        return $(box).is(':visible') && document.body.getAttribute('data-ph-page') === page;
    };
    pages.forEach(function(page) { check('page ' + page + ' opens', shownIn(page)); });
    var order = $('.ph-tabs button').map(function() { return this.getAttribute('data-page'); }).get();
    check('the mixer stands next to the channels, whose channels it is about', order.indexOf('mixer') === order.indexOf('channels') + 1, order);
    var buttons = $('.openwebrx-modes .openwebrx-demodulator-button').map(function() { return this.getAttribute('data-modulation'); }).get();
    if (buttons.indexOf('zones') >= 0) check('Zones is the first of the modes', buttons[0] === 'zones', buttons.slice(0, 3));
    check('the page Gain says nothing about whose the gain is: that is said where it is allowed', !/everybody|global/i.test($('.ph-page[data-page=gain]').text()), $('.ph-page[data-page=gain]').text().slice(0, 80));
    $('.ph-more-button').click();
    check('the dots open what is not set while listening, as tall as the page',
        $('.ph-more-box').is(':visible') && document.body.getAttribute('data-ph-detent') === 'full');
    var inputs = $('#openwebrx-chat-inputs')[0].getBoundingClientRect();
    var next = $('#openwebrx-clock-utc')[0].getBoundingClientRect();
    check('the line the chat is written in does not lie over what follows it', inputs.bottom <= next.top + 1, [inputs.bottom, next.top]);
    $('.ph-more-button').click();
    $('.ph-tabs [data-page=tune]').click();
    check('a touch on the page that is open folds the controls away', (function() {
        $('.ph-tabs [data-page=tune]').click();
        var folded = document.body.getAttribute('data-ph-detent') === 'peek';
        $('.ph-tabs [data-page=tune]').click();
        return folded && document.body.getAttribute('data-ph-detent') === 'half';
    })());

    // ---- what is touched is large enough to be touched
    var small = [];
    $('.ph-now, .ph-more-button, .ph-profile, .ph-tabs button:visible, .ph-page[data-page=tune] button:visible, .ph-page[data-page=tune] .openwebrx-button:visible, .ph-fader-bar:visible').each(function() {
        var s = size(this);
        // a small button has more around it that takes the touch, which its box does not show
        var least = $(this).hasClass('ph-chip') || $(this).hasClass('openwebrx-demodulator-button') ? 32 : 40;
        if (Math.min(s.w, s.h) < least) small.push((this.className || this.tagName) + ' ' + s.w + 'x' + s.h);
    });
    check('what is touched at the top and on Tune is 40 pixels or more (32 for what stands next to something)', small.length === 0, small);
    var profile = size($('#openwebrx-sdr-profiles-listbox')[0]);
    check('the list of the profiles takes a touch on all of its name', profile.h >= 44 && profile.w >= 72, profile);
    // one that is shown: a flag by itself, or one that stands for several
    var flag = $('#openwebrx-bookmarks-container').find('.bookmark:not(.ph-grouped), .ph-cluster').filter(':visible')[0];
    if (flag) check('a bookmark over the scale is 30 pixels tall or more', size(flag).h >= 30, size(flag));

    // ---- the fader
    var input = document.querySelector('.openwebrx-squelch-slider');
    var fader = Fader.of(input);
    check('the squelch has a fader', !!fader);
    if (!fader) return results;
    var squelch = UI.getDemodulator().getSquelch();
    var frequency = UI.getFrequency();
    var bar = fader.bar, r = bar.getBoundingClientRect();
    var x0 = r.left + 60, y0 = r.top + r.height / 2, id = 40;
    // A finger: the browser reports it twice over, as a pointer and as a touch, and asks by the
    // touch whether it may scroll.
    var gesture = async function(moves, rest) {
        id++;
        var kept = [];
        var touch = function(type, x, y) {
            var t = new Touch({identifier: id, target: bar, clientX: x, clientY: y, pageX: x, pageY: y});
            var list = type === 'touchend' ? [] : [t];
            var ev = new TouchEvent(type, {touches: list, targetTouches: list, changedTouches: [t], bubbles: true, cancelable: true});
            bar.dispatchEvent(ev);
            return ev.defaultPrevented;
        };
        var pointer = function(type, x, y) {
            bar.dispatchEvent(new PointerEvent(type, {bubbles: true, cancelable: true, pointerId: id, pointerType: 'touch', isPrimary: true, clientX: x, clientY: y, button: 0}));
        };
        $(input).val(-72).trigger('change');
        pointer('pointerdown', x0, y0);
        touch('touchstart', x0, y0);
        var afterDown = input.value;
        if (rest) await sleep(rest);
        moves.forEach(function(m) {
            pointer('pointermove', x0 + m[0], y0 + m[1]);
            kept.push(touch('touchmove', x0 + m[0], y0 + m[1]));
        });
        var means = fader.drag && fader.drag.means;
        var last = moves[moves.length - 1] || [0, 0];
        // a browser that scrolls takes the touch away; one that was told not to lets it end
        pointer(means === 'scroll' ? 'pointercancel' : 'pointerup', x0 + last[0], y0 + last[1]);
        touch('touchend', x0 + last[0], y0 + last[1]);
        return {means: means, kept: kept.every(Boolean), scrolls: !kept.some(Boolean), down: afterDown, value: parseInt(input.value)};
    };

    var g = await gesture([[10, 1], [20, 2], [30, 2]]);
    check('a finger put on the fader changes nothing', g.down === '-72', g);
    check('sideways moves the fader, and the page is kept from scrolling', g.means === 'fader' && g.kept && g.value > -72, g);
    check('what the fader is moved to reaches the receiver', UI.getDemodulator().getSquelch() === g.value, [UI.getDemodulator().getSquelch(), g.value]);
    g = await gesture([[7, 10], [14, 20], [21, 30]]);
    check('at an angle, steeper than the diagonal, still moves the fader', g.means === 'fader' && g.kept && g.value > -72, g);
    g = await gesture([[2, 12], [3, 24], [4, 40]]);
    check('up and down scrolls the page, and the fader stays', g.means === 'scroll' && g.scrolls && g.value === -72, g);
    g = await gesture([[1, 12], [2, 24], [3, 40]], Fader.GRIP + 100);
    check('a finger that has rested on the fader has hold of it, wherever it goes', g.means === 'fader' && g.kept, g);
    g = await gesture([]);
    check('a tap changes nothing', g.value === -72, g);

    $(input).val(-100).trigger('change');
    check('set by the page, the fader follows', fader.valueEl.textContent.indexOf('100') >= 0, fader.valueEl.textContent);

    var plus = fader.el.querySelector('.ph-nudge[data-dir="1"]');
    var press = function(type) { plus.dispatchEvent(new PointerEvent(type, {bubbles: true, pointerId: 90, pointerType: 'touch', isPrimary: true, button: 0})); };
    $(input).val(-72).trigger('change');
    press('pointerdown');
    var down = input.value;
    press('pointerup');
    check('a button at an end goes a step when it is let go, not when it is touched', down === '-72' && input.value === '-71', [down, input.value]);
    press('pointerdown');
    press('pointercancel');
    check('a finger that came down on it to scroll has not pressed it', input.value === '-71', input.value);
    press('pointerdown');
    await sleep(Fader.REPEAT_AFTER + 250);
    press('pointerup');
    check('held, it goes step after step', parseInt(input.value) >= -68, input.value);

    var volume = document.getElementById('openwebrx-panel-volume');
    if (audioEngine.isStarted()) {
        var was = UI.volume;
        UI.setVolume(40);
        var vb = Fader.of(volume).bar, vr = vb.getBoundingClientRect();
        for (var i = 0; i < 2; i++) {
            vb.dispatchEvent(new PointerEvent('pointerdown', {bubbles: true, pointerId: 95 + i, pointerType: 'touch', isPrimary: true, clientX: vr.left + 50, clientY: vr.top + 20, button: 0}));
            vb.dispatchEvent(new PointerEvent('pointerup', {bubbles: true, pointerId: 95 + i, pointerType: 'touch', isPrimary: true, clientX: vr.left + 50, clientY: vr.top + 20, button: 0}));
        }
        check('two taps put a fader back to where it usually is', UI.volume === 100, UI.volume);
        UI.setVolume(was);
    } else {
        results.push('      the audio has not started here, so the volume was not tried');
    }

    // ---- entering a frequency
    $('.ph-sub').click();
    check('a touch on the frequency, or on what stands under it, brings up the keys', !$('.ph-keypad').prop('hidden'));
    var mhz = ((center_freq + 12500) / 1e6).toFixed(4);
    mhz.split('').forEach(function(k) { $('.ph-keypad [data-key="' + k + '"]').click(); });
    $('.ph-keypad [data-go="1000000"]').click();
    check('what is entered is tuned to', Math.abs(UI.getFrequency() - (center_freq + 12500)) < 1000 && $('.ph-keypad').prop('hidden'), UI.getFrequency());
    // where the receiver does not let its band be moved: this is what the page goes by
    var movesWas = UI.bandMoves;
    UI.bandMoves = false;
    $('.ph-freq').click();
    check('where the band cannot be moved, the keys are for tuning and nothing else', !$('.ph-keypad-what').is(':visible') && Phone.keypad.what === 'tune');
    '1'.split('').forEach(function(k) { $('.ph-keypad [data-key="' + k + '"]').click(); });
    $('.ph-keypad [data-go="1000"]').click();
    check('what is outside of the band is refused there, and said', !$('.ph-keypad').prop('hidden') && $('.ph-keypad-says').hasClass('wrong') && !$('.ph-keypad-move').is(':visible'), $('.ph-keypad-says').text());
    $('.ph-keypad [data-go="0"]').click();
    UI.bandMoves = movesWas;

    // ---- how wide what is listened to is
    var tap = function(el, id) {
        ['pointerdown', 'pointerup'].forEach(function(type) {
            var r = el.getBoundingClientRect();
            el.dispatchEvent(new PointerEvent(type, {bubbles: true, pointerId: id || 70, pointerType: 'touch', isPrimary: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, button: 0}));
        });
    };
    var widthInput = document.getElementById('ph-bandwidth');
    var width = Fader.of(widthInput);
    var listened = UI.getDemodulator();
    var edges = function() { var d = UI.getDemodulator(); return [d.low_cut, d.high_cut]; };
    check('Tune has a fader for how wide what is listened to is', !!width && $(width.el).is(':visible') && width.labelEl.textContent === 'Bandwidth', width && width.labelEl.textContent);
    if (width && typeof(listened.low_cut) === 'number' && typeof(listened.high_cut) === 'number') {
        var edgesWas = edges();
        var wide = edgesWas[1] - edgesWas[0];
        var stepOf = parseFloat(widthInput.step);
        check('it is at what the passband is, and says so', !widthInput.disabled && parseFloat(widthInput.value) === wide && width.valueEl.textContent === Phone.passband.says(wide),
            [widthInput.value, wide, width.valueEl.textContent]);
        check('it goes no wider than the filter of the mode takes', parseFloat(widthInput.max) >= wide && Phone.passband.forWidth(parseFloat(widthInput.max)).high <= listened.filter.limits.high
            && Phone.passband.forWidth(parseFloat(widthInput.max)).low >= listened.filter.limits.low, [widthInput.max, listened.filter.limits]);
        // a step narrower, by the button at its end
        tap(width.el.querySelector('.ph-nudge[data-dir="-1"]'), 71);
        var narrower = edges();
        check('a step narrower moves both edges of a passband that lies to both sides, each by its share',
            narrower[1] - narrower[0] === wide - stepOf && (edgesWas[0] >= 0 || edgesWas[1] <= 0 || Math.abs(narrower[0] / (wide - stepOf) - edgesWas[0] / wide) < 0.01),
            [edgesWas, narrower, stepOf]);
        check('the receiver is told, and the fader says what it is now', listened.state.low_cut === narrower[0] && listened.state.high_cut === narrower[1]
            && width.valueEl.textContent === Phone.passband.says(wide - stepOf), [listened.state.low_cut, listened.state.high_cut, width.valueEl.textContent]);
        var usualWidth = Phone.passband.usual();
        if (usualWidth !== null) {
            tap(width.bar, 72);
            tap(width.bar, 72);
            check('two taps put it back to what the mode has it at', edges()[1] - edges()[0] === usualWidth, [edges(), usualWidth]);
        }
        // a sideband: what is listened to lies to one side of what is tuned to
        var modeBefore = UI.getModulation();
        if (Modes.findByModulation('usb') && modeBefore !== 'usb') {
            UI.setModulation('usb');
            await sleep(300);
            var side = edges();
            if (typeof(side[0]) === 'number' && side[0] >= 0) {
                check('in another mode the fader is at what that mode has', parseFloat(widthInput.value) === side[1] - side[0], [widthInput.value, side]);
                tap(width.el.querySelector('.ph-nudge[data-dir="1"]'), 73);
                check('a passband to one side keeps the edge that is nearer to what is tuned to', edges()[0] === side[0] && edges()[1] === side[1] + parseFloat(widthInput.step), [side, edges()]);
                tap(width.el.querySelector('.ph-nudge[data-dir="-1"]'), 73);
            }
            UI.setModulation(modeBefore);
            await sleep(300);
        }
        // as it was
        UI.getDemodulator().moveBandpass(edgesWas[0], UI.getDemodulator().high_cut);
        UI.getDemodulator().moveBandpass(UI.getDemodulator().low_cut, edgesWas[1]);
        check('and the passband is as it was', edges().join() === edgesWas.join() && parseFloat(widthInput.value) === wide, [edges(), edgesWas, widthInput.value]);
    } else {
        results.push('      what is listened to here has no passband with two edges, so there was nothing to make wider or narrower');
        check('where there is no passband to set, the fader cannot be moved', !width || widthInput.disabled);
    }

    // ---- how wide a channel is, by its service: the receiver says which services there are in the
    // band (owrx.widths). Said here for it, about two made-up services, and put back afterwards.
    if (UI.getModulation() === 'nfm' && !UI.getDemodulator().get_secondary_demod()) {
        var widthsWere = UI.widths, tunedWas = UI.getFrequency();
        var wideAt = Math.round((center_freq + bandwidth / 8) / 1000) * 1000;
        var keysOf = ['bp-nfm@Check wide:nfm', 'bp-nfm@Check FM:nfm'];
        var storedWere = keysOf.map(function(k) { return localStorage.getItem(k); });
        keysOf.forEach(function(k) { localStorage.removeItem(k); });
        UI.setWidths([
            {name: 'Check FM', mode: 'nfm', width: 12500, key: 'Check FM:nfm', low: 0, high: 1e12},
            {name: 'Check wide', mode: 'nfm', width: 16000, key: 'Check wide:nfm', channels: [wideAt]}
        ]);
        var cut = function() { var d = UI.getDemodulator(); return [d.low_cut, d.high_cut]; };
        UI.setFrequency(wideAt + 25000, false);
        check('where no service says otherwise, FM starts at 12.5 kHz', cut().join() === '-6250,6250', cut());
        UI.setFrequency(wideAt, false);
        check('tuned to a channel of a wide service, it is 16 kHz, and the fader says so',
            cut().join() === '-8000,8000' && parseFloat(widthInput.value) === 16000 && width.valueEl.textContent === '16 kHz', [cut(), widthInput.value]);
        check('FM may go as wide as twice what is heard is taken at', UI.getDemodulator().filter.limits.high === audioEngine.getOutputRate(), UI.getDemodulator().filter.limits);
        Phone.passband.set(14000);
        UI.setFrequency(wideAt + 25000, false);
        check('set there, and tuned away, it is what is said elsewhere', cut().join() === '-6250,6250', cut());
        UI.setFrequency(wideAt, false);
        check('and back on that service, what was set there', cut().join() === '-7000,7000', cut());
        tap(width.bar, 74);
        tap(width.bar, 74);
        check('two taps put it back to what the service has', cut().join() === '-8000,8000', cut());
        UI.setWidths(widthsWere);
        keysOf.forEach(function(k, i) { if (storedWere[i] === null) localStorage.removeItem(k); else localStorage.setItem(k, storedWere[i]); });
        UI.setFrequency(tunedWas, false);
    } else {
        results.push('      not FM here, so how wide a channel of a service is was not tried');
    }

    // ---- a channel that somebody is on is marked, in one column and in two. Two lines as the page
    // makes them, put where the page puts them: what colours they are given does not depend on
    // their being seen.
    var lines = $('<div class="openwebrx-channels many"><div class="openwebrx-channel active"></div><div class="openwebrx-channel"></div></div>')
        .appendTo('#openwebrx-panel-metadata-channels .openwebrx-zone-sections');
    var colour = function(index) { return getComputedStyle(lines.children()[index]).backgroundColor; };
    var inTwo = colour(0), idle = colour(1);
    lines.removeClass('many');
    var inOne = colour(0);
    lines.remove();
    check('a channel that somebody is on is marked, in a zone of more than ten channels as in a smaller one', inTwo === inOne && inTwo !== idle, [inTwo, inOne, idle]);

    // ---- bookmarks
    $('.ph-tabs [data-page=channels]').click();
    $('.ph-seg [data-list=bookmarks]').click();
    var rows = $('.ph-bm');
    results.push('      ' + rows.length + ' bookmarks in this band');
    if (rows.length) {
        var b = rows.last();
        b.click();
        check('a touch on a bookmark in the list tunes to it', UI.getFrequency() === parseFloat(b.attr('data-frequency')) && b.hasClass('current'), UI.getFrequency());
        var bubble = document.getElementById('openwebrx-message-bubble').getBoundingClientRect();
        var scale = document.getElementById('openwebrx-frequency-container').getBoundingClientRect();
        check('its name is shown under the scale, not over the bookmarks there', bubble.top >= scale.bottom, [bubble.top, scale.bottom]);
        // its flag over the scale, with the view as narrow as it gets, where a flag stands by itself
        var zoomBefore = zoom_level;
        zoom_set(zoom_levels.length - 1);
        var flags = function() { return $('#openwebrx-bookmarks-container .bookmark'); };
        var marked = function() { return flags().filter('.selected'); };
        var its = flags().filter(function() { return $(this).data('frequency') === UI.getFrequency(); });
        check('the flag of that bookmark over the scale is marked, and no other', its.length > 0 && marked().length === its.length && marked().toArray().every(function(f) { return $(f).data('frequency') === UI.getFrequency(); }),
            [its.length, marked().length]);
        var others = flags().not('.selected').first();
        check('it stands out, and lies over the others', !others.length || (getComputedStyle(marked()[0]).backgroundColor !== getComputedStyle(others[0]).backgroundColor
            && parseInt(getComputedStyle(marked()[0]).zIndex) > (parseInt(getComputedStyle(others[0]).zIndex) || 0)),
            [getComputedStyle(marked()[0]).zIndex, others.length && getComputedStyle(others[0]).zIndex]);
        // tuned away from it by a step, and back by its flag
        var onIt = UI.getFrequency();
        UI.setFrequency(onIt + (onIt + 12500 <= center_freq + bandwidth / 2 ? 12500 : -12500), false);
        var stillOn = flags().filter(function() { return $(this).data('frequency') === UI.getFrequency(); }).length;
        check('tuned to something else, no flag is marked that is not tuned to', marked().length === stillOn && !b.hasClass('current'), [marked().length, stillOn]);
        its.first().click();
        check('a touch on the flag marks it, and its line in the list', UI.getFrequency() === onIt && its.first().hasClass('selected') && b.hasClass('current'), UI.getFrequency());
        check('with the view that narrow, the flag of what is tuned to stands by itself and is seen', !its.first().hasClass('ph-grouped') && its.first().is(':visible'));

        // ---- flags that would lie over each other are one flag
        zoom_set(0);
        var seenFlags = function() {
            return $('#openwebrx-bookmarks-container').find('.bookmark, .ph-cluster').filter(function() {
                var r = this.getBoundingClientRect();
                return r.width > 0 && r.right > 0 && r.left < window.innerWidth;
            }).toArray().sort(function(p, q) { return p.getBoundingClientRect().left - q.getBoundingClientRect().left; });
        };
        var lieOver = function() {
            var s = seenFlags(), n = 0;
            for (var i = 1; i < s.length; i++) if (s[i].getBoundingClientRect().left < s[i - 1].getBoundingClientRect().right - 0.5) n++;
            return n;
        };
        var grouping = function() { return Phone.flags.groups.map(function(g) { return g.length; }).join(); };
        var largest = function() {
            return Phone.flags.made.filter(function(m) { return m.group; }).sort(function(p, q) { return q.group.length - p.group.length; })[0];
        };
        var stoodFor = Phone.flags.groups.reduce(function(sum, g) { return sum + g.length; }, 0);
        check('with all of the band in sight, no flag over the scale lies over another, and every bookmark is stood for by one',
            lieOver() === 0 && stoodFor === Phone.flags.all.length && seenFlags().length > 0, [lieOver(), stoodFor, Phone.flags.all.length, seenFlags().length]);
        var several = largest();
        if (several) {
            var members = several.group;
            var says = several.el.children[1].textContent;
            check('a flag that stands for several has a name, says how many they are, and is large enough to touch',
                several.el.children[0].textContent !== '' && (/^\+/.test(says) ? parseInt(says.slice(1)) + 1 : parseInt(says)) === members.length && size(several.el).h >= 30 && size(several.el).w >= 44,
                [several.el.textContent, members.length, size(several.el)]);
            // moved sideways, nothing joins and nothing parts
            zoom_set(2);
            var groupedAs = grouping();
            Phone.band.setView(-bandwidth / 4);
            var movedAs = grouping();
            Phone.band.setView(bandwidth / 4);
            check('moving what is seen sideways joins nothing and parts nothing', groupedAs === movedAs && grouping() === groupedAs, [groupedAs, movedAs, grouping()]);
            zoom_set(0);
            several = largest();
            members = several.group;
            several.el.click();
            var lines = $('.ph-sheet .ph-bm');
            var order = lines.toArray().map(function(el) { return parseFloat(el.getAttribute('data-frequency')); });
            check('a touch on it brings up what it stands for, in the order of their frequencies',
                !$('.ph-sheet').prop('hidden') && lines.length === members.length && order.join() === order.slice().sort(function(p, q) { return p - q; }).join(), [lines.length, members.length]);
            var pick = lines.filter(function() { return !$(this).hasClass('current'); }).first();
            var pickHz = parseFloat(pick.attr('data-frequency'));
            var pickName = pick.find('.ph-bm-name').text();
            pick.click();
            check('a touch on one of them tunes to it, and puts them away', UI.getFrequency() === pickHz && $('.ph-sheet').prop('hidden'), [UI.getFrequency(), pickHz]);
            var named = Phone.flags.made.filter(function(m) { return m.group && m.group.some(function(f) { return f.hz === pickHz; }); })[0];
            check('the flag is then named after what is tuned to, and marked', !!named && named.el.children[0].textContent === pickName && named.el.classList.contains('selected') && lieOver() === 0,
                named && named.el.textContent);
            if (named) {
                named.el.click();
                var closer = $('.ph-sheet [data-sheet=zoom]');
                if (closer.is(':visible')) {
                    var groupsWere = Phone.flags.groups.length;
                    closer.click();
                    check('"Zoom in" shows that part of the band so wide that they begin to stand apart',
                        zoom_level > 0 && Phone.flags.groups.length > groupsWere && $('.ph-sheet').prop('hidden') && lieOver() === 0 && seenFlags().length > 1,
                        [zoom_level, groupsWere, Phone.flags.groups.length, lieOver(), seenFlags().length]);
                } else {
                    $('.ph-sheet [data-sheet=close]').click();
                }
            }
        } else {
            results.push('      no bookmarks of this band are close enough to each other to be shown as one');
        }
        zoom_set(zoomBefore);
    }

    // ---- moving the band, and past its edge. The receiver is not asked anything here: what the
    // page would ask of it is kept from it, and what it would answer is said to the page in its place.
    var view = function() { var s = get_visible_freq_range(); return [Math.round(s.start), Math.round(s.end)]; };
    var fingerY = 0;
    var touched = 200;
    // fingers on what the band is moved by: the waterfall, or what stands in for it
    var fingers = function(type, points) {
        var list = points.map(function(p) {
            return new Touch({identifier: p[0], target: canvas_container, clientX: p[1], clientY: fingerY, pageX: p[1], pageY: fingerY, screenX: p[1], screenY: fingerY});
        });
        var down = type === 'touchend' ? [] : list;
        canvas_container.dispatchEvent(new TouchEvent(type, {touches: down, targetTouches: down, changedTouches: list, bubbles: true, cancelable: true}));
    };
    var slide = function(from, to, hold) {
        touched++;
        fingers('touchstart', [[touched, from]]);
        for (var n = 1; n <= 8; n++) fingers('touchmove', [[touched, from + (to - from) * n / 8]]);
        if (!hold) fingers('touchend', [[touched, to]]);
    };
    var asked = [];
    var profilesAsked = [];
    var sending = ws.send;
    ws.send = function(m) {
        if (typeof(m) === 'string' && m.indexOf('"setfrequency"') >= 0) { asked.push(JSON.parse(m).params.frequency); return; }
        // nor is the receiver asked for a profile: that would be for everybody
        if (typeof(m) === 'string' && m.indexOf('"selectprofile"') >= 0) { profilesAsked.push(JSON.parse(m).params.profile); return; }
        return sending.call(ws, m);
    };
    var receiverSays = function(config) { on_ws_recv({data: JSON.stringify({type: 'config', value: config})}); };
    var centerWas = center_freq;
    var canMove = UI.bandMoves;
    var freeWas = UI.free;
    var zoomWas = zoom_level;
    var shownWas = [UI.waterfall, UI.spectrum];
    UI.setVisualization(true, false);
    UI.toggleFree(false);
    Phone.setDetent('half', false);
    $('.ph-tabs [data-page=tune]').click();
    // where the profile has the band is where the band is: a receiver says so, here it is said for it
    var profileList = document.getElementById('openwebrx-sdr-profiles-listbox');
    var profileName = function() { return $('.ph-profile-name').text(); };
    receiverSays({allow_center_freq_changes: true, profile_center_freq: centerWas});
    await sleep(400);
    var profileWas = profileName();
    check('with the band where its profile has it, the profile is named', profileWas !== '' && !band_moved() && profileList.value === currentprofile.toString(), [profileWas, profileList.value]);
    var waterfall = document.getElementById('webrx-canvas-background').getBoundingClientRect();
    fingerY = waterfall.top + waterfall.height / 2;
    check('where the receiver lets its band be moved, Tune has the button Free next to what moves it',
        $('.ph-free').is(':visible') && size($('.ph-free')[0]).h >= 32 && !$('.ph-free').hasClass('on'));
    zoom_set(3);
    // to the upper edge of the band
    for (var e = 0; e < 12; e++) slide(340, 40);
    var here = view();
    var perPixel = (here[1] - here[0]) / window.innerWidth;
    check('a finger moves what is seen up to the edge of the band', here[1] === Math.round(center_freq + bandwidth / 2), [here, center_freq + bandwidth / 2]);
    slide(300, 150);
    check('without Free, the edge of the band is where it stops', view().join() === here.join() && free_shift === 0 && asked.length === 0, [view(), free_shift, asked]);
    $('.ph-free').click();
    check('Free is switched on by its button, and says so', UI.free && UI.movesBand() && $('.ph-free').hasClass('on'));
    slide(300, 150, true);
    var held = view();
    check('with Free, the scale goes on past the edge under the finger, and the receiver is not asked yet',
        Math.abs(held[0] - here[0] - 150 * perPixel) < 2 * perPixel && asked.length === 0, [held[0] - here[0], 150 * perPixel, asked]);
    fingers('touchend', [[touched, 150]]);
    var middle = Math.round((held[0] + held[1]) / 2);
    check('let go, the receiver is asked once, for its band around what is seen', asked.length === 1 && Math.abs(asked[0] - middle) <= 500, [asked, middle]);
    var lines = function() { return document.querySelectorAll('#webrx-canvas-container canvas').length; };
    var drawnBefore = lines();
    receiverSays({center_freq: asked[0]});
    check('when the band has moved, what is seen is what it was', center_freq === asked[0] && free_shift === 0 && Math.abs(view()[0] - held[0]) <= 1 && Math.abs(view()[1] - held[1]) <= 1, [view(), held, free_shift]);
    await sleep(50);
    var pill = size(document.querySelector('.ph-profile'));
    check('a band that has been moved is no profile\'s: the place of the name is empty, and still large enough to touch',
        band_moved() && profileName() === '' && $(profileList).find('option:selected').hasClass('openwebrx-no-profile') && pill.w >= 72 && pill.h >= 40,
        [profileName(), profileList.selectedIndex, pill]);
    var moved = Array.prototype.map.call(document.querySelectorAll('#webrx-canvas-container canvas'), function(c) { return parseFloat(c.style.left) || 0; });
    check('and the waterfall that was drawn has gone with its frequencies', drawnBefore === 0 || moved.some(function(left) { return Math.abs(left + (asked[0] - centerWas) / bandwidth * 100) < 0.01; }), moved);
    slide(150, 300);
    check('moved back inside the band, the receiver is not asked again', asked.length === 1 && free_shift === 0, [asked, free_shift]);
    await sleep(200);

    // ---- the keys for a frequency, where the band can be moved: a frequency outside of it, and its middle
    var type = function(text) { text.split('').forEach(function(k) { $('.ph-keypad [data-key="' + k + '"]').click(); }); };
    var inMHz = function(hz) { return (hz / 1e6).toFixed(3); };
    var keysAt = function() { return Math.round($('.ph-keypad-keys')[0].getBoundingClientRect().top); };
    var offsetWas = UI.getDemodulator().get_offset_frequency();
    // three widths of the band further up, on a kilohertz
    var far = Math.round((center_freq + 3 * bandwidth) / 1000) * 1000 + 13000;
    asked.length = 0;
    $('.ph-freq').click();
    check('where the band can be moved, the keys say what else a number can be for, and come up for tuning',
        $('.ph-keypad-what').is(':visible') && Phone.keypad.what === 'tune' && $('.ph-keypad [data-what=tune]').hasClass('active') && size($('.ph-keypad [data-what=center]')[0]).h >= 32,
        [Phone.keypad.what, size($('.ph-keypad [data-what=center]')[0])]);
    var keysWere = keysAt();
    type(inMHz(far));
    $('.ph-keypad [data-go="1000000"]').click();
    check('a frequency outside of the band is not gone to at once: to move the band is offered, and nothing is asked of the receiver',
        !$('.ph-keypad').prop('hidden') && Phone.keypad.offered === far && $('.ph-keypad-move').is(':visible') && !$('.ph-keypad-says').hasClass('wrong') && asked.length === 0,
        [Phone.keypad.offered, far, asked]);
    var would = Phone.keypad.around(far).center;
    check('where the band would be is said, and whose it is, and what was entered has its unit',
        $('.ph-keypad-text').text().indexOf(parseFloat(((would - bandwidth / 2) / 1e6).toFixed(3)) + ' to ' + parseFloat(((would + bandwidth / 2) / 1e6).toFixed(3)) + ' MHz') >= 0
            && /every listener/.test($('.ph-keypad-text').text()) && $('.ph-keypad-unit').text() === 'MHz',
        [$('.ph-keypad-text').text(), $('.ph-keypad-unit').text()]);
    check('the keys stay where they were when that is said, and what is offered is large enough to touch', keysAt() === keysWere && size($('.ph-keypad-move')[0]).h >= 32, [keysWere, keysAt(), size($('.ph-keypad-move')[0])]);
    $('.ph-keypad [data-key=back]').click();
    check('with what was entered changed, the offer is gone', Phone.keypad.offered === null && !$('.ph-keypad-move').is(':visible'));
    type(inMHz(far).slice(-1));
    $('.ph-keypad [data-go="1000000"]').click();
    $('.ph-keypad-move').click();
    check('the offer taken, the receiver is asked once, for what was said, and where to tune when the band is there is in the address of the page',
        asked.length === 1 && asked[0] === would && $('.ph-keypad').prop('hidden') && location.hash.indexOf('freq=' + far) >= 0, [asked, would, location.hash]);
    receiverSays({center_freq: asked[0]});
    await sleep(400);
    check('when the band has moved, what was entered is tuned to, as far from the middle of the band as what was tuned to before',
        center_freq === asked[0] && UI.getFrequency() === far && Math.abs(UI.getDemodulator().get_offset_frequency() - offsetWas) <= 500,
        [center_freq, UI.getFrequency(), far, UI.getDemodulator().get_offset_frequency(), offsetWas]);

    asked.length = 0;
    $('.ph-freq').click();
    check('the keys come up for tuning again', Phone.keypad.what === 'tune');
    $('.ph-keypad [data-go="0"]').click();
    var centerRow = document.querySelector('.ph-center');
    check('next to what moves the band, Tune says where its middle is, large enough to touch',
        $(centerRow).is(':visible') && $('.ph-center-n').text() === Phone.frequencyText(center_freq).n && size(centerRow).h >= 40 && size(centerRow).w >= 120,
        [$('.ph-center-n').text(), size(centerRow)]);
    centerRow.click();
    check('a touch on it brings up the keys for the middle of the band', !$('.ph-keypad').prop('hidden') && Phone.keypad.what === 'center');
    $('.ph-keypad [data-go="0"]').click();
    $('.ph-freq').click();
    $('.ph-keypad [data-what=center]').click();
    check('"Center" chosen, what stands there is the middle of the band, and it is said whose the band is',
        Phone.keypad.what === 'center' && $('.ph-keypad [data-what=center]').hasClass('active') && $('.ph-keypad-entry').text() === Phone.frequencyText(center_freq).n
            && /every listener/.test($('.ph-keypad-text').text()) && keysAt() === keysWere,
        [$('.ph-keypad-entry').text(), $('.ph-keypad-text').text(), keysAt(), keysWere]);
    var middle2 = center_freq + 2000000;
    type(inMHz(middle2));
    $('.ph-keypad [data-go="1000000"]').click();
    check('a frequency entered as the middle of the band is asked of the receiver as it is', asked.length === 1 && asked[0] === middle2 && $('.ph-keypad').prop('hidden'), [asked, middle2]);
    receiverSays({center_freq: middle2});
    await sleep(400);
    var stillIn = Math.abs(far - middle2) <= bandwidth / 2;
    check('what is tuned to stays, if it is still in the band', center_freq === middle2 && (!stillIn || UI.getFrequency() === far), [center_freq, UI.getFrequency(), far, stillIn]);
    // a middle so far away that what is tuned to is not in the band any more
    var offsetNow = UI.getDemodulator().get_offset_frequency();
    var modeNow = UI.getModulation();
    var middle3 = middle2 + 4 * bandwidth;
    asked.length = 0;
    $('.ph-freq').click();
    $('.ph-keypad [data-what=center]').click();
    type(inMHz(middle3));
    $('.ph-keypad [data-go="1000000"]').click();
    receiverSays({center_freq: middle3});
    await sleep(400);
    check('what is tuned to is not in the band any more: it stays where it was in the band, in its mode',
        asked.length === 1 && asked[0] === middle3 && center_freq === middle3 && UI.getDemodulator().get_offset_frequency() === offsetNow && UI.getModulation() === modeNow,
        [asked, center_freq, UI.getDemodulator().get_offset_frequency(), offsetNow, UI.getModulation(), modeNow]);
    check('and Tune says where the middle of the band is now', $('.ph-center-n').text() === Phone.frequencyText(middle3).n, $('.ph-center-n').text());
    middle2 = middle3;
    asked.length = 0;
    $('.ph-freq').click();
    $('.ph-keypad [data-what=center]').click();
    type('1');
    $('.ph-keypad [data-go="1000"]').click();
    check('a middle that would put the band below nothing is turned away', asked.length === 0 && !$('.ph-keypad').prop('hidden') && $('.ph-keypad-says').hasClass('wrong'), $('.ph-keypad-text').text());
    $('.ph-keypad [data-key=back]').click();
    type(inMHz(middle2 + 1000000));
    $('.ph-keypad [data-go="1000000"]').click();
    // nothing is said to the page: a receiver that does not move its band says nothing
    await sleep(3400);
    check('a receiver that does not move its band is said to not have', asked.length === 1 && center_freq === middle2 && /did not move/.test($('#openwebrx-message-bubble').text()), [asked, $('#openwebrx-message-bubble').text()]);
    // What was drawn before a move of the band lies to the side. A touch on it is where it is on the
    // band, not where it is on that drawing.
    var aside = canvases.filter(function(c) { return c.openwebrx_left; })[0];
    if (aside) {
        var cr = aside.getBoundingClientRect(), wr = canvas_container.getBoundingClientRect();
        var xAt = Math.round(wr.left + wr.width * 0.4);
        var touchedAt = get_relative_x({target: aside, clientX: xAt, offsetX: xAt - cr.left});
        check('a touch on what was drawn before the band moved is where it is on the band', Math.abs(touchedAt - (xAt - wr.left)) < 1, [touchedAt, xAt - wr.left]);
    } else {
        results.push('      nothing drawn before a move of the band was there to be touched');
    }

    // ---- the band is still somewhere its profile does not have it: the way back is the profile
    check('however the band was moved, no profile is named', band_moved() && profileName() === '', [center_freq, profile_center_freq, profileName()]);
    profilesAsked.length = 0;
    profileList.value = currentprofile.toString();
    profileList.dispatchEvent(new Event('change', {bubbles: true}));
    check('the profile that was on can be chosen then, and the receiver is asked for it', profilesAsked.length === 1 && profilesAsked[0] === currentprofile.toString(), profilesAsked);

    // as it was: the page is told that the band is where the receiver has it
    receiverSays({center_freq: centerWas, profile_center_freq: centerWas, allow_center_freq_changes: canMove});
    await sleep(50);
    check('with the band back where the profile has it, the profile is named again, and nothing else is in the list',
        !band_moved() && profileName() === profileWas && profileList.value === currentprofile.toString() && !$(profileList).find('.openwebrx-no-profile').length,
        [profileName(), profileWas, profileList.value]);

    // ---- how wide the band is. The receiver is not asked for another width: that would be for
    // everybody. What the page would ask is kept, and the page is told what a receiver would say.
    var ratesAsked = [];
    var sendingRates = ws.send;
    ws.send = function(m) {
        if (typeof(m) === 'string' && m.indexOf('"setsamplerate"') >= 0) { ratesAsked.push(JSON.parse(m).params.rate); return; }
        return sendingRates.call(ws, m);
    };
    var wideWas = bandwidth, ratesWere = samp_rates.slice(), mayWas = UI.rateChanges;
    var rateList = document.getElementById('openwebrx-samp-rate-listbox');
    var rateRow = document.querySelector('.ph-rate-row');
    var halfAsWide = Math.round(wideWas / 2);
    $('.ph-tabs [data-page=tune]').click();
    receiverSays({allow_samp_rate_changes: false, samp_rates: [halfAsWide, wideWas], profile_samp_rate: wideWas});
    await sleep(120);
    check('where the receiver does not let listeners choose how wide its band is, Tune has nothing for it', !!rateRow && !$(rateRow).is(':visible'));
    receiverSays({allow_samp_rate_changes: true, samp_rates: [halfAsWide, wideWas], profile_samp_rate: wideWas});
    await sleep(120);
    check('where it does, Tune has a list for it, with where the band is, that says how wide it is',
        $(rateRow).is(':visible') && $(rateRow).closest('.ph-page').attr('data-page') === 'tune' && $(rateRow).find('.ph-row-label').text() === Phone.RATE
            && parseInt(rateList.value) === wideWas && $(rateList).find('option:selected').text() === sample_rate_text(wideWas) && size(rateRow).h >= 44,
        [$(rateRow).find('.ph-row-label').text(), rateList.value, size(rateRow)]);
    check('a width is said as what it is, with no more digits than it has',
        sample_rate_text(10000000) === '10 MHz' && sample_rate_text(12500000) === '12.5 MHz' && sample_rate_text(2048000) === '2.048 MHz' && sample_rate_text(250000) === '250 kHz');
    // tuned to where the narrower band will not reach
    var modeBeforeRate = UI.getModulation();
    var farOut = Math.round((center_freq + wideWas * 0.4) / 1000) * 1000;
    UI.setFrequency(farOut, false);
    asked.length = 0;
    rateList.value = String(halfAsWide);
    rateList.dispatchEvent(new Event('change', {bubbles: true}));
    check('another width is asked of the receiver, and the list says what is set until the receiver says otherwise',
        ratesAsked.length === 1 && ratesAsked[0] === halfAsWide && parseInt(rateList.value) === wideWas && bandwidth === wideWas, [ratesAsked, rateList.value]);
    var usableHalf = halfAsWide / 2 * (1 - 2 * BAND_EDGE);
    check('narrower, and where the band can be moved, it is moved by as little as keeps what is listened to inside',
        asked.length === 1 && Math.abs(farOut - asked[0]) <= usableHalf + 500 && Math.abs(farOut - asked[0]) >= usableHalf - 1500, [asked, farOut, usableHalf]);
    // a receiver that refuses says what is set
    on_ws_recv({data: JSON.stringify({type: 'samp_rate', value: wideWas})});
    check('refused, the list is where it was', parseInt(rateList.value) === wideWas && !band_moved());
    // a receiver that does it says the new width, and what the profile has
    zoom_set(Math.min(3, zoom_levels.length - 1));
    receiverSays({samp_rate: halfAsWide, profile_samp_rate: wideWas, profile_center_freq: centerWas});
    await sleep(400);
    var seenAfter = get_visible_freq_range();
    check('made narrower, the band is that wide on the page, and all of it is shown',
        bandwidth === halfAsWide && parseInt(rateList.value) === halfAsWide && zoom_level === 0 && Math.abs(seenAfter.bw - halfAsWide) < 2, [bandwidth, rateList.value, zoom_level, seenAfter.bw]);
    // the receiver did not move the band here (what was asked was kept from it): what was listened
    // to is outside, and the page goes to the nearest it can, in the same mode
    check('what is tuned to is inside of it, as near as it can be to where it was, in the same mode',
        Math.abs(UI.getFrequency() - center_freq) <= halfAsWide / 2 && Math.abs(UI.getFrequency() - (center_freq + usableHalf)) < 2000 && UI.getModulation() === modeBeforeRate,
        [UI.getFrequency(), center_freq + usableHalf, UI.getModulation(), modeBeforeRate]);
    check('a band that is not as wide as its profile has it is no profile\'s: none is named', band_moved() && profileName() === '', [profileName()]);
    profilesAsked.length = 0;
    var sendingProfiles = ws.send;
    ws.send = function(m) {
        if (typeof(m) === 'string' && m.indexOf('"selectprofile"') >= 0) { profilesAsked.push(JSON.parse(m).params.profile); return; }
        return sendingProfiles.call(ws, m);
    };
    profileList.value = currentprofile.toString();
    profileList.dispatchEvent(new Event('change', {bubbles: true}));
    check('and the profile is what is chosen to get it back', profilesAsked.length === 1 && profilesAsked[0] === currentprofile.toString(), profilesAsked);
    // as it was
    receiverSays({samp_rate: wideWas, profile_samp_rate: wideWas, profile_center_freq: centerWas, allow_samp_rate_changes: mayWas, samp_rates: ratesWere});
    await sleep(400);
    check('as wide as the profile has it again, the profile is named again', !band_moved() && profileName() === profileWas && bandwidth === wideWas, [profileName(), bandwidth]);

    ws.send = sending;
    await sleep(300);
    UI.toggleFree(freeWas);
    zoom_set(zoomWas);
    UI.setVisualization(shownWas[0], shownWas[1]);
    check('and the page is back where the receiver is', center_freq === centerWas && free_shift === 0, [center_freq, centerWas]);

    // ---- the waterfall and the spectrum, and the one switch over both
    var said = [];
    var realSend = ws.send.bind(ws);
    ws.send = function(m) {
        if (typeof(m) === 'string' && m.indexOf('"waterfall"') >= 0) said.push(JSON.parse(m).params.on);
        return realSend(m);
    };
    var wanted = [UI.waterfall, UI.spectrum];
    var tall = function(what) {
        var el = document.getElementById(what) || document.querySelector(what);
        return Math.round(el.getBoundingClientRect().height);
    };
    $('.ph-tabs [data-page=display]').click();
    var all = document.getElementById('openwebrx-visualization-checkbox');
    var wf = document.getElementById('openwebrx-waterfall-checkbox');
    var sp = document.getElementById('openwebrx-spectrum-checkbox');
    var are = function() { return [all.checked, wf.checked, sp.checked, UI.waterfall, UI.spectrum].map(Number).join(''); };
    check('Display has a switch for the waterfall, one for the spectrum, and one over both',
        $(all).is(':visible') && $(wf).is(':visible') && $(sp).is(':visible') && all.checked === (UI.waterfall || UI.spectrum), are());
    var under = wf.closest('.ph-under');
    check('the two stand set in under the one that switches both',
        !!under && under.contains(sp) && !under.contains(all) && wf.getBoundingClientRect().top > all.getBoundingClientRect().top
            && $(wf).closest('.ph-row').find('.ph-row-label')[0].getBoundingClientRect().left > $(all).closest('.ph-row').find('.ph-row-label')[0].getBoundingClientRect().left);
    UI.setVisualization(true, false);
    await sleep(1500);
    var drawn = lines();
    var deckBefore = tall('openwebrx-panels-container');

    // the waterfall is the only one that is on: off, there is nothing left to send
    said.length = 0;
    wf.click();
    check('the last of the two switched off, the one over both is off, and the receiver is told', are() === '00000' && said.join() === 'false', [are(), said]);
    await sleep(1200);
    check('nothing of it is drawn any more', drawn > 0 && lines() === 0, [drawn, lines()]);
    check('most of its room goes to the controls, and the scale stays',
        tall('webrx-canvas-background') < 80 && tall('openwebrx-frequency-container') > 40 && tall('openwebrx-panels-container') > deckBefore,
        [tall('webrx-canvas-background'), tall('openwebrx-frequency-container'), deckBefore, tall('openwebrx-panels-container')]);

    // ---- with nothing of the band shown, it is still moved: by the scale carried on, and by the bar under it
    var barWas = Phone.band.on;
    Phone.band.set(true, false);
    await sleep(100);
    var strip = document.getElementById('webrx-canvas-background').getBoundingClientRect();
    var bandBar = document.querySelector('.ph-overview');
    check('what is left of its place is something to move the band by, as tall as a finger needs',
        strip.height >= 44 && $('.ph-ruler').is(':visible') && $(bandBar).is(':visible') && size(bandBar).h >= 40, [Math.round(strip.height), size(bandBar)]);
    fingerY = strip.top + strip.height / 2;
    var press = function(el) {
        ['pointerdown', 'pointerup'].forEach(function(type) {
            el.dispatchEvent(new PointerEvent(type, {bubbles: true, pointerId: 61, pointerType: 'touch', isPrimary: true, button: 0}));
        });
    };
    zoomWas = zoom_level;
    freeWas = UI.free;
    UI.toggleFree(false);
    zoom_set(0);
    var all0 = view();
    check('the bar shows all of the band as seen, and has nothing wider to offer', $('.ph-overview-row [data-view=out]').prop('disabled') && size(bandBar.children[1]).w >= size(bandBar).w - 2, size(bandBar.children[1]));
    press(document.querySelector('.ph-overview-row [data-view=in]'));
    press(document.querySelector('.ph-overview-row [data-view=in]'));
    press(document.querySelector('.ph-overview-row [data-view=in]'));
    var narrow = view();
    perPixel = (narrow[1] - narrow[0]) / window.innerWidth;
    // where what is tuned to is on the screen: that is where it stays while it is seen
    var tunedHz = function() { return center_freq + UI.getDemodulator().get_offset_frequency(); };
    var where = function(seen) { return (tunedHz() - seen[0]) / (seen[1] - seen[0]); };
    var withinBand = function(seen) {
        return seen[0] >= center_freq - bandwidth / 2 - 1 && seen[1] <= center_freq + bandwidth / 2 + 1;
    };
    var twoPixels = 2 / window.innerWidth;
    var wasAt = where(all0);
    check('the button at its end shows less of the band, with what is tuned to where it was on the screen',
        zoom_level === 3 && narrow[1] - narrow[0] < all0[1] - all0[0] && withinBand(narrow)
            && Math.abs(where(narrow) - wasAt) < twoPixels, [zoom_level, all0, narrow, wasAt, where(narrow)]);
    press(document.querySelector('.ph-overview-row [data-view=out]'));
    check('and so does the one that shows more', zoom_level === 2 && Math.abs(where(view()) - wasAt) < twoPixels, [view(), wasAt, where(view())]);
    // moved away from what is tuned to, so that it is not seen any more: the middle of what is seen stays
    var tunedThen = tunedHz();
    var seenThen = view();
    Phone.band.setView(tunedThen - center_freq + (tunedThen > center_freq ? -1 : 1) * (seenThen[1] - seenThen[0]) * 1.5);
    var away = view();
    var middleAway = (away[0] + away[1]) / 2;
    press(document.querySelector('.ph-overview-row [data-view=in]'));
    var back = view();
    check('what is tuned to not seen at all, the middle of what is seen stays in the middle',
        (tunedThen < away[0] || tunedThen > away[1]) && zoom_level === 3 && Math.abs((back[0] + back[1]) / 2 - middleAway) < 2 * perPixel,
        [away, back, middleAway]);
    // near an edge of the band there is no room to keep it where it was: what is seen stops at the
    // edge, what is tuned to moves on the screen with it, and the band is not moved
    var nearEdge = Math.round((center_freq + bandwidth * 0.44) / 1000) * 1000;
    UI.setFrequency(nearEdge, false);
    var deep = Math.min(6, zoom_levels.length - 1);
    zoom_set(deep);
    Phone.band.setView(nearEdge - center_freq);
    var atDeep = where(view());
    press(document.querySelector('.ph-overview-row [data-view=out]'));
    press(document.querySelector('.ph-overview-row [data-view=out]'));
    var atEdge = view();
    check('near an edge of the band, what is seen stops at the edge, with what is tuned to in it, and the band is not moved',
        zoom_level === deep - 2 && withinBand(atEdge) && Math.abs(atEdge[1] - (center_freq + bandwidth / 2)) < 2
            && nearEdge >= atEdge[0] && nearEdge <= atEdge[1] && where(atEdge) !== atDeep && free_shift === 0 && !free_asked,
        [atEdge, nearEdge, center_freq + bandwidth / 2, atDeep, where(atEdge), free_shift]);
    UI.setFrequency(tunedThen, false);
    // the buttons of Display do it the same way
    zoom_set(1);
    var beforeDisplay = view();
    var atDisplay = where(beforeDisplay);
    $('.ph-page [data-zoom=in]').first().click();
    check('the zoom of the page Display does it the same way',
        zoom_level === 2 && Math.abs(where(view()) - atDisplay) < twoPixels, [beforeDisplay, view(), atDisplay, where(view())]);
    zoom_set(0);
    press(document.querySelector('.ph-overview-row [data-view=in]'));
    press(document.querySelector('.ph-overview-row [data-view=in]'));
    press(document.querySelector('.ph-overview-row [data-view=in]'));
    narrow = view();
    slide(280, 200);
    check('a finger on the scale carried on moves the band by as much as it moves', Math.abs(view()[0] - narrow[0] - 80 * perPixel) < 2 * perPixel, [view()[0] - narrow[0], 80 * perPixel]);
    var zoomBefore = zoom_level;
    touched += 2;
    fingers('touchstart', [[touched, 150]]);
    fingers('touchstart', [[touched, 150], [touched + 1, 250]]);
    fingers('touchmove', [[touched, 60], [touched + 1, 340]]);
    fingers('touchend', [[touched + 1, 340]]);
    fingers('touchend', [[touched, 60]]);
    check('two fingers moved apart on it show less of the band', zoom_level > zoomBefore, [zoomBefore, zoom_level]);
    // A pinch zooms about the place between the fingers, so that somebody who has taken the view to
    // a signal they are not tuned to can zoom in on it. It used to fetch the view back to what is
    // tuned to, wherever the view had been taken.
    var underX = function(x) { var s = get_visible_freq_range(); return s.start + (x / waterfallWidth()) * s.bw; };
    zoom_set(3);
    var seenNow = view();
    var awayBy = (tunedHz() > center_freq ? -1 : 1) * (seenNow[1] - seenNow[0]) * 1.5;
    Phone.band.setView(tunedHz() - center_freq + awayBy);
    var elsewhere = view();
    var underWas = underX(200);
    var pinchFrom = zoom_level;
    touched += 2;
    fingers('touchstart', [[touched, 150]]);
    fingers('touchstart', [[touched, 150], [touched + 1, 250]]);
    fingers('touchmove', [[touched, 60], [touched + 1, 340]]);
    fingers('touchend', [[touched + 1, 340]]);
    fingers('touchend', [[touched, 60]]);
    var pinched = view();
    var pinchPixel = (pinched[1] - pinched[0]) / waterfallWidth();
    check('a pinch shows less of the band about the place between the fingers, and does not fetch the view back to what is tuned to',
        (tunedHz() < elsewhere[0] || tunedHz() > elsewhere[1]) && zoom_level > pinchFrom
            && Math.abs(underX(200) - underWas) < 2 * pinchPixel && (tunedHz() < pinched[0] || tunedHz() > pinched[1]),
        [elsewhere, pinched, underWas, underX(200), tunedHz()]);
    // and the buttons are as they were: about what is tuned to
    press(document.querySelector('.ph-overview-row [data-view=in]'));
    check('and the buttons still zoom about what is tuned to, which the pinch left out of sight',
        Math.abs((view()[0] + view()[1]) / 2 - (pinched[0] + pinched[1]) / 2) < 2 * pinchPixel, [pinched, view()]);
    zoom_set(3);
    Phone.band.setView(0);
    touched++;
    fingers('touchstart', [[touched, 250]]);
    fingers('touchend', [[touched, 250]]);
    here = view();
    check('a touch on it tunes to where it is', Math.abs(UI.getFrequency() - (here[0] + (here[1] - here[0]) * 250 / window.innerWidth)) < 2 * perPixel + tuning_step, UI.getFrequency());
    // ---- what follows a pointer, under a finger ("Show pointer frequency")
    // The frequency under the pointer is shown beside it where somebody has asked for that. A
    // finger is not a pointer that hovers: it showed this while the band was moved, over whatever
    // lay there, and left it behind where the finger went up.
    var crossWas = !!document.querySelector('.webrx-cross-freq');
    UI.toggleCrossFreq(true);
    var cross = function() {
        var el = document.querySelector('.webrx-cross-freq');
        return el && getComputedStyle(el).display !== 'none';
    };
    touched++;
    fingers('touchstart', [[touched, 150]]);
    fingers('touchmove', [[touched, 230]]);
    var whileDragging = cross();
    fingers('touchmove', [[touched, 300]]);
    fingers('touchend', [[touched, 300]]);
    check('what follows a pointer does not follow a finger, and is not left on the page when it goes',
        !whileDragging && !cross(), [whileDragging, cross()]);
    // a pointer that hovers still has it, and nothing is left when a button goes down or up
    var mouse = function(type, x, buttons) {
        canvas_container.dispatchEvent(new MouseEvent(type, {bubbles: true, cancelable: true,
            clientX: x, clientY: fingerY, buttons: buttons || 0, button: 0}));
    };
    mouse('mousemove', 220);
    var hovering = cross();
    mouse('mouseup', 220);
    check('a pointer that hovers has it, and a button that goes up takes it away', hovering && !cross(), [hovering, cross()]);
    UI.toggleCrossFreq(crossWas);

    var b = bandBar.getBoundingClientRect();
    var onBar = function(type, x) {
        bandBar.dispatchEvent(new PointerEvent(type, {bubbles: true, cancelable: true, pointerId: 62, pointerType: 'touch', isPrimary: true, clientX: x, clientY: b.top + b.height / 2, button: 0}));
    };
    var w = bandBar.children[1].getBoundingClientRect();
    here = view();
    onBar('pointerdown', w.left + w.width / 2);
    onBar('pointermove', w.left + w.width / 2 + 24);
    onBar('pointerup', w.left + w.width / 2 + 24);
    check('what is seen is moved along the bar', Math.abs(view()[0] - here[0] - 24 / b.width * bandwidth) < 1000, [view()[0] - here[0], 24 / b.width * bandwidth]);
    onBar('pointerdown', b.left + 3);
    onBar('pointerup', b.left + 3);
    check('a touch on the bar beside what is seen brings it there', view()[0] === Math.round(center_freq - bandwidth / 2), [view()[0], center_freq - bandwidth / 2]);

    // ---- the bar is there by its switch ("Overview"), whatever is shown of the band
    var rect = function(what) { return (document.getElementById(what) || document.querySelector(what)).getBoundingClientRect(); };
    var barSwitch = document.getElementById('ph-overview-checkbox');
    var before = $(barSwitch).closest('.ph-row').prev();
    check('Display has a switch for it, under the zoom, and it is on', $(barSwitch).is(':visible') && barSwitch.checked && before.find('[data-zoom]').length > 0 && size(barSwitch).h >= 32, before.text());
    barSwitch.click();
    await sleep(100);
    check('switched off, it is gone, and the scale carried on is still there to move the band by',
        !Phone.band.on && !$(bandBar).is(':visible') && $('.ph-ruler').is(':visible') && rect('webrx-canvas-background').height >= 44, rect('webrx-canvas-background').height);
    check('this browser keeps that', Phone.store.get('overview', true) === false);
    UI.setVisualization(true, false);
    Phone.setDetent('half', false);
    await sleep(300);
    var roomWithout = rect('webrx-canvas-background').height;
    check('and with the waterfall shown there is no bar either', !$(bandBar).is(':visible') && roomWithout > 60, roomWithout);
    barSwitch.click();
    await sleep(300);
    var wfBox = rect('webrx-canvas-background'), barBox = bandBar.getBoundingClientRect(), deckBox = rect('openwebrx-panels-container');
    check('switched on, it is under the waterfall and over the controls, as tall as a finger needs',
        Phone.band.on && $(bandBar).is(':visible') && barBox.height >= 40 && barBox.top >= wfBox.bottom - 1 && barBox.bottom <= deckBox.top + 1 && wfBox.height > 60 && wfBox.height < roomWithout,
        [Math.round(wfBox.top), Math.round(wfBox.height), Math.round(barBox.top), Math.round(barBox.height), Math.round(deckBox.top), roomWithout]);
    zoom_set(3);
    Phone.band.setView(0);
    await sleep(50);
    b = bandBar.getBoundingClientRect();
    w = bandBar.children[1].getBoundingClientRect();
    var share = (view()[1] - view()[0]) / bandwidth;
    check('what is seen of the waterfall is marked on it, as wide as its share of the band and in its place',
        Math.abs(w.width - Math.max(Phone.band.LEAST, share * b.width)) < 2 && Math.abs((w.left + w.width / 2) - (b.left + b.width / 2)) < 2, [Math.round(w.width), share * b.width, Math.round(w.left), Math.round(b.left)]);
    here = view();
    onBar('pointerdown', w.left + w.width / 2);
    onBar('pointermove', w.left + w.width / 2 - 30);
    onBar('pointerup', w.left + w.width / 2 - 30);
    check('moved along the bar, the waterfall goes with it', Math.abs(view()[0] - here[0] + 30 / b.width * bandwidth) < 1000 && Math.abs(parseFloat(canvas_container.style.left) - zoom_offset_px) < 1, [view()[0] - here[0], -30 / b.width * bandwidth, canvas_container.style.left, zoom_offset_px]);
    press(document.querySelector('.ph-overview-row [data-view=out]'));
    check('and the buttons at its ends make what is seen wider and narrower', zoom_level === 2, zoom_level);
    Phone.setDetent('full', false);
    await sleep(100);
    check('behind controls that take all of the page it is not there', !$(bandBar).is(':visible'));
    Phone.setDetent('half', false);
    UI.setVisualization(false, true);
    await sleep(500);
    barBox = bandBar.getBoundingClientRect();
    check('with the spectrum by itself it is there, under the scale', $(bandBar).is(':visible') && barBox.top >= rect('openwebrx-frequency-container').bottom - 1 && barBox.bottom <= rect('openwebrx-panels-container').top + 1,
        [Math.round(barBox.top), Math.round(rect('openwebrx-frequency-container').bottom), Math.round(rect('openwebrx-panels-container').top)]);
    // as it was for what follows: nothing of the band shown, and the waterfall what was shown last
    UI.setVisualization(true, false);
    UI.setVisualization(false, false);
    await sleep(300);

    UI.toggleFree(freeWas);
    zoom_set(zoomWas);
    UI.toggleScanner(true);
    check('the scanner says what it needs, and does not start', !scanner.isRunning() && /Visualization/.test($('#openwebrx-message-bubble').text()), $('#openwebrx-message-bubble').text());
    check('what is chosen is kept by this browser', UI.wantsWaterfall() === false && UI.wantsSpectrum() === false);
    said.length = 0;
    all.click();
    check('switched on again, what was on comes back, and the receiver is told', are() === '11010' && said.join() === 'true', [are(), said]);
    await sleep(1500);
    check('and it is drawn again', lines() > 0, lines());

    // both, then the spectrum by itself: the receiver goes on sending, which nobody has to tell it
    said.length = 0;
    sp.click();
    check('the spectrum switched on as well changes nothing for the receiver', are() === '11111' && said.length === 0, [are(), said]);
    await sleep(900);
    var strip = tall('.openwebrx-spectrum-container');
    wf.click();
    check('the waterfall switched off with the spectrum on leaves the one over both on, and the receiver sending', are() === '10101' && said.length === 0, [are(), said]);
    await sleep(1300);
    check('the spectrum is not left as it was: it goes on being drawn', lines() === 0 && spectrum.timer && spectrum.data.length > 0, [lines(), !!spectrum.timer, spectrum.data.length]);
    var before = Array.prototype.slice.call(spectrum.data, 0, 400).join();
    await sleep(700);
    check('and it is of now', before !== Array.prototype.slice.call(spectrum.data, 0, 400).join());
    check('by itself it is taller than as a strip over the waterfall', strip > 30 && tall('.openwebrx-spectrum-container') > strip + 30, [strip, tall('.openwebrx-spectrum-container')]);
    var refused = [];
    var realBubble = UI.showBubble;
    UI.showBubble = function(text) { refused.push(text); return realBubble.apply(this, arguments); };
    UI.toggleScanner(true);
    UI.showBubble = realBubble;
    // it starts only where a bookmark is marked to be scanned
    var toScan = bookmarks.getAllBookmarks().some(function(b) { return !!b.scannable && !!b.frequency && !!b.modulation; });
    check('with the spectrum alone the scanner is not turned away', refused.length === 0 && scanner.isRunning() === toScan, [refused, scanner.isRunning(), toScan]);
    if (!toScan) results.push('      no bookmark here is marked to be scanned, so it had nothing to start for');
    UI.toggleScanner(false);

    // off and on by the one over both
    said.length = 0;
    all.click();
    check('the one over both switched off, both are off', are() === '00000' && said.join() === 'false', [are(), said]);
    await sleep(600);
    check('and the spectrum is gone, not standing still', tall('.openwebrx-spectrum-container') === 0 && !spectrum.timer, [tall('.openwebrx-spectrum-container'), !!spectrum.timer]);
    said.length = 0;
    all.click();
    check('switched on, it is the spectrum by itself again, as it was when it was last on', are() === '10101' && said.join() === 'true', [are(), said]);
    all.click();
    said.length = 0;
    wf.click();
    check('one of the two switched on switches on the one over both', are() === '11010' && said.join() === 'true', [are(), said]);
    UI.setVisualization(wanted[0], wanted[1]);
    Phone.band.set(barWas);
    ws.send = realSend;

    // ---- the mixer: the dots of a line, and what is behind them
    var faked = !Phone.mixer;
    if (faked) {
        // what a receiver would say that is listened to in the mode Zones: nothing is sent for this
        Mixer.available(true);
    }
    $('.ph-tabs [data-page=mixer]').click();
    if (faked) {
        Mixer.channels({margin: [12], channels: [1, 2, 3, 4, 5, 6, 7, 8].map(function(n) {
            return {zone: 'Made up', id: 'made-up', frequency: 462537500 + n * 25000, name: 'Channel ' + n, trim: 0, sq: 0};
        })});
    }
    Phone.setDetent('half', false);
    await sleep(300);
    var mixerBox = document.querySelector('.ph-mixer-box');
    var channels = document.querySelectorAll('.openwebrx-mixer-channel');
    check('the mixer has a line for every channel', $(mixerBox).is(':visible') && channels.length > 0, channels.length);
    if (channels.length) {
        var smallDots = [];
        $('.openwebrx-mixer-more:visible').each(function() { var s = size(this); if (s.w < 44 || s.h < 44) smallDots.push(s.w + 'x' + s.h); });
        check('the dots of a line are 44 pixels or more each way', smallDots.length === 0, smallDots);
        // the last line that there is: what opens out of it would be below what can be seen
        var line = channels[channels.length - 1];
        var dots = line.querySelector('.openwebrx-mixer-more');
        var extra = line.querySelector('.openwebrx-mixer-extra');
        mixerBox.scrollTop = 0;
        mixerBox.scrollTop = Math.max(0, line.getBoundingClientRect().bottom - mixerBox.getBoundingClientRect().bottom + 6);
        var at = function() {
            var n = line.querySelector('.name').getBoundingClientRect(), f = line.querySelector('.ph-fader').getBoundingClientRect();
            return [Math.round(n.left), Math.round(f.left), Math.round(f.width)].join();
        };
        var where = at();
        dots.click();
        var moving = !!extra.unfolding;
        check('a touch on the dots opens what is behind them at once, and the dots say so', line.classList.contains('open') && dots.classList.contains('highlighted') && $(extra).is(':visible'));
        check('nothing in the line moves aside for that', at() === where, [where, at()]);
        await sleep(Mixer.UNFOLD + 250);
        var lb = line.getBoundingClientRect(), bb = mixerBox.getBoundingClientRect();
        check('it opens out of its line, quickly, and all of it is in sight when it has',
            (moving || window.matchMedia('(prefers-reduced-motion: reduce)').matches) && !extra.unfolding && extra.style.overflow === ''
                && lb.bottom <= bb.bottom && lb.top >= bb.top && tall('openwebrx-panels-container') > 0 && extra.getBoundingClientRect().height > 60,
            [moving, !!extra.unfolding, Math.round(lb.top - bb.top), Math.round(bb.bottom - lb.bottom), Math.round(extra.getBoundingClientRect().height)]);
        var edge = getComputedStyle(line);
        check('the line and what came out of it are one block, with an edge around both', edge.boxShadow !== 'none' && edge.backgroundColor !== getComputedStyle(channels[0]).backgroundColor, [edge.boxShadow, edge.backgroundColor]);
        dots.click();
        dots.click();
        await sleep(Mixer.UNFOLD + 250);
        check('touched again while it closes, it is open', line.classList.contains('open') && dots.classList.contains('highlighted') && extra.getBoundingClientRect().height > 60);
        dots.click();
        check('closing, the dots say so at once', !dots.classList.contains('highlighted'));
        await sleep(Mixer.UNFOLD + 250);
        check('and it is closed', !line.classList.contains('open') && !$(extra).is(':visible'));

        // ---- muting a channel: at the mixer, and in the list of its zone. What the page would
        // tell the receiver of it is kept here, and looked at.
        var told = [];
        var sendBefore = ws.send;
        ws.send = function(text) {
            if (!/zone_mix/.test(String(text))) return sendBefore.apply(ws, arguments);
            told.push(JSON.parse(JSON.parse(String(text)).params.zone_mix));
            // A receiver that is listened to in the mode Zones is told, or it would say the opposite
            // in the middle of this: what is muted is this page's alone, and is put back at the end.
            if (!faked) return sendBefore.apply(ws, arguments);
        };
        // what a receiver says back about it: made up where none is asked
        var answered = async function() {
            if (faked) listPanel.metaPanel()[0].update({protocol: 'CHANNELS', mode: 'zones', channels: Mixer.table.channels});
            else await sleep(800);
        };
        var zonesWere = Zones.zones;
        if (Zones.zones === null) Zones.zones = [];
        var mutesWere = $.extend({}, Zones.mutes);
        var picksWere = JSON.stringify(Zones.picks());
        var listPanel = $('#openwebrx-panel-metadata-channels');
        if (faked) {
            // the list of a zone, as a receiver would have the page show it
            toggle_panel('openwebrx-panel-metadata-channels', true);
            listPanel.metaPanel()[0].update({protocol: 'CHANNELS', mode: 'zones', channels: Mixer.table.channels});
        }
        mixerBox.scrollTop = 0;
        var strip = channels[0];
        var its = parseInt(strip.getAttribute('data-frequency'));
        var muteKey = strip.querySelector('.openwebrx-mixer-mute');
        var isMuted = function() { return !!Zones.mutes[its]; };
        if (isMuted()) Zones.mute(its);
        told.length = 0;
        check('a line of the mixer has what mutes its channel, with the word on it, 44 pixels or more each way',
            !!muteKey && /Mute/.test(muteKey.textContent) && size(muteKey).w >= 44 && size(muteKey).h >= 44, muteKey && [muteKey.textContent, size(muteKey)]);
        muteKey.click();
        check('a touch on it mutes the channel, and the receiver is told', isMuted() && told.length === 1 && told[0].mutes.indexOf(its) >= 0, told);
        check('it says so at once: lit, its loudspeaker crossed out, the name struck through',
            muteKey.classList.contains('highlighted') && muteKey.getAttribute('aria-pressed') === 'true' && strip.classList.contains('muted')
                && getComputedStyle(muteKey.querySelector('.crossed')).display !== 'none' && getComputedStyle(muteKey.querySelector('.heard')).display === 'none'
                && /line-through/.test(getComputedStyle(strip.querySelector('.name')).textDecorationLine),
            [muteKey.className, getComputedStyle(strip.querySelector('.name')).textDecorationLine]);
        // dimmed is what cannot be touched: the line is not, and neither is what gets the channel back
        var plainName = getComputedStyle(channels[1].querySelector('.name')).color;
        check('what is about how loud it is steps back; its name stays to be read, and what gets it back is as it was',
            parseFloat(getComputedStyle(strip).opacity) === 1 && parseFloat(getComputedStyle(muteKey).opacity) === 1
                && parseFloat(getComputedStyle(strip.querySelector('.ph-fader')).opacity) < 1
                && parseFloat(getComputedStyle(strip.querySelector('.name')).opacity) === 1 && getComputedStyle(strip.querySelector('.name')).color !== plainName,
            [getComputedStyle(strip).opacity, getComputedStyle(muteKey).opacity, getComputedStyle(strip.querySelector('.ph-fader')).opacity, getComputedStyle(strip.querySelector('.name')).color, plainName]);
        check('it is a button to a keyboard as well', muteKey.getAttribute('role') === 'button' && muteKey.tabIndex === 0 && (function() {
            muteKey.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true}));
            var off = !isMuted();
            muteKey.dispatchEvent(new KeyboardEvent('keydown', {key: ' ', bubbles: true, cancelable: true}));
            return off && isMuted();
        })());
        var heading = $(strip).closest('.openwebrx-section').prev('.openwebrx-zone-divider');
        check('its zone says how many are muted, also while it is folded away, and has what gets all of it back',
            /\d+ muted$/.test(heading.find('.what').text()) && heading.find('.openwebrx-zone-all').is(':visible'), heading.find('.what').text());
        var foldedWas = heading.next('.openwebrx-section').hasClass('closed');
        told.length = 0;
        heading.find('.openwebrx-zone-all').click();
        check('a touch on that lets the channel be heard again, and does not fold the zone away',
            !isMuted() && !muteKey.classList.contains('highlighted') && told.length === 1 && told[0].mutes.indexOf(its) < 0
                && heading.next('.openwebrx-section').hasClass('closed') === foldedWas && !/muted/.test(heading.find('.what').text()),
            [isMuted(), told.length, heading.find('.what').text()]);
        // it takes what is picked of the zone with it: that is put back as it was
        LS.save(Zones.PICKS, picksWere);
        muteKey.click();

        // the same channel in the list of its zone
        $('.ph-tabs [data-page=channels]').click();
        Phone.setList('now');
        var entry = listPanel.find('.openwebrx-channel').filter(function() { return parseInt(this.getAttribute('data-frequency')) === its; })[0];
        check('muted at the mixer, it is muted in the list of its zone', !!entry && entry.classList.contains('muted'));
        if (entry) {
            await answered();
            var made = $(entry).closest('.openwebrx-section').prev('.openwebrx-zone-divider').find('.made')[0];
            check('the heading of its zone says how many are muted, in a place of its own that is not cut short',
                !!made && $(made).is(':visible') && /\d+ muted$/.test(made.textContent) && made.scrollWidth <= made.clientWidth + 1,
                made && [made.textContent, made.scrollWidth, made.clientWidth]);
            var speaker = entry.querySelector('.openwebrx-channel-mute');
            check('a line of the list has a loudspeaker at its end, as tall as the line and 40 pixels wide or more',
                !!speaker && size(speaker).w >= 40 && size(speaker).h >= size(entry).h && size(entry).h >= 44, speaker && [size(speaker), size(entry)]);
            var entryName = getComputedStyle(entry.querySelector('.openwebrx-channel-name'));
            check('which is crossed out; the name is struck through, and nothing of the line is dimmed',
                getComputedStyle(speaker.querySelector('.crossed')).display !== 'none' && speaker.getAttribute('aria-pressed') === 'true'
                    && parseFloat(getComputedStyle(speaker).opacity) === 1 && parseFloat(getComputedStyle(entry).opacity) === 1
                    && parseFloat(entryName.opacity) === 1 && /line-through/.test(entryName.textDecorationLine),
                [getComputedStyle(speaker).opacity, getComputedStyle(entry).opacity, entryName.opacity, entryName.textDecorationLine]);
            told.length = 0;
            tap(speaker, 76);
            speaker.click();
            check('a touch on it lets the channel be heard again, and picks nothing', !isMuted() && !entry.classList.contains('muted')
                && speaker.getAttribute('aria-pressed') === 'false' && JSON.stringify(Zones.picks()) === picksWere && told.length === 1 && told[0].mutes.indexOf(its) < 0,
                [isMuted(), Zones.picks(), told.length]);
            tap(speaker, 76);
            speaker.click();
            var name = entry.querySelector('.openwebrx-channel-name');
            tap(name, 77);
            check('a touch on a line that is muted lets it be heard again, and that is all it does', !isMuted() && !entry.classList.contains('muted') && JSON.stringify(Zones.picks()) === picksWere, [isMuted(), Zones.picks()]);
            // held, which was the only way once
            var nr = name.getBoundingClientRect();
            var hold = function(type) {
                name.dispatchEvent(new PointerEvent(type, {bubbles: true, pointerId: 78, pointerType: 'touch', isPrimary: true, clientX: nr.left + 4, clientY: nr.top + 4, button: 0}));
            };
            hold('pointerdown');
            await sleep(Zones.HOLD + 150);
            hold('pointerup');
            check('a long touch on a line mutes it, as it always did', isMuted() && entry.classList.contains('muted') && JSON.stringify(Zones.picks()) === picksWere, [isMuted(), Zones.picks()]);
            $('.ph-tabs [data-page=mixer]').click();
            check('muted in the list, it is muted at the mixer', muteKey.classList.contains('highlighted') && strip.classList.contains('muted'));
        }
        // as it was
        if (isMuted() !== !!mutesWere[its]) Zones.mute(its);
        Zones.mutes = mutesWere;
        ws.send = sendBefore;
        Zones.zones = zonesWere;
        if (faked) {
            listPanel.metaPanel()[0].clear();
            toggle_panel('openwebrx-panel-metadata-channels', false);
        } else {
            Zones.send();
        }
    }
    if (faked) Mixer.available(false);

    // as it was
    UI.setFrequency(frequency, false);
    $(input).val(squelch).trigger('change');
    $('.ph-tabs [data-page=tune]').click();
    check('nothing the page wrote to its console went wrong since', Phone.problems.length === 0, Phone.problems);
    return results;
})()
