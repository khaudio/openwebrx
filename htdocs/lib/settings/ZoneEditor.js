// The page on which zones are made (settings, "Zones").
//
// On the left the zones, on the right the channels of the one that is picked, as a table that is
// written into like a spreadsheet: every cell is a field, the last line is always an empty one to
// go on in. Nothing is stored until "Save" is pressed, and then all of it is: an import can be
// looked at and put right, or thrown away, before it counts.
$.fn.zoneEditor = function() {
    return this.each(function() {
        var $editor = $(this);
        if ($editor.data('zoneEditor')) return;
        $editor.data('zoneEditor', true);

        var given = $editor.data('zones') || {};
        var modes = given.modes || [];
        var budget = given.budget || 48;
        var zones = [];
        var saved = '[]';
        var current = 0;
        var errors = [];

        var $list = $editor.find('.zone-list');
        var $detail = $editor.find('.zone-detail');
        var $status = $editor.find('.zone-status');
        var $save = $editor.find('.zone-save');
        var $discard = $editor.find('.zone-discard');

        // ---- frequencies, as they are written and as they are counted

        // 462562500 -> "462.5625": as many decimals as it takes, and at least three
        var formatMHz = function(hz) {
            var whole = Math.floor(hz / 1e6);
            var rest = String(Math.round(hz - whole * 1e6));
            while (rest.length < 6) rest = '0' + rest;
            rest = rest.replace(/0+$/, '');
            while (rest.length < 3) rest += '0';
            return whole + '.' + rest;
        };

        // What the receiver will make of what is typed, in Hz, or null. The receiver has the last
        // word when it stores; this is for showing at once what is not a frequency.
        var parseHz = function(text) {
            var match = /^\s*([0-9][0-9.,\s]*?)\s*([kMG]?Hz)?\s*$/i.exec(String(text));
            if (!match) return null;
            var digits = match[1].replace(/\s/g, '');
            if (digits.indexOf(',') >= 0 && digits.indexOf('.') >= 0) digits = digits.replace(/,/g, '');
            else if (/^[0-9]+,[0-9]+$/.test(digits)) digits = digits.replace(',', '.');
            else digits = digits.replace(/,/g, '');
            if (!/^[0-9]+(\.[0-9]+)?$/.test(digits)) return null;
            var value = parseFloat(digits);
            var unit = (match[2] || '').toLowerCase();
            if (unit) value *= {hz: 1, khz: 1e3, mhz: 1e6, ghz: 1e9}[unit];
            else if (value < 1e4) value *= 1e6;
            else if (value < 1e6) value *= 1e3;
            value = Math.round(value);
            return value >= 1e4 && value <= 3e10 ? value : null;
        };

        var mode = function(key) {
            return modes.filter(function(m) { return m.key === key; })[0];
        };

        // ---- what is being worked on

        // from what the receiver has stored to what the fields hold
        var load = function(stored) {
            return stored.map(function(zone) {
                return {
                    id: zone.id,
                    name: zone.name || '',
                    on: !!zone.on,
                    system: zone.system || '',
                    channels: (zone.channels || []).map(function(c) {
                        return {
                            name: c.name || '',
                            frequency: typeof(c.frequency) === 'number' ? formatMHz(c.frequency) : String(c.frequency || ''),
                            mode: c.mode || 'fm',
                            tone: c.tone || '',
                            comment: c.comment || '',
                            // where the channel starts at the mixer: nothing written is nothing set
                            level: typeof(c.level) === 'number' ? String(c.level) : (c.level || ''),
                            squelch: typeof(c.squelch) === 'number' ? String(c.squelch) : (c.squelch || '')
                        };
                    })
                };
            });
        };

        // a line nobody has written a frequency or a name into is not a channel
        var real = function(channel) {
            return channel.frequency.trim() !== '' || channel.name.trim() !== '';
        };

        var toStore = function() {
            return zones.map(function(zone) {
                return {id: zone.id, name: zone.name, on: zone.on, system: zone.system, channels: zone.channels.filter(real)};
            });
        };

        var dirty = function() {
            return JSON.stringify(toStore()) !== saved;
        };

        var say = function(text, kind) {
            $status.text(text || '').attr('class', 'zone-status' + (kind ? ' zone-status-' + kind : ''));
        };

        var changed = function() {
            var is = dirty();
            $save.prop('disabled', !is);
            $discard.prop('disabled', !is);
            $editor.find('.zone-export, .zone-export-all').toggleClass('disabled', is)
                .attr('title', is ? 'Save first: what is exported is what is stored' : '');
            if (is) say('Not saved yet.', 'dirty');
            else if ($status.hasClass('zone-status-dirty')) say('');
        };

        var describe = function(zone) {
            var channels = zone.channels.filter(real);
            if (!channels.length) return 'no channels yet';
            var names = [];
            var cost = 0;
            channels.forEach(function(c) {
                var m = mode(c.mode);
                if (m && names.indexOf(m.name) < 0) names.push(m.name);
                cost += m ? m.cost : 1;
            });
            var all = channels.map(function(c) { return parseHz(c.frequency); }).filter(function(f) { return f !== null; });
            var text = channels.length + (channels.length === 1 ? ' channel' : ' channels') + ' · ' + names.join(', ');
            if (all.length) {
                var low = Math.min.apply(null, all), high = Math.max.apply(null, all);
                text += ' · ' + (low === high ? formatMHz(low) : formatMHz(low) + ' to ' + formatMHz(high)) + ' MHz';
            }
            return text;
        };

        // ---- the zones, on the left

        var renderList = function() {
            $list.empty();
            zones.forEach(function(zone, index) {
                var $item = $('<a href="#" class="list-group-item list-group-item-action zone-item">'
                    + '<span class="zone-item-name"></span><span class="zone-item-on badge badge-info">on</span>'
                    + '<small class="zone-item-what"></small></a>');
                $item.toggleClass('active', index === current).attr('data-zone', index);
                $list.append($item);
            });
            refreshList();
        };

        var refreshList = function() {
            $list.children().each(function(index) {
                var zone = zones[index];
                var $item = $(this);
                $item.find('.zone-item-name').text(zone.name.trim() || '(no name yet)');
                $item.find('.zone-item-on').toggle(zone.on);
                $item.find('.zone-item-what').text(describe(zone));
                $item.toggleClass('zone-item-wrong', errors.some(function(e) { return e.zone === index; }));
            });
        };

        // ---- the zone that is picked, on the right

        var modeOptions = function(selected) {
            var groups = [['Analog', false], ['Digital', true]];
            return groups.map(function(group) {
                return '<optgroup label="' + group[0] + '">' + modes.filter(function(m) {
                    return m.digital === group[1];
                }).map(function(m) {
                    return '<option value="' + m.key + '"' + (m.key === selected ? ' selected' : '') + '>'
                        + m.name + (m.available ? '' : ' (needs DSD-FME)') + '</option>';
                }).join('') + '</optgroup>';
            }).join('');
        };

        var channelRow = function(channel, index, fresh) {
            var $row = $('<div class="zone-channel">'
                + '<span class="zone-channel-number"></span>'
                + '<input type="text" class="form-control form-control-sm" data-field="name" placeholder="Name" aria-label="Name" maxlength="40">'
                + '<input type="text" class="form-control form-control-sm" data-field="frequency" placeholder="MHz" aria-label="Frequency in MHz" inputmode="decimal" autocomplete="off">'
                + '<select class="form-control form-control-sm" data-field="mode" aria-label="Mode"></select>'
                + '<input type="text" class="form-control form-control-sm zone-channel-extra" data-field="tone" placeholder="Tone" aria-label="Tone" maxlength="20" title="Kept for later: the receiver does not use tones yet">'
                + '<input type="text" class="form-control form-control-sm zone-channel-extra" data-field="comment" placeholder="Comment" aria-label="Comment" maxlength="120">'
                + '<input type="text" class="form-control form-control-sm zone-channel-extra" data-field="level" placeholder="Level" aria-label="Level in dB" inputmode="text" maxlength="8" title="How loud this channel is in the mix, in dB: -6 is half as loud. Empty: as it comes. A listener can change it at the mixer.">'
                + '<input type="text" class="form-control form-control-sm zone-channel-extra" data-field="squelch" placeholder="Sq." aria-label="Squelch in dB" inputmode="text" maxlength="8" title="How much further than the others this channel has to stand out of the noise to open, in dB. Empty: no further. A listener can change it at the mixer.">'
                + '<span class="zone-channel-actions">'
                + '<button type="button" class="btn btn-sm btn-secondary zone-channel-more" data-action="more" title="Tone, comment, level and squelch">&hellip;</button>'
                + '<button type="button" class="btn btn-sm btn-secondary zone-channel-move" data-action="up" title="Move up">&#9650;</button>'
                + '<button type="button" class="btn btn-sm btn-secondary zone-channel-move" data-action="down" title="Move down">&#9660;</button>'
                + '<button type="button" class="btn btn-sm btn-outline-danger" data-action="delete" title="Remove this channel">&times;</button>'
                + '</span></div>');
            $row.attr('data-channel', index).toggleClass('zone-channel-new', !!fresh);
            $row.find('.zone-channel-number').text(fresh ? '+' : index + 1);
            $row.find('[data-field=name]').val(channel.name);
            $row.find('[data-field=frequency]').val(channel.frequency);
            $row.find('[data-field=mode]').html(modeOptions(channel.mode));
            $row.find('[data-field=tone]').val(channel.tone);
            $row.find('[data-field=comment]').val(channel.comment);
            $row.find('[data-field=level]').val(channel.level);
            $row.find('[data-field=squelch]').val(channel.squelch);
            return $row;
        };

        // the line to go on in: in the mode of the one before it, which is most often the next one's too
        var blank = function(zone) {
            var last = zone.channels[zone.channels.length - 1];
            return {name: '', frequency: '', mode: last ? last.mode : 'fm', tone: '', comment: '', level: '', squelch: ''};
        };

        var markErrors = function() {
            $detail.find('.is-invalid').removeClass('is-invalid').removeAttr('title');
            var zone = zones[current];
            if (!zone) return;
            // by the place among the channels that are sent, which leaves out the empty lines
            var places = [];
            zone.channels.forEach(function(c, index) { if (real(c)) places.push(index); });
            errors.filter(function(e) { return e.zone === current; }).forEach(function(e) {
                var $field;
                if (e.channel === null || e.channel === undefined) {
                    $field = $detail.find(e.field === 'system' ? '.zone-system' : '.zone-name');
                } else {
                    $field = $detail.find('.zone-channel[data-channel=' + places[e.channel] + '] [data-field=' + (e.field || 'frequency') + ']');
                }
                $field.addClass('is-invalid').attr('title', e.message);
            });
        };

        var refreshDetail = function() {
            var zone = zones[current];
            if (!zone) return;
            var channels = zone.channels.filter(real);
            var cost = 0;
            channels.forEach(function(c) { cost += (mode(c.mode) || {cost: 1}).cost; });
            var needs = channels.some(function(c) { return c.mode === 'p25p2'; });
            $detail.find('.zone-system-row').toggle(needs || zone.system !== '');
            var missing = channels.some(function(c) { var m = mode(c.mode); return m && !m.available; });
            var notes = [];
            if (cost > budget) {
                notes.push('This is more than can be listened to at once. Where all of it is in the band, the first '
                    + 'channels that fit are listened to: a digital channel counts as six, and ' + budget + ' is the most.');
            }
            if (missing) notes.push('The digital channels need DSD-FME, which this receiver does not have. They are kept, and not listened to.');
            $detail.find('.zone-notes').text(notes.join(' ')).toggle(notes.length > 0);
        };

        var renderDetail = function() {
            $detail.empty();
            var zone = zones[current];
            if (!zone) {
                $detail.append($('<div class="zone-empty"><h4>There are no zones yet.</h4>'
                    + '<p>Make one and type its channels in, or import them from a file that a program for radios '
                    + 'has written: CHIRP, RadioReference, or any table that has a column of frequencies.</p>'
                    + '<button type="button" class="btn btn-primary zone-add">New zone</button> '
                    + '<button type="button" class="btn btn-secondary zone-import">Import...</button></div>'));
                return;
            }
            var $head = $('<div class="zone-head">'
                + '<input type="text" class="form-control zone-name" placeholder="Name of the zone" aria-label="Name of the zone" maxlength="40">'
                + '<span class="zone-head-buttons">'
                + '<button type="button" class="btn btn-secondary zone-move" data-move="-1" title="Move this zone up">&#9650;</button>'
                + '<button type="button" class="btn btn-secondary zone-move" data-move="1" title="Move this zone down">&#9660;</button>'
                + '<a class="btn btn-secondary zone-export">Export</a>'
                + '<button type="button" class="btn btn-outline-danger zone-delete">Delete</button>'
                + '</span></div>'
                + '<div class="form-check zone-on-row"><input type="checkbox" class="form-check-input zone-on" id="zone-on">'
                + '<label class="form-check-label" for="zone-on">Switched on for a listener who has not chosen zones yet</label></div>'
                + '<div class="form-group zone-system-row"><label for="zone-system">P25 system</label>'
                + '<input type="text" class="form-control form-control-sm zone-system" id="zone-system" placeholder="BEE00 123 456" maxlength="40">'
                + '<small class="form-text text-muted">For channels in P25 Phase 2: WACN, system ID and NAC of the system, in '
                + 'hexadecimal, as scanner databases list them. Phase 2 voice cannot be decoded without them.</small></div>'
                + '<div class="alert alert-warning zone-notes"></div>');
            $detail.append($head);
            $detail.find('.zone-name').val(zone.name);
            $detail.find('.zone-on').prop('checked', zone.on);
            $detail.find('.zone-system').val(zone.system);
            $detail.find('.zone-export').attr('href', zone.id ? 'zones/export?zone=' + encodeURIComponent(zone.id) : null)
                .toggle(!!zone.id);

            var $channels = $('<div class="zone-channels"></div>');
            $channels.append('<div class="zone-channel zone-channel-head"><span></span><span>Name</span><span>MHz</span>'
                + '<span>Mode</span><span class="zone-channel-extra">Tone</span><span class="zone-channel-extra">Comment</span>'
                + '<span class="zone-channel-extra">Level</span><span class="zone-channel-extra">Squelch</span><span></span></div>');
            zone.channels.forEach(function(channel, index) {
                $channels.append(channelRow(channel, index, false));
            });
            // the last line is always an empty one
            zone.channels.push(blank(zone));
            $channels.append(channelRow(zone.channels[zone.channels.length - 1], zone.channels.length - 1, true));
            $detail.append($channels);
            $detail.append('<div class="zone-channel-buttons">'
                + '<button type="button" class="btn btn-sm btn-secondary zone-import" data-into="this">Add several...</button> '
                + '<button type="button" class="btn btn-sm btn-secondary zone-sort">Sort by frequency</button></div>');
            refreshDetail();
            markErrors();
            changed();
        };

        // what a line that has just been written into becomes: a channel, with an empty line after it
        var settle = function($row) {
            if (!$row.hasClass('zone-channel-new')) return;
            var zone = zones[current];
            var index = parseInt($row.attr('data-channel'));
            if (!real(zone.channels[index])) return;
            $row.removeClass('zone-channel-new').find('.zone-channel-number').text(index + 1);
            zone.channels.push(blank(zone));
            $row.after(channelRow(zone.channels[index + 1], index + 1, true));
        };

        var select = function(index) {
            // the empty line at the end is of the page, not of the zone
            zones.forEach(function(zone) { zone.channels = zone.channels.filter(real); });
            current = Math.max(0, Math.min(index, zones.length - 1));
            renderList();
            renderDetail();
        };

        // ---- what is done to it

        $detail.on('input change', '.zone-channel [data-field]', function() {
            var $field = $(this);
            var $row = $field.closest('.zone-channel');
            var channel = zones[current].channels[parseInt($row.attr('data-channel'))];
            if (!channel) return;
            var field = $field.attr('data-field');
            channel[field] = $field.val();
            if (field === 'frequency') {
                var text = channel.frequency.trim();
                $field.toggleClass('is-invalid', text !== '' && parseHz(text) === null)
                    .attr('title', text !== '' && parseHz(text) === null ? 'This is not a frequency. Write it in MHz, like 462.5625.' : null);
            } else {
                $field.removeClass('is-invalid').removeAttr('title');
            }
            settle($row);
            if (field === 'mode') {
                // the empty line after it goes on in the mode that has just been picked: a list of
                // channels is mostly of one mode, and it should have to be picked once
                var $next = $row.next('.zone-channel-new');
                var next = zones[current].channels[parseInt($next.attr('data-channel'))];
                if ($next.length && next) {
                    next.mode = channel.mode;
                    $next.find('[data-field=mode]').val(channel.mode);
                }
            }
            refreshList();
            refreshDetail();
            changed();
        });

        // a frequency is shown the way the receiver will store it, once it has been written
        $detail.on('blur', '.zone-channel [data-field=frequency]', function() {
            var hz = parseHz($(this).val());
            if (hz !== null && $(this).val() !== formatMHz(hz)) $(this).val(formatMHz(hz)).trigger('change');
        });

        // down the column with the return key, as in a spreadsheet
        $detail.on('keydown', '.zone-channel input', function(e) {
            if (e.key !== 'Enter') return;
            e.preventDefault();
            var $next = $(this).closest('.zone-channel').next('.zone-channel');
            $next.find('[data-field=' + $(this).attr('data-field') + ']').focus().select();
        });

        $detail.on('click', '.zone-channel [data-action]', function() {
            var zone = zones[current];
            var $row = $(this).closest('.zone-channel');
            var index = parseInt($row.attr('data-channel'));
            var action = $(this).attr('data-action');
            if (action === 'more') {
                $row.toggleClass('open');
                return;
            }
            zone.channels = zone.channels.filter(function(c, i) { return real(c) || i === index; });
            index = Math.min(index, zone.channels.length - 1);
            if (action === 'delete') {
                zone.channels.splice(index, 1);
            } else {
                var to = index + (action === 'up' ? -1 : 1);
                if (to < 0 || to >= zone.channels.length) to = index;
                zone.channels.splice(to, 0, zone.channels.splice(index, 1)[0]);
            }
            errors = [];
            select(current);
        });

        $detail.on('click', '.zone-sort', function() {
            var zone = zones[current];
            zone.channels = zone.channels.filter(real).sort(function(a, b) {
                return (parseHz(a.frequency) || Infinity) - (parseHz(b.frequency) || Infinity);
            });
            errors = [];
            select(current);
        });

        $detail.on('input', '.zone-name', function() {
            zones[current].name = $(this).val();
            $(this).removeClass('is-invalid').removeAttr('title');
            refreshList();
            changed();
        });
        $detail.on('change', '.zone-on', function() {
            zones[current].on = $(this).prop('checked');
            refreshList();
            changed();
        });
        $detail.on('input', '.zone-system', function() {
            zones[current].system = $(this).val();
            $(this).removeClass('is-invalid').removeAttr('title');
            changed();
        });
        $detail.on('click', '.zone-move', function() {
            var to = current + parseInt($(this).attr('data-move'));
            if (to < 0 || to >= zones.length) return;
            zones.splice(to, 0, zones.splice(current, 1)[0]);
            errors = [];
            select(to);
        });
        $detail.on('click', '.zone-export.disabled', function(e) { e.preventDefault(); });
        $editor.on('click', '.zone-export-all.disabled', function(e) { e.preventDefault(); });

        $list.on('click', '.zone-item', function(e) {
            e.preventDefault();
            select(parseInt($(this).attr('data-zone')));
        });

        var addZone = function(name) {
            zones.forEach(function(zone) { zone.channels = zone.channels.filter(real); });
            zones.push({name: name || '', on: false, system: '', channels: []});
            return zones.length - 1;
        };

        $editor.on('click', '.zone-add', function() {
            select(addZone(''));
            $detail.find('.zone-name').focus();
        });

        var $deleteModal = $('#zoneDeleteModal');
        $detail.on('click', '.zone-delete', function() {
            var zone = zones[current];
            var count = zone.channels.filter(real).length;
            var remove = function() {
                zones.splice(current, 1);
                errors = [];
                select(current);
            };
            if (!count) return remove();
            $deleteModal.find('.zone-delete-text').text('Delete the zone ' + (zone.name.trim() || 'without a name')
                + ' and its ' + count + (count === 1 ? ' channel' : ' channels') + '? It is gone for good once this is saved.');
            $deleteModal.find('.confirm').off('click').on('click', function() {
                $deleteModal.modal('hide');
                remove();
            });
            $deleteModal.modal('show');
        });

        // ---- storing

        $save.on('click', function() {
            $save.prop('disabled', true);
            say('Saving...');
            $.ajax('zones', {
                data: JSON.stringify({zones: toStore()}),
                contentType: 'application/json',
                method: 'POST'
            }).done(function(data) {
                if (!data || !Array.isArray(data.zones)) {
                    // sent to the login page instead: the answer is a page, not zones
                    say('Not saved: you are no longer logged in. Log in again in another tab, then save.', 'wrong');
                    $save.prop('disabled', false);
                    return;
                }
                errors = [];
                saved = JSON.stringify(load(data.zones).map(function(zone) {
                    return {id: zone.id, name: zone.name, on: zone.on, system: zone.system, channels: zone.channels};
                }));
                zones = load(data.zones);
                select(current);
                say('Saved.', 'ok');
            }).fail(function(xhr) {
                var answer = xhr.responseJSON || {};
                errors = answer.errors || [];
                if (xhr.status === 401 || xhr.status === 403 || (xhr.status === 200 && !xhr.responseJSON)) {
                    say('Not saved: you are no longer logged in. Log in again in another tab, then save.', 'wrong');
                } else if (errors.length) {
                    var first = errors[0];
                    if (typeof(first.zone) === 'number') current = first.zone;
                    select(current);
                    say('Not saved. ' + (errors.length === 1 ? '' : errors.length + ' things are wrong, the first: ') + first.message, 'wrong');
                } else {
                    say('Not saved: the receiver did not answer (' + (xhr.status || 'no connection') + ').', 'wrong');
                }
                $save.prop('disabled', false);
                $discard.prop('disabled', false);
            });
        });

        $discard.on('click', function() {
            errors = [];
            zones = load(JSON.parse(saved));
            select(current);
            say('');
        });

        window.addEventListener('beforeunload', function(e) {
            if (!dirty()) return;
            e.preventDefault();
            e.returnValue = '';
        });

        // ---- importing: from a file or from what is pasted, looked at before it is added

        var $import = $('#zoneImportModal');
        var found = null;
        var into = null;

        $import.find('.zone-import-mode').html(modeOptions('fm'));

        var importStep = function(second) {
            $import.find('.zone-import-source').toggle(!second);
            $import.find('.zone-import-found').toggle(second);
            $import.find('.zone-import-read').toggle(!second);
            $import.find('.zone-import-back, .zone-import-add').toggle(second);
            $import.find('.zone-import-error').hide();
        };

        $editor.on('click', '.zone-import', function() {
            // from the table of a zone: into that zone, unless the file says otherwise
            into = $(this).attr('data-into') === 'this' && zones[current] ? current : null;
            found = null;
            $import.find('.zone-import-file').val('');
            $import.find('.zone-import-text').val('');
            importStep(false);
            $import.modal('show');
        });

        $import.find('.zone-import-file').on('change', function() {
            var file = this.files && this.files[0];
            if (!file) return;
            var reader = new FileReader();
            reader.onload = function() { $import.find('.zone-import-text').val(reader.result); };
            reader.readAsText(file);
        });

        $import.find('.zone-import-back').on('click', function() { importStep(false); });

        $import.find('.zone-import-read').on('click', function() {
            var text = $import.find('.zone-import-text').val();
            if (!text.trim()) {
                $import.find('.zone-import-error').text('Choose a file, or paste a list.').show();
                return;
            }
            $.ajax('zones/read', {
                data: JSON.stringify({text: text, mode: $import.find('.zone-import-mode').val()}),
                contentType: 'application/json',
                method: 'POST'
            }).done(function(data) {
                if (!data || !Array.isArray(data.zones)) {
                    $import.find('.zone-import-error').text('You are no longer logged in. Log in again in another tab, then read.').show();
                    return;
                }
                found = data;
                showFound();
            }).fail(function(xhr) {
                $import.find('.zone-import-error').text('This could not be read (' + (xhr.status || 'no connection') + ').').show();
            });
        });

        var showFound = function() {
            importStep(true);
            var named = found.zones.filter(function(z) { return z.name; });
            var columns = Object.keys(found.columns || {}).map(function(what) { return found.columns[what]; });
            $import.find('.zone-import-summary').text(
                found.count + (found.count === 1 ? ' channel' : ' channels') + ' found'
                + (named.length ? ' in ' + found.zones.length + (found.zones.length === 1 ? ' zone' : ' zones') : '')
                + (columns.length ? ', from the columns ' + columns.join(', ') : '') + '.'
            );
            var $table = $('<table class="table table-sm zone-import-table"><thead><tr><th>Name</th><th>MHz</th><th>Mode</th><th>Zone</th></tr></thead><tbody></tbody></table>');
            var shown = 0;
            found.zones.forEach(function(zone) {
                zone.channels.forEach(function(c) {
                    if (shown++ >= 8) return;
                    var $row = $('<tr><td></td><td></td><td></td><td></td></tr>');
                    $row.children().eq(0).text(c.name);
                    $row.children().eq(1).text(formatMHz(c.frequency));
                    $row.children().eq(2).text((mode(c.mode) || {name: c.mode}).name);
                    $row.children().eq(3).text(zone.name || '');
                    $table.find('tbody').append($row);
                });
            });
            if (found.count > 8) {
                $table.find('tbody').append($('<tr><td colspan="4" class="text-muted"></td></tr>').find('td')
                    .text('and ' + (found.count - 8) + ' more').end());
            }
            $import.find('.zone-import-preview').empty().append(found.count ? $table : '');

            var $skipped = $import.find('.zone-import-skipped').empty();
            if (found.skipped.length) {
                var $box = $('<div class="alert alert-warning"><b></b><ul></ul></div>');
                $box.find('b').text(found.skipped.length + (found.skipped.length === 1 ? ' line was' : ' lines were') + ' left out:');
                found.skipped.slice(0, 6).forEach(function(s) {
                    $box.find('ul').append($('<li></li>').text('line ' + s.line + ', ' + s.reason + ': ' + s.text));
                });
                if (found.skipped.length > 6) $box.find('ul').append($('<li></li>').text('and ' + (found.skipped.length - 6) + ' more'));
                $skipped.append($box);
            }

            // where they go
            var $target = $import.find('.zone-import-target').empty();
            var option = function(value, label, checked) {
                var $option = $('<div class="form-check"><input class="form-check-input" type="radio" name="zone-import-target">'
                    + '<label class="form-check-label"></label></div>');
                $option.find('input').val(value).prop('checked', checked).attr('id', 'zone-import-' + value);
                $option.find('label').text(label).attr('for', 'zone-import-' + value);
                $target.append($option);
                return $option;
            };
            if (named.length) {
                option('named', 'Into the zones the file names: ' + found.zones.map(function(z) {
                    return (z.name || 'Imported') + ' (' + z.channels.length + ')';
                }).join(', '), true);
            }
            if (into !== null) {
                option('this', 'Into the zone ' + (zones[into].name.trim() || 'that is open'), !named.length);
            }
            var $new = option('new', 'Into a new zone called', !named.length && into === null);
            $new.append('<input type="text" class="form-control form-control-sm zone-import-name" maxlength="40" placeholder="Name of the zone">');
            $import.find('.zone-import-add').prop('disabled', !found.count);
        };

        $import.on('focus', '.zone-import-name', function() {
            $import.find('#zone-import-new').prop('checked', true);
        });

        $import.find('.zone-import-add').on('click', function() {
            var target = $import.find('input[name=zone-import-target]:checked').val();
            var added = 0, there = 0;
            var put = function(index, channels) {
                var zone = zones[index];
                zone.channels = zone.channels.filter(real);
                var has = {};
                zone.channels.forEach(function(c) { has[parseHz(c.frequency)] = true; });
                load([{channels: channels}])[0].channels.forEach(function(c) {
                    // a frequency is in a zone once
                    if (has[parseHz(c.frequency)]) { there++; return; }
                    has[parseHz(c.frequency)] = true;
                    zone.channels.push(c);
                    added++;
                });
                return index;
            };
            var byName = function(name) {
                for (var i = 0; i < zones.length; i++) {
                    if (zones[i].name.trim().toLowerCase() === name.toLowerCase()) return i;
                }
                return addZone(name);
            };
            var all = [].concat.apply([], found.zones.map(function(z) { return z.channels; }));
            var show;
            if (target === 'named') {
                found.zones.forEach(function(z) { show = put(byName(z.name || 'Imported'), z.channels); });
            } else if (target === 'this' && into !== null) {
                show = put(into, all);
            } else {
                var name = ($import.find('.zone-import-name').val() || '').trim();
                if (!name) {
                    $import.find('.zone-import-error').text('The new zone needs a name.').show();
                    return;
                }
                show = put(byName(name), all);
            }
            $import.modal('hide');
            errors = [];
            select(show);
            say('Added ' + added + (added === 1 ? ' channel' : ' channels')
                + (there ? '; ' + there + (there === 1 ? ' was' : ' were') + ' there already' : '') + '. Not saved yet.', 'dirty');
        });

        // ---- and so it begins

        zones = load(given.zones || []);
        saved = JSON.stringify(toStore());
        select(0);
    });
};
