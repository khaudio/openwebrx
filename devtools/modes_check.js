// Checks, in a real page, which modes have a button and which are in the list next to "DIG", and what
// picking from that list does. Run it in the page of a receiver with screenshot.js:
//
//     node devtools/screenshot.js http://receiver:8073/ out.jpg --wait 9000 --eval "$(cat devtools/modes_check.js)"
//
// It changes the mode of its own session only, never the profile. Modes from the list start their decoder
// for as long as it takes to look, so it wants a receiver that has DSD-FME; without it, it says so.
(async function() {
    var results = [];
    var check = function(what, ok, detail) {
        results.push((ok ? 'ok    ' : 'FAIL  ') + what + (ok || detail === undefined ? '' : '  -> ' + JSON.stringify(detail)));
    };
    var sleep = function(ms) { return new Promise(function(r) { setTimeout(r, ms); }); };

    var panel = $('#openwebrx-panel-receiver').demodulatorPanel();
    var list = $('.openwebrx-secondary-demod-listbox');
    var dig = $('.openwebrx-button-dig');
    var buttons = $('.openwebrx-modes-grid .openwebrx-demodulator-button').map(function() { return $(this).text(); }).get();
    var groups = list.find('optgroup').map(function() {
        return $(this).attr('label') + ': ' + $(this).find('option').map(function() { return $(this).text(); }).get().join(', ');
    }).get();
    var listed = Modes.getModes().filter(function(m) { return m.type === 'analog' && !m.button; });
    var modulation = function() { return panel.getDemodulator().get_modulation(); };
    var lit = function() {
        return $('.openwebrx-demodulator-button.highlighted').map(function() { return $(this).text(); }).get().join('+');
    };
    var pick = function(value) { list.val(value).trigger('change'); };

    var rows = {};
    $('.openwebrx-modes-grid .openwebrx-demodulator-button').each(function() {
        rows[Math.round(this.getBoundingClientRect().top)] = true;
    });
    results.push('buttons, in ' + Object.keys(rows).length + ' rows: ' + buttons.join(' | '));
    groups.forEach(function(g) { results.push('list, ' + g); });

    check('DMR and NXDN have a button', buttons.indexOf('DMR') >= 0 && buttons.indexOf('NXDN') >= 0, buttons);
    if (!listed.length) {
        results.push('nothing is kept in the list here: an older receiver, or one without DSD-FME');
        return results;
    }
    check('what is in the list has no button', listed.every(function(m) { return buttons.indexOf(m.name) < 0; }), buttons);
    check('the list has it under a heading', list.find('optgroup option[value="' + listed[0].modulation + '"]').length === 1);
    check('decoders are still in the list', list.find('option[value="ft8"], option[value="packet"], option[value="adsb"]').length > 0);

    // from a button to a mode of the list and back
    $('#openwebrx-button-am').click();
    await sleep(300);
    check('a button sets its mode', modulation() === 'am' && lit() === 'AM', [modulation(), lit()]);
    var first = listed[0];
    pick(first.modulation);
    await sleep(600);
    check('picking ' + first.name + ' from the list listens in it', modulation() === first.modulation, modulation());
    check('DIG is lit, and no button', lit() === 'DIG', lit());
    check('the list shows it', list.val() === first.modulation, list.val());
    check('the address of the page has it', window.location.hash.indexOf('mod=' + first.modulation) >= 0, window.location.hash);
    check('nothing runs next to it', !panel.getDemodulator().get_secondary_demod(), panel.getDemodulator().get_secondary_demod());

    pick('none');
    await sleep(600);
    check('picking nothing goes back to the button before', modulation() === 'am' && lit() === 'AM', [modulation(), lit()]);
    check('the list is empty again', list.val() === 'none', list.val());

    var last = listed[listed.length - 1];
    pick(last.modulation);
    await sleep(600);
    dig.click();
    await sleep(600);
    check('so does DIG', modulation() === 'am' && list.val() === 'none', [modulation(), list.val()]);

    pick(first.modulation);
    await sleep(600);
    $('#openwebrx-button-nfm').click();
    await sleep(600);
    check('a button takes over from the list', modulation() === 'nfm' && lit() === 'FM' && list.val() === 'none', [modulation(), lit(), list.val()]);

    // a decoder still works the way it did
    if (list.find('option[value="packet"]').length) {
        pick('packet');
        await sleep(600);
        check('a decoder runs next to a button', modulation() === 'nfm' && panel.getDemodulator().get_secondary_demod() === 'packet' && lit() === 'FM+DIG',
            [modulation(), panel.getDemodulator().get_secondary_demod(), lit()]);
        pick(first.modulation);
        await sleep(600);
        check('a mode of the list takes over from a decoder', modulation() === first.modulation && !panel.getDemodulator().get_secondary_demod() && lit() === 'DIG',
            [modulation(), panel.getDemodulator().get_secondary_demod(), lit()]);
        pick('packet');
        await sleep(600);
        check('and a decoder from a mode of the list', panel.getDemodulator().get_secondary_demod() === 'packet' && modulation() === 'nfm',
            [modulation(), panel.getDemodulator().get_secondary_demod()]);
        pick('none');
        await sleep(600);
        check('picking nothing leaves what the decoder ran on', modulation() === 'nfm' && lit() === 'FM', [modulation(), lit()]);
    }

    // by the address of the page, which is how a bookmark or a link gets there
    window.location.hash = window.location.hash.replace(/mod=[a-z0-9]+/, 'mod=' + last.modulation).replace(/,?secondary_mod=[a-z0-9-]+/, '');
    await sleep(900);
    check('a link to ' + last.name + ' gets there', modulation() === last.modulation && list.val() === last.modulation && lit() === 'DIG',
        [modulation(), list.val(), lit()]);
    $('#openwebrx-button-nfm').click();
    await sleep(600);
    return results;
})()
