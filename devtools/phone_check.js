// Checks, in a real page, the layout for phones (htdocs/lib/Phone.js, Fader.js): that the page is laid
// out, that a fader does what a finger means, and that what is touched is large enough to be touched.
// Run it in the page of a receiver with screenshot.js, at the size of a phone:
//
//     node devtools/screenshot.js "http://receiver:8073/?layout=phone" out.jpg --width 390 --height 720 \
//         --scale 2 --mobile --wait 10000 --eval "$(cat devtools/phone_check.js)"
//
// It tunes and sets the squelch of its own session and puts both back. It changes nothing for anybody
// else: not the profile, not the gain. This is Chromium: what a finger means is worked out by our own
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
        results.push('      asked for with ?layout=phone, or by a screen that is small and touched');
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
    var flag = $('#openwebrx-bookmarks-container .bookmark')[0];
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
    $('.ph-freq').click();
    '1'.split('').forEach(function(k) { $('.ph-keypad [data-key="' + k + '"]').click(); });
    $('.ph-keypad [data-go="1000"]').click();
    check('what is outside of the band is refused, and said', !$('.ph-keypad').prop('hidden') && $('.ph-keypad-says').hasClass('wrong'), $('.ph-keypad-says').text());
    $('.ph-keypad [data-go="0"]').click();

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
    }

    // ---- the waterfall, switched off and on
    var said = [];
    var realSend = ws.send.bind(ws);
    ws.send = function(m) {
        if (typeof(m) === 'string' && m.indexOf('"waterfall"') >= 0) said.push(JSON.parse(m));
        return realSend(m);
    };
    var wanted = UI.waterfall;
    var lines = function() { return document.querySelectorAll('#webrx-canvas-container canvas').length; };
    var tall = function(id) { return Math.round(document.getElementById(id).getBoundingClientRect().height); };
    $('.ph-tabs [data-page=display]').click();
    var sw = document.getElementById('openwebrx-waterfall-checkbox');
    check('Display has the switch for the waterfall', $(sw).is(':visible') && sw.checked === UI.waterfall);
    if (!sw.checked) sw.click();
    await sleep(1500);
    var drawn = lines();
    var deckBefore = tall('openwebrx-panels-container');
    said.length = 0;
    sw.click();
    check('switched off, the receiver is told', said.length === 1 && said[0].type === 'waterfall' && said[0].params.on === false, said);
    await sleep(1200);
    check('nothing of it is drawn any more', drawn > 0 && lines() === 0, [drawn, lines()]);
    check('its room goes to the controls, and the scale stays',
        tall('webrx-canvas-background') === 0 && tall('openwebrx-frequency-container') > 40 && tall('openwebrx-panels-container') > deckBefore,
        [tall('webrx-canvas-background'), tall('openwebrx-frequency-container'), deckBefore, tall('openwebrx-panels-container')]);
    UI.toggleScanner(true);
    check('the scanner says that it needs the waterfall, and does not start', !scanner.isRunning() && /waterfall/.test($('#openwebrx-message-bubble').text()), $('#openwebrx-message-bubble').text());
    check('what is chosen is kept by this browser', UI.wantsWaterfall() === false);
    said.length = 0;
    sw.click();
    check('switched on, the receiver is told', said.length === 1 && said[0].params.on === true, said);
    await sleep(1500);
    check('and it is drawn again', lines() > 0, lines());
    if (!wanted) sw.click();
    ws.send = realSend;

    // as it was
    UI.setFrequency(frequency, false);
    $(input).val(squelch).trigger('change');
    $('.ph-tabs [data-page=tune]').click();
    check('nothing the page wrote to its console went wrong since', Phone.problems.length === 0, Phone.problems);
    return results;
})()
