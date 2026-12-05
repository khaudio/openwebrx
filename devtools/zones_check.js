// Checks, in a real page, the page on which zones are made (settings, "Zones"): making a zone, writing
// channels into it, importing from a table and from a list, what is said when something is wrong,
// saving, and that what was saved is what the receiver then has. Run it with screenshot.js, logged in:
//
//     node devtools/screenshot.js http://receiver:8073/login out.jpg --wait 3000 --after 3000 \
//         --eval "document.querySelector('[name=user]').value='USER'; document.querySelector('[name=password]').value='PASSWORD'; document.querySelector('form').submit()" \
//         --eval "location.href='/settings/zones'" \
//         --eval "$(cat devtools/zones_check.js)"
//
// It makes zones whose names begin with "Zone check", saves them, and removes them again: the zones of
// the receiver are as they were when it has run through. If it stops half way, remove what is left by hand.
(async function() {
    var results = [];
    var check = function(what, ok, detail) {
        results.push((ok ? 'ok    ' : 'FAIL  ') + what + (ok || detail === undefined ? '' : '  -> ' + JSON.stringify(detail)));
    };
    var sleep = function(ms) { return new Promise(function(r) { setTimeout(r, ms); }); };
    var until = async function(condition, ms) {
        var end = Date.now() + (ms || 5000);
        while (Date.now() < end) {
            if (condition()) return true;
            await sleep(50);
        }
        return false;
    };
    var type = function($field, text) { $field.val(text).trigger('input').trigger('change'); };
    var stored = async function() {
        // what the receiver hands a page that opens now
        var page = await (await fetch('zones', {credentials: 'same-origin'})).text();
        var holder = $('<div>').html(page).find('.zone-editor');
        return (holder.data('zones') || {}).zones || [];
    };
    var rows = function() { return $('.zone-detail .zone-channel:not(.zone-channel-head)'); };
    var status = function() { return $('.zone-status').text(); };

    if (!$('.zone-editor').length) return ['this is not the page of the zones: log in first'];
    var before = await stored();
    results.push('zones before: ' + before.map(function(z) { return z.name + ' (' + z.channels.length + ')'; }).join(', '));

    // ---- a zone, and channels written into it
    $('.zone-list-buttons .zone-add').click();
    check('a new zone is opened to be named', $('.zone-detail .zone-name').length === 1 && $('.zone-list .zone-item.active').length === 1);
    type($('.zone-name'), 'Zone check radios');
    check('the list shows its name as it is written', $('.zone-item.active .zone-item-name').text() === 'Zone check radios');
    check('there is a line to write the first channel into', rows().length === 1 && rows().first().hasClass('zone-channel-new'));
    check('nothing can be saved that is not there', $('.zone-save').prop('disabled') === false, 'a named zone is something');

    type(rows().eq(0).find('[data-field=frequency]'), '462.5625');
    type(rows().eq(0).find('[data-field=name]'), 'Ch 1');
    // where it starts at the mixer: how loud, and how much further it has to stand out
    type(rows().eq(0).find('[data-field=level]'), '-6 dB');
    type(rows().eq(0).find('[data-field=squelch]'), '3');
    check('a line that is written into becomes a channel, and another line follows', rows().length === 2
        && !rows().eq(0).hasClass('zone-channel-new') && rows().eq(1).hasClass('zone-channel-new'), rows().length);
    type(rows().eq(1).find('[data-field=frequency]'), '121.5 MHz');
    rows().eq(1).find('[data-field=frequency]').trigger('blur');
    type(rows().eq(1).find('[data-field=mode]'), 'am');
    type(rows().eq(1).find('[data-field=name]'), 'Guard');
    check('a frequency is shown the way it is stored', rows().eq(1).find('[data-field=frequency]').val() === '121.500',
        rows().eq(1).find('[data-field=frequency]').val());
    check('the next line starts in the mode of the one before', rows().eq(2).find('[data-field=mode]').val() === 'am');
    check('the list says what is in the zone', /2 channels . FM, AM . 121\.500 to 462\.5625 MHz/.test($('.zone-item.active .zone-item-what').text()),
        $('.zone-item.active .zone-item-what').text());

    type(rows().eq(2).find('[data-field=frequency]'), 'abc');
    check('what is no frequency is marked at once', rows().eq(2).find('[data-field=frequency]').hasClass('is-invalid'));
    $('.zone-save').click();
    await until(function() { return /Not saved/.test(status()); });
    check('and is not stored, with the reason', /Not saved.*not a frequency/.test(status()), status());
    check('nothing of it has reached the receiver', (await stored()).length === before.length);
    rows().eq(2).find('[data-action=delete]').click();
    check('a channel can be removed', rows().length === 3 && rows().eq(2).hasClass('zone-channel-new'), rows().length);

    rows().eq(1).find('[data-action=up]').click();
    check('and moved', rows().eq(0).find('[data-field=name]').val() === 'Guard');
    $('.zone-sort').click();
    check('and all of them put in the order of their frequencies', rows().eq(0).find('[data-field=name]').val() === 'Guard'
        && rows().eq(1).find('[data-field=name]').val() === 'Ch 1');

    // ---- a list, pasted into the zone
    $('.zone-detail .zone-import').click();
    await sleep(400);
    $('.zone-import-text').val('462.5625 Ch 1 again\n462.5875 Ch 2, 462.6125 Ch 3\nnot a channel\n');
    $('.zone-import-read').click();
    await until(function() { return $('.zone-import-found').is(':visible'); });
    check('a pasted list is read', /3 channels found/.test($('.zone-import-summary').text()), $('.zone-import-summary').text());
    check('and what was left out is said', /1 line was left out/.test($('.zone-import-skipped').text()), $('.zone-import-skipped').text());
    check('it goes into the zone it was asked for from', $('#zone-import-this').prop('checked') === true);
    $('.zone-import-add').click();
    await sleep(400);
    check('its channels are added, and what was there already is not added again', rows().length === 5
        && /Added 2 channels; 1 was there already/.test(status()), [rows().length, status()]);

    // ---- a table of a program for radios, with zones of its own
    $('.zone-list-buttons .zone-import').click();
    await sleep(400);
    $('.zone-import-text').val('Zone,Name,Frequency,Mode,Tone,Comment\r\n'
        + 'Zone check site,Control,"769.24375",P25 Phase 2,NAC123,"first, of two"\r\n'
        + 'Zone check site,Voice,769.74375,P25 Phase 2,,\r\n'
        + 'Zone check radios,Ch 4,462.6375,NFM,D023,\r\n'
        + 'Zone check site,Old,460.5,D-STAR,,\r\n');
    $('.zone-import-read').click();
    await until(function() { return $('.zone-import-found').is(':visible'); });
    check('a table is read by its columns', /3 channels found in 2 zones, from the columns/.test($('.zone-import-summary').text()),
        $('.zone-import-summary').text());
    check('a mode that cannot be listened to is left out, and said', /D-STAR is not a mode/.test($('.zone-import-skipped').text()));
    check('it goes into the zones the file names', $('#zone-import-named').prop('checked') === true);
    $('.zone-import-add').click();
    await sleep(400);
    var names = $('.zone-item-name').map(function() { return $(this).text(); }).get();
    check('a zone is made for what the file names, and what is there is added to',
        names.indexOf('Zone check site') >= 0 && names.filter(function(n) { return n === 'Zone check radios'; }).length === 1, names);
    check('the zone the last channels went into is open', $('.zone-name').val() === 'Zone check radios', $('.zone-name').val());
    $('.zone-item').filter(function() { return $(this).find('.zone-item-name').text() === 'Zone check site'; }).click();
    check('a zone with channels in P25 Phase 2 asks for the system', $('.zone-system-row').is(':visible'));
    type($('.zone-system'), 'nonsense');

    // ---- storing
    $('.zone-save').click();
    await until(function() { return /Not saved/.test(status()); });
    check('what is wrong with a zone is said and shown', /Not saved.*three numbers/.test(status()) && $('.zone-system').hasClass('is-invalid'), status());
    type($('.zone-system'), 'BEE00 123 456');
    $('.zone-save').click();
    await until(function() { return /^Saved/.test(status()); });
    check('it is saved', /^Saved/.test(status()) && $('.zone-save').prop('disabled'), status());
    var after = await stored();
    var radios = after.filter(function(z) { return z.name === 'Zone check radios'; })[0];
    var site = after.filter(function(z) { return z.name === 'Zone check site'; })[0];
    check('and the receiver has it', !!radios && !!site && after.length === before.length + 2, after.map(function(z) { return z.name; }));
    check('the channels as they were written', !!radios && JSON.stringify(radios.channels) === JSON.stringify([
        {name: 'Guard', frequency: 121500000, mode: 'am'},
        {name: 'Ch 1', frequency: 462562500, mode: 'fm', level: -6, squelch: 3},
        {name: 'Ch 2', frequency: 462587500, mode: 'fm'},
        {name: 'Ch 3', frequency: 462612500, mode: 'fm'},
        {name: 'Ch 4', frequency: 462637500, mode: 'fm', tone: 'D023'}
    ]), radios && radios.channels);
    check('and as they were read', !!site && site.system === 'BEE00 123 456' && JSON.stringify(site.channels) === JSON.stringify([
        {name: 'Control', frequency: 769243750, mode: 'p25p2', tone: 'NAC123', comment: 'first, of two'},
        {name: 'Voice', frequency: 769743750, mode: 'p25p2'}
    ]), site);
    var exported = await (await fetch('zones/export?zone=' + (site ? site.id : ''), {credentials: 'same-origin'})).text();
    check('a zone is written out as a table that is read back', exported.split('\r\n')[0] === 'Zone,Name,Frequency,Mode,Tone,Comment,Level,Squelch'
        && exported.indexOf('Zone check site,Control,769.24375,P25 Phase 2,NAC123,"first, of two"') > 0, exported);

    // ---- and away with it again
    for (var name of ['Zone check site', 'Zone check radios']) {
        $('.zone-item').filter(function() { return $(this).find('.zone-item-name').text() === name; }).click();
        $('.zone-delete').click();
        await sleep(400);
        check('removing ' + name + ' asks first', $('#zoneDeleteModal').is(':visible') && /Delete the zone/.test($('.zone-delete-text').text()));
        $('#zoneDeleteModal .confirm').click();
        await sleep(400);
    }
    check('what has been removed can still be brought back', $('.zone-discard').prop('disabled') === false);
    $('.zone-save').click();
    await until(function() { return /^Saved/.test(status()); });
    var end = await stored();
    check('the zones are as they were before', JSON.stringify(end) === JSON.stringify(before), end.map(function(z) { return z.name; }));
    return results;
})()
