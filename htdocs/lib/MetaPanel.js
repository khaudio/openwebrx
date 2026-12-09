function MetaPanel(el) {
    this.el = el;
    this.modes = [];
}

MetaPanel.prototype.update = function(data) {
};

MetaPanel.prototype.isSupported = function(data) {
    return this.modes.includes(data.protocol);
};

MetaPanel.prototype.clear = function() {
    this.el.find(".openwebrx-meta-slot").removeClass("active").removeClass("sync");
};

function DmrMetaSlot(el) {
    this.el = $(el);
    this.clear();
}

DmrMetaSlot.prototype.update = function(data) {
    this.el[data['sync'] ? "addClass" : "removeClass"]("sync");
    if (data['sync'] && data['sync'] === "voice") {
        this.setId(data['additional'] && data['additional']['callsign'] || data['talkeralias'] || data['source']);
        this.setName(data['additional'] && data['additional']['fname']);
        this.setMode(['group', 'direct'].includes(data['type']) ? data['type'] : undefined);
        this.setTarget(data['target']);
        this.setLocation(data['lat'], data['lon'], this.getCallsign(data));
        this.el.addClass("active");
    } else {
        this.clear();
    }
};

DmrMetaSlot.prototype.getCallsign = function(data) {
    if ('additional' in data) {
        return data['additional']['callsign'];
    }
    if ('talkeralias' in data) {
        var matches = /^([A-Z0-9]+)(\s.*)?$/.exec(data['talkeralias']);
        if (matches) return matches[1];
    }
};

DmrMetaSlot.prototype.setId = function(id) {
    if (this.id === id) return;
    this.id = id;
    this.el.find('.openwebrx-dmr-id .dmr-id').text(id || '');
}

DmrMetaSlot.prototype.setName = function(name) {
    if (this.name === name) return;
    this.name = name;
    this.el.find('.openwebrx-dmr-name').text(name || '');
};

DmrMetaSlot.prototype.setMode = function(mode) {
    if (this.mode === mode) return;
    this.mode = mode;
    var classes = ['group', 'direct'].filter(function(c){
        return c !== mode;
    });
    this.el.removeClass(classes.join(' ')).addClass(mode);
}

DmrMetaSlot.prototype.setTarget = function(target) {
    if (this.target === target) return;
    this.target = target;
    this.el.find('.openwebrx-dmr-target').text(target || '');
}

DmrMetaSlot.prototype.setLocation = function(lat, lon, callsign) {
    var hasLocation = lat && lon && callsign && callsign != '';
    if (hasLocation === this.hasLocation && this.callsign === callsign) return;
    this.hasLocation = hasLocation; this.callsign = callsign;
    var html = '';
    if (hasLocation) {
        html = '<a class="openwebrx-maps-pin" href="map?callsign=' + encodeURIComponent(callsign) + '" target="_blank"><svg viewBox="0 0 20 35"><use xlink:href="static/gfx/svg-defs.svg#maps-pin"></use></svg></a>';
    }
    this.el.find('.openwebrx-dmr-id .location').html(html);
}

DmrMetaSlot.prototype.clear = function() {
    this.setId();
    this.setName();
    this.setMode();
    this.setTarget();
    this.setLocation();
    this.el.removeClass("active");
};

function DmrMetaPanel(el) {
    MetaPanel.call(this, el);
    this.modes = ['DMR'];
    this.slots = this.el.find('.openwebrx-meta-slot').toArray().map(function(el){
        return new DmrMetaSlot(el);
    });
}

DmrMetaPanel.prototype = new MetaPanel();

DmrMetaPanel.prototype.update = function(data) {
    if (!this.isSupported(data)) return;
    if (data['slot']) {
        var slot = this.slots[data['slot']];
        slot.update(data);
    } else {
        this.clear();
    }
}

DmrMetaPanel.prototype.clear = function() {
    MetaPanel.prototype.clear.call(this);
    this.el.find(".openwebrx-dmr-timeslot-panel").removeClass("muted");
    this.slots.forEach(function(slot) {
        slot.clear();
    });
};

function YsfMetaPanel(el) {
    MetaPanel.call(this, el);
    this.modes = ['YSF'];
    this.clear();
}

YsfMetaPanel.prototype = new MetaPanel();

YsfMetaPanel.prototype.update = function(data) {
    if (!this.isSupported(data)) return;
    this.setMode(data['mode']);

    if (data['mode'] && data['mode'] !== "") {
        this.setSource(data['source']);
        this.setLocation(data['lat'], data['lon'], data['source']);
        this.setUp(data['up']);
        this.setDown(data['down']);
        if (data['mode'].indexOf('data') < 0) {
            this.el.find(".openwebrx-meta-slot").addClass("active");
        }
    } else {
        this.clear();
    }
};

YsfMetaPanel.prototype.clear = function() {
    MetaPanel.prototype.clear.call(this);
    this.setMode();
    this.setSource();
    this.setLocation();
    this.setUp();
    this.setDown();
};

YsfMetaPanel.prototype.setMode = function(mode) {
    if (this.mode === mode) return;
    this.mode = mode;
    this.el.find('.openwebrx-ysf-mode').text(mode || '');
};

YsfMetaPanel.prototype.setSource = function(source) {
    if (this.source === source) return;
    this.source = source;
    this.el.find('.openwebrx-ysf-source .callsign').text(source || '');
};

YsfMetaPanel.prototype.setLocation = function(lat, lon, callsign) {
    var hasLocation = lat && lon && callsign && callsign != '';
    if (hasLocation === this.hasLocation && this.callsign === callsign) return;
    this.hasLocation = hasLocation; this.callsign = callsign;
    var html = '';
    if (hasLocation) {
        html = '<a class="openwebrx-maps-pin" href="map?callsign=' + encodeURIComponent(callsign) + '" target="_blank"><svg viewBox="0 0 20 35"><use xlink:href="static/gfx/svg-defs.svg#maps-pin"></use></svg></a>';
    }
    this.el.find('.openwebrx-ysf-source .location').html(html);
};

YsfMetaPanel.prototype.setUp = function(up) {
    if (this.up === up) return;
    this.up = up;
    this.el.find('.openwebrx-ysf-up').text(up || '');
};

YsfMetaPanel.prototype.setDown = function(down) {
    if (this.down === down) return;
    this.down = down;
    this.el.find('.openwebrx-ysf-down').text(down || '');
}

function DStarMetaPanel(el) {
    MetaPanel.call(this, el);
    this.modes = ['DSTAR'];
    this.clear();
}

DStarMetaPanel.prototype = new MetaPanel();

DStarMetaPanel.prototype.update = function(data) {
    if (!this.isSupported(data)) return;

    if (data['sync'] && data['sync'] == 'voice') {
        this.el.find(".openwebrx-meta-slot").addClass("active");
        this.setOurCall(data['ourcall']);
        this.setYourCall(data['yourcall']);
        this.setDeparture(data['departure']);
        this.setDestination(data['destination']);
        this.setMessage(data['message']);
        this.setLocation(data['lat'], data['lon'], data['ourcall']);
    } else {
        this.clear();
    }
};

DStarMetaPanel.prototype.setOurCall = function(ourcall) {
    if (this.ourcall === ourcall) return;
    this.ourcall = ourcall;
    this.el.find('.openwebrx-dstar-ourcall .callsign').text(ourcall || '');
};

DStarMetaPanel.prototype.setYourCall = function(yourcall) {
    if (this.yourcall === yourcall) return;
    this.yourcall = yourcall;
    this.el.find('.openwebrx-dstar-yourcall').text(yourcall || '');
};

DStarMetaPanel.prototype.setDeparture = function(departure) {
    if (this.departure === departure) return;
    this.departure = departure;
    this.el.find('.openwebrx-dstar-departure').text(departure || '');
};

DStarMetaPanel.prototype.setDestination = function(destination) {
    if (this.destination === destination) return;
    this.destination = destination;
    this.el.find('.openwebrx-dstar-destination').text(destination || '');
};

DStarMetaPanel.prototype.setMessage = function(message) {
    if (this.message === message) return;
    this.message = message;
    this.el.find('.openwebrx-dstar-message').text(message || '');
}

DStarMetaPanel.prototype.clear = function() {
    MetaPanel.prototype.clear.call(this);
    this.setOurCall();
    this.setYourCall();
    this.setDeparture();
    this.setDestination();
    this.setMessage();
    this.setLocation();
};

DStarMetaPanel.prototype.setLocation = function(lat, lon, callsign) {
    var hasLocation = lat && lon && callsign && callsign != '';
    if (hasLocation === this.hasLocation && this.callsign === callsign) return;
    this.hasLocation = hasLocation; this.callsign = callsign;
    var html = '';
    if (hasLocation) {
        html = '<a class="openwebrx-maps-pin" href="map?callsign=' + encodeURIComponent(callsign) + '" target="_blank"><svg viewBox="0 0 20 35"><use xlink:href="static/gfx/svg-defs.svg#maps-pin"></use></svg></a>';
    }
    this.el.find('.openwebrx-dstar-ourcall .location').html(html);
};

function NxdnMetaPanel(el) {
    MetaPanel.call(this, el);
    this.modes = ['NXDN'];
    this.clear();
}

NxdnMetaPanel.prototype = new MetaPanel();

NxdnMetaPanel.prototype.update = function(data) {
    if (!this.isSupported(data)) return;

    if (data['sync'] && data['sync'] === 'voice') {
        this.el.find(".openwebrx-meta-slot").addClass("active");
        this.setSource(data['additional'] && data['additional']['callsign'] || data['source']);
        this.setName(data['additional'] && data['additional']['fname']);
        this.setDestination(data['destination']);
        this.setMode(['conference', 'individual'].includes(data['type']) ? data['type'] : undefined);
    } else {
        this.clear();
    }
};

NxdnMetaPanel.prototype.setSource = function(source) {
    if (this.source === source) return;
    this.source = source;
    this.el.find('.openwebrx-nxdn-source').text(source || '');
};

NxdnMetaPanel.prototype.setName = function(name) {
    if (this.name === name) return;
    this.name = name;
    this.el.find('.openwebrx-nxdn-name').text(name || '');
};

NxdnMetaPanel.prototype.setDestination = function(destination) {
    if (this.destination === destination) return;
    this.destination = destination;
    this.el.find('.openwebrx-nxdn-destination').text(destination || '');
};

NxdnMetaPanel.prototype.setMode = function(mode) {
    if (this.mode === mode) return;
    this.mode = mode;

    var modes = ['individual', 'conference'];
    var classes = modes.filter(function(c){
        return c !== mode;
    });
    this.el.find('.openwebrx-meta-slot').removeClass(classes.join(' ')).addClass(mode);
};

NxdnMetaPanel.prototype.clear = function() {
    MetaPanel.prototype.clear.call(this);
    this.setMode();
    this.setSource();
    this.setName();
    this.setDestination();
};

function M17MetaPanel(el) {
    MetaPanel.call(this, el);
    this.modes = ['M17'];
    this.clear();
}

M17MetaPanel.prototype = new MetaPanel();

M17MetaPanel.prototype.update = function(data) {
    if (!this.isSupported(data)) return;

    if (data['sync'] && data['sync'] === 'voice') {
        this.el.find(".openwebrx-meta-slot").addClass("active");
        this.setSource(data['source']);
        this.setDestination(data['destination']);
    } else {
        this.clear();
    }
};

M17MetaPanel.prototype.setSource = function(source) {
    if (this.source === source) return;
    this.source = source;
    this.el.find('.openwebrx-m17-source').text(source || '');
};

M17MetaPanel.prototype.setDestination = function(destination) {
    if (this.destination === destination) return;
    this.destination = destination;
    this.el.find('.openwebrx-m17-destination').text(destination || '');
};

M17MetaPanel.prototype.clear = function() {
    MetaPanel.prototype.clear.call(this);
    this.setSource();
    this.setDestination();
};

function RdsMetaPanel(el) {
    MetaPanel.call(this, el);
    this.modes = ['RDS'];
    this.enabled = false;
    this.timeout = false;
    this.clear();
}

RdsMetaPanel.prototype = new MetaPanel();

RdsMetaPanel.prototype.update = function(data) {
    if (!this.isSupported(data)) return;
    var me = this;

    // automatically clear metadata panel when no RDS data is received for more than ten seconds
    if (this.timeout) clearTimeout(this.timeout);
    this.timeout = setTimeout(function(){
        me.clear();
    }, 10000);

    if ('pi' in data && data.pi !== this.pi) {
        this.clear();
        this.pi = data.pi;
    }

    var $el = $(this.el);

    if ('ps' in data) {
        this.ps = data.ps;
    }

    if ('prog_type' in data) {
        $el.find('.rds-prog_type').text(data['prog_type']);
    }

    if ('callsign' in data) {
        this.callsign = data.callsign;
    } else if ('callsign_uncertain' in data) {
        this.callsign = data.callsign_uncertain + '?';
    }

    if ('pi' in data) {
        this.pi = data.pi
    }

    if ('clock_time' in data) {
        var date = new Date(Date.parse(data.clock_time));
        $el.find('.rds-clock').text(date.toLocaleString([], {dateStyle: 'short', timeStyle: 'short'}));
    }

    if ('radiotext_plus' in data) {
        // prefer displaying radiotext plus over radiotext
        this.radiotext_plus = this.radiotext_plus || {
            item_toggle: -1,
            news: []
        };

        var tags = {};
        if ('tags' in data.radiotext_plus) {
            tags = Object.fromEntries(data.radiotext_plus.tags.map(function (tag) {
                return [tag['content-type'], tag['data']]
            }));
        }

        if (data.radiotext_plus.item_toggle !== this.radiotext_plus.item_toggle) {
            this.radiotext_plus.item_toggle = data.radiotext_plus.item_toggle;
            this.radiotext_plus.item = '';
        }

        this.radiotext_plus.item_running = !!data.radiotext_plus.item_running;

        if ('item.artist' in tags && 'item.title' in tags) {
            this.radiotext_plus.item = tags['item.artist'] + ' - ' + tags['item.title'];
        } else {
            var items = Object.entries(tags).filter(function (e) {
                return e[0].startsWith("item.")
            })
            if (items.length) {
                this.radiotext_plus.item = items.map(function (e) {
                    return e[0].substr(5, 1).toUpperCase() + e[0].substr(6) + ': ' + e[1];
                }).join('; ');
            }
        }

        if ('programme.now' in tags) {
            this.radiotext_plus.programme = tags['programme.now'];
        }

        if ('programme.homepage' in tags) {
            this.radiotext_plus.homepage = tags['programme.homepage'];
        }

        if ('stationname.long' in tags) {
            this.long_stationname = tags['stationname.long'];
        }

        if ('stationname.short' in tags) {
            this.short_stationname = tags['stationname.short'];
        }

        if ('info.news' in tags) {
            var n = tags['info.news'];
            var i = this.radiotext_plus.news.indexOf(n);
            if (i >= 0) {
                this.radiotext_plus.news.splice(i, 1);
            }
            this.radiotext_plus.news.push(n);
            // limit the number of items
            this.radiotext_plus.news = this.radiotext_plus.news.slice(-5);
        }

        if ('info.weather' in tags) {
            this.radiotext_plus.weather = tags['info.weather'];
        }
    }

    if ('radiotext' in data && !this.radiotext_plus) {
        this.radiotext = data.radiotext;
    }

    if (this.radiotext_plus) {
        $el.find('.rds-radiotext').empty();
        if (this.radiotext_plus.item_running) {
            $el.find('.rds-rtplus-item').text(this.radiotext_plus.item || '');
        } else {
            $el.find('.rds-rtplus-item').empty();
        }
        $el.find('.rds-rtplus-programme').text(this.radiotext_plus.programme || '');
        $el.find('.rds-rtplus-news').empty().html(this.radiotext_plus.news.map(function(n){
            return $('<li>').text(n);
        }));
        $el.find('.rds-rtplus-weather').text(this.radiotext_plus.weather || '');
        if (this.radiotext_plus.homepage) {
            var url = this.radiotext_plus.homepage;
            // prefix with a protcol if not present. we'll assume https, should be generally available these days.
            if (url.indexOf('://') < 0) url = 'https://' + url;
            // avoid updating the link if not necessary since that would prevent the user from clicking it
            if ($el.find('.rds-rtplus-homepage a').attr('href') !== url) {
                var link = $('<a href="' + url + '" target="_blank"></a>').text(this.radiotext_plus.homepage);
                $el.find('.rds-rtplus-homepage').html(link);
            }
        }
    } else {
        $el.find('.rds-radiotext-plus .autoclear').empty();
        $el.find('.rds-radiotext').text(this.radiotext || '');
    }

    $el.find('.rds-stationname').text(this.long_stationname || this.ps);
    $el.find('.rds-callsign').text(this.short_stationname || this.callsign);
    $el.find('.rds-identifier').text('PI:' + this.pi);
};

RdsMetaPanel.prototype.isSupported = function(data) {
    return this.modes.includes(data.mode);
};

RdsMetaPanel.prototype.setEnabled = function(enabled) {
    if (enabled === this.enabled) return;
    this.enabled = enabled;
    if (enabled) {
        $(this.el).removeClass('disabled').html(
            '<div class="rds-container">' +
                '<div class="rds-top-line">' +
                    '<span class="rds-callsign rds-autoclear"></span>' +
                    '<span class="rds-identifier rds-autoclear"></span>' +
                '</div>' +
                '<div class="rds-stationname rds-autoclear"></div>' +
                '<div class="rds-radiotext rds-autoclear"></div>' +
                '<div class="rds-radiotext-plus">' +
                    '<div class="rds-rtplus-programme rds-autoclear"></div>' +
                    '<div class="rds-rtplus-item rds-autoclear"></div>' +
                    '<ul class="rds-rtplus-news rds-autoclear"></ul>' +
                    '<div class="rds-rtplus-weather rds-autoclear"></div>' +
                    '<div class="rds-rtplus-homepage rds-autoclear"></div>' +
                '</div>' +
                '<div class="rds-bottom-line">' +
                    '<span class="rds-prog_type rds-autoclear"></span>' +
                    '<span class="rds-clock rds-autoclear"></span>' +
                '</div>' +
            '</div>'
        );
    } else {
        $(this.el).addClass('disabled').emtpy()
    }
};

RdsMetaPanel.prototype.clear = function() {
    $(this.el).find('.rds-autoclear').empty();
    this.pi = '';
    this.ps = '';
    this.callsign = '';
    this.long_stationname = '';
    this.short_stationname = '';

    this.radiotext = '';
    this.radiotext_plus = false;
};

function HdrMetaPanel(el) {
    MetaPanel.call(this, el);
    this.modes = ['HDR'];
    this.frequency = -1;
    this.program = -1;

    // Create info panel
    var $container = $(
        '<div class="hdr-container">' +
            '<div class="hdr-top-line">' +
                '<select id="hdr-program-id" class="hdr-selector"></select>' +
                '<span class="hdr-identifier"></span>' +
            '</div>' +
            '<div class="hdr-station"></div>' +
            '<div class="hdr-message"></div>' +
            '<div id="hdr-logo" class="hdr-image"></div>' +
            '<div class="hdr-title"></div>' +
            '<div class="hdr-artist"></div>' +
            '<div class="hdr-album"></div>' +
            '<div class="hdr-bottom-line">' +
                '<span class="hdr-genre"></span>' +
            '</div>' +
        '</div>'
    );

    $(this.el).append($container);

    var $select = $('#hdr-program-id');
    $select.hide();
    $select.on("change", function() {
        var id = parseInt($(this).val());
        UI.getDemodulator().setAudioServiceId(id);
    });
}

HdrMetaPanel.prototype = new MetaPanel();

HdrMetaPanel.prototype.update = function(data) {
    if (!this.isSupported(data)) return;

    // Clear logo image when frequency or HD program changes.
    var frequencyChanged =
        'frequency' in data && data.frequency != this.frequency;
    var programChanged =
        'program' in data && data.program != this.program;

    if (frequencyChanged || programChanged) {
        if ('frequency' in data) this.frequency = data.frequency;
        if ('program' in data) this.program = data.program;
        $('#hdr-logo').html('');
    }

    // If there is an image, display it and do not parse further
    if ('image' in data && 'data' in data) {
        $('#hdr-logo').html(
            '<img src="data:image/png;base64,' + data.data + '">'
        );
        return;
    }

    // Convert FCC ID to hexadecimal
    var fcc_id = '';
    if ('fcc_id' in data) {
        fcc_id = data.fcc_id.toString(16).toUpperCase();
        fcc_id = '0x' + ('0000' + fcc_id).slice(-4);
        fcc_id = ('country' in data?  data.country + ':' : '') + fcc_id;
    }

    // Update panel
    var $el = $(this.el);
    $el.find('.hdr-identifier').text(fcc_id);
    $el.find('.hdr-station').text(data.station || '');
    $el.find('.hdr-message').text(data.alert || data.message || data.slogan || '');
    $el.find('.hdr-title').text(data.title || '');
    $el.find('.hdr-artist').text(data.artist || '');
    $el.find('.hdr-genre').text(data.genre || '');
    $el.find('.hdr-album').text(data.album || '');

    // Update program selector
    var $select = $('#hdr-program-id');
    if (data.audio_services && data.audio_services.length) {
        $select.html(data.audio_services.map(function(pgm) {
            var selected = data.program == pgm.id? ' selected' : '';
            return '<option value="' + pgm.id + '"' + selected + '>P' +
                (pgm.id + 1) + ' - ' + pgm.name + '</option>';
        }).join());
        $select.show();
    } else {
        $select.html('');
        $select.hide();
    }
};

HdrMetaPanel.prototype.isSupported = function(data) {
    return this.modes.includes(data.mode);
};

function DabMetaPanel(el) {
    MetaPanel.call(this, el);
    var me = this;
    this.modes = ['DAB'];
    this.service_id = 0;
    this.$select = $('<select id="dab-service-id"></select>');
    this.$select.on("change", function() {
        me.service_id = parseInt($(this).val());
        UI.getDemodulator().setAudioServiceId(me.service_id);
    });
    var $container = $(
        '<div class="dab-container">' +
            '<div class="dab-auto-clear dab-ensemble-id"></div>' +
            '<div class="dab-auto-clear dab-ensemble-label"></div>' +
            '<div class="dab-auto-clear dab-timestamp"></div>' +
            '<label for="dab-service-id">DAB Programme:</label>' +
        '</div>'
    );
    $container.append(this.$select);
    $(this.el).append($container);
    this.clear();
    this.programmeTimeout = false;
};

DabMetaPanel.prototype = new MetaPanel();

DabMetaPanel.prototype.isSupported = function(data) {
    return this.modes.includes(data.mode);
};

DabMetaPanel.prototype.update = function(data) {
    if (!this.isSupported(data)) return;

    if ('ensemble_id' in data) {
        $(this.el).find('.dab-ensemble-id').text('0x' + data.ensemble_id.toString(16));
    }

    if ('ensemble_label' in data) {
        $(this.el).find('.dab-ensemble-label').text(data.ensemble_label);
    }

    if ('timestamp' in data) {
        var date = new Date(data.timestamp * 1000);
        $(this.el).find('.dab-timestamp').text(date.toLocaleString([], {dateStyle: 'short', timeStyle: 'medium'}));
    }

    if ('programmes' in data) {
        var options = Object.entries(data.programmes).map(function(e) {
            return '<option value="' + e[0] + '">' + e[1] + '</option>';
        });
        this.$select.html(
            options.join('') +
            '<option value="" disabled selected hidden>Loading...</option>'
        );

        var me = this;
        if (this.programmeTimeout) clearTimeout(this.programmeTimeout);
        this.programmeTimeout = setTimeout(function() {
            // user has selected a programme to play. don't interfere.
            me.$select.val(this.service_id);
            if (me.$select.val()) return;
            me.$select.val(me.$select.find('option:first').val()).change();
        }, 1000);
    }
};

DabMetaPanel.prototype.clear = function() {
    this.service_id = 0;
    $(this.el).find('.dab-auto-clear').empty();
    this.$select.html(
        '<option value="" disabled selected hidden>Loading...</option>'
    );
};

function DrmMetaPanel(el) {
    MetaPanel.call(this, el);
    this.modes = ['DRM'];
    this.frequency = -1;

    // Create info panel
    var $container = $(
        '<div class="drm-container">' +
            '<div class="drm-line">' +
                '<span class="drm-indicator drm-io">IO</span>' +
                '<span class="drm-indicator drm-time">Time</span>' +
                '<span class="drm-indicator drm-frame">Frame</span>' +
                '<span class="drm-indicator drm-fac">FAC</span>' +
                '<span class="drm-indicator drm-sdc">SDC</span>' +
                '<span class="drm-indicator drm-msc">MSC</span>' +
            '</div>' +
            '<div class="drm-separator">' +
                '<span class="drm-left">IF Level</span>' +
                '<span class="drm-right drm-if"></span>' +
                '<span class="drm-left">SNR</span>' +
                '<span class="drm-right drm-snr"></span>' +
            '</div>' +
            '<div class="drm-line">' +
                '<span class="drm-left">Mode</span>' +
                '<span class="drm-right drm-mode">-</span>' +
                '<span class="drm-left">Bandwidth</span>' +
                '<span class="drm-right drm-bandwidth">-</span>' +
            '</div>' +
            '<div class="drm-line">' +
                '<span class="drm-left">SDC</span>' +
                '<span class="drm-right drm-sdc-qam">-</span>' +
                '<span class="drm-left">MSC</span>' +
                '<span class="drm-right drm-msc-qam">-</span>' +
            '</div>' +
            '<div class="drm-line">' +
                '<span class="drm-left">Interleave</span>' +
                '<span class="drm-right drm-interleave">-</span>' +
                '<span class="drm-left">Protection</span>' +
                '<span class="drm-right">' +
                  '<span class="drm-indicator drm-prot-a">A</span>' +
                  '<span class="drm-indicator drm-prot-b">B</span>' +
                '</span>' +
            '</div>' +
            '<div class="drm-separator">' +
                '<span class="drm-audio drm-indicator">Audio</span>' +
                '<span class="drm-data drm-indicator">Data</span>' +
                '<span class="drm-indicator drm-guide">Guide</span>' +
                '<span class="drm-indicator drm-journaline">Journaline</span>' +
                '<span class="drm-indicator drm-slideshow">Slideshow</span>' +
            '</div>' +
            '<div class="drm-line drm-programs"></div>' +
        '</div>'
    );

    $(this.el).append($container);
};

DrmMetaPanel.prototype = new MetaPanel();

DrmMetaPanel.prototype.update = function(data) {
    if (!this.isSupported(data)) return;

    // Update panel
    this.setIndicator('io', data.status.io);
    this.setIndicator('time', data.status.time);
    this.setIndicator('frame', data.status.frame);
    this.setIndicator('fac', data.status.fac);
    this.setIndicator('sdc', data.status.sdc);
    this.setIndicator('msc', data.status.msc);

    this.setIndicator('guide', data.media.program_guide);
    this.setIndicator('journaline', data.media.journaline);
    this.setIndicator('slideshow', data.media.slideshow);

    this.setIndicator('prot-a', data.coding && data.coding.protection_a > 0? 1:0);
    this.setIndicator('prot-b', data.coding && data.coding.protection_b > 0? 1:0);
    this.setIndicator('audio', data.services && data.services.audio > 0? 1:0);
    this.setIndicator('data', data.services && data.services.data > 0? 1:0);

    this.setText('if', '' + data.signal.if_level_db + ' dB');
    this.setText('snr', '' + data.signal.snr_db + ' dB');

    if (data.drm_mode) {
        var mode = ['A', 'B', 'C', 'D'][data.drm_mode.robustness] || '?';
        var bw = ['4.5 kHz', '5 kHz', '9 kHz', '10 kHz', '18 kHz', '20 kHz'][data.drm_mode.bandwidth] || '?';
        var ilv = ['Short', 'Long'][data.drm_mode.interleaver] || '?';
        this.setText('mode', mode);
        this.setText('bandwidth', bw);
        this.setText('interleave', ilv);
    } else {
        this.setText('mode', '-');
        this.setText('bandwidth', '-');
        this.setText('interleave', '-');
    }

    if (data.coding) {
        this.setQam('sdc-qam', data.coding.sdc_qam);
        this.setQam('msc-qam', data.coding.msc_qam);
    } else {
        this.setText('sdc-qam', '-');
        this.setText('msc-qam', '-');
    }

//    if (data.received_time > 0) {
//        this.setText('clock', Utils.HHMMSS(data.received_time));
//    } else {
//        this.setText('clock', '');
//    }

    var programs = '';
    if (data.service_list) {
        programs += '';
        for (var j = 0 ; j < data.service_list.length ; j++) {
            var entry = data.service_list[j];
            var codec = ['AAC', 'OPUS', 'RESERVED', 'xHE-AAC'][entry.audio_coding] || '?';
            var id = '0x' + entry.id.toUpperCase();
            var type = entry.program_type? entry.program_type.name
                     : entry.is_audio? entry.audio_mode
                     : 'Data';

            programs +=
                '<div class="drm-program">' +
                    '<div style="color:yellow;"><b>' + entry.label + '</b> (ID: ' + id + ')</div>';

            if (entry.text) {
                programs += '<div style="color:cyan;" class="drm-label">' + entry.text + '</div>';
            }

            programs +=
                '<div>' +
                    '<span class="drm-label">Type:&nbsp;</span>' +
                    '<span class="drm-value">' + type + '</span>';

            if (entry.is_audio) {
                programs +=
                    ' | <span class="drm-label">Codec:&nbsp;</span>' +
                    '<span class="drm-value">' + codec + '</span>';
            }

            if (entry.bitrate_kbps) {
                programs +=
                    ' | <span class="drm-label">Bitrate:&nbsp;</span>' +
                    '<span class="drm-value">' + entry.bitrate_kbps + ' kbps</span>';
            }

            if (entry.protection_mode) {
                programs +=
                    ' | <span class="drm-label">Protection:&nbsp;</span>' +
                    '<span class="drm-value">' + entry.protection_mode + '</span>';
            }

            if (entry.country && entry.country.name) {
                programs +=
                    ' | <span class="drm-label">Country:&nbsp;</span>' +
                    '<span class="drm-value">' + entry.country.name + '</span>';
            }

            if (entry.language && entry.language.name) {
                programs +=
                    ' | <span class="drm-label">Language:&nbsp;</span>' +
                    '<span class="drm-value">' + entry.language.name + '</span>';
            }

            programs += '</div></div>';
        }
    }

    $(this.el).find('.drm-programs').html(programs);
};

DrmMetaPanel.prototype.isSupported = function(data) {
    return this.modes.includes(data.mode);
};

DrmMetaPanel.prototype.setQam = function(name, n) {
    this.setText(name, ['4-QAM', '16-QAM', '64-QAM'][n] || '?');
};

DrmMetaPanel.prototype.setText = function(name, text) {
    $(this.el).find('.drm-' + name).text(text);
};

DrmMetaPanel.prototype.setIndicator = function(name, value, text = null) {
    var $el = $(this.el).find('.drm-' + name);

    // Remove all color
    $el.removeClass('drm-error');
    $el.removeClass('drm-off');
    $el.removeClass('drm-on');

    // Set new color based on the value
    if (value > 0) {
        $el.addClass('drm-on');
    } else if (value == 0) {
        $el.addClass('drm-off');
    } else {
        $el.addClass('drm-error');
    }

    // Set new text, if given
    if (text != null) $el.text(text);
};

function TetraMetaPanel(el) {
    MetaPanel.call(this, el);
    this.clear();
}

TetraMetaPanel.prototype = new MetaPanel();

TetraMetaPanel.prototype.isSupported = function(data) {
    // TetraParser emits data.mode = 'TETRA'
    return data.mode === 'TETRA';
};

TetraMetaPanel.prototype.row = function(name, value) {
    return(
        '<tr><td align="right">' + name +
        '&nbsp;</td><td align="left">' + value +
        '</td></tr>'
    );
};

TetraMetaPanel.prototype.update = function(data) {
    if (!this.isSupported(data)) return;

    var slot = this.el.find('.openwebrx-meta-slot');

    slot.addClass('active');

    var html = '<table class="openwebrx-tetra-display" columns="2">';

    if (data.ft)
        html += this.row('TS:', data.ft);
    if (data.network)
        html += this.row('Net:', data.network);
    if (data.mcc)
        html += this.row('CCode:', data.mcc + ',' + data.mnc + ',' + data.bcc);
    html += this.row('','');
    html += this.row('','');
    if (data.tx_mhz)
        html += this.row('TX:', data.tx_mhz.toFixed(3) + 'Mhz');
    if (data.rx_mhz)
        html += this.row('RX:', data.rx_mhz.toFixed(3) + 'Mhz');
    html += this.row('','');
    html += this.row('','');
    if (data.rfdb)
        html += this.row('Signal:', data.rfdb.toFixed(1) + 'dB');
    if (data.offset)
        html += this.row('Offset:', data.offset + 'Hz');

    // Subscriber identities
    var ssi = [];
    if (data.ssi && data.ssi.length)   ssi = ssi.concat(data.ssi);
    if (data.ussi && data.ussi.length) ssi = ssi.concat(data.ussi);
    if (ssi.length)
        html += this.row('SSI:', ssi.join(', '));

    html += '</table>';
    slot.html(html);
};

TetraMetaPanel.prototype.clear = function() {
    MetaPanel.prototype.clear.call(this);
    this.el.find('.openwebrx-meta-slot').empty();
};

function P25MetaPanel(el) {
    MetaPanel.call(this, el);
    this.clear();
}

P25MetaPanel.prototype = new MetaPanel();

P25MetaPanel.prototype.isSupported = function(data) {
    return data.protocol === 'P25';
};

P25MetaPanel.prototype.setSource = function(source) {
    if (this.source === source) return;
    this.source = source;
    this.el.find('.openwebrx-p25-source').text(source || '');
};

P25MetaPanel.prototype.setDestination = function(destination) {
    if (this.destination === destination) return;
    this.destination = destination;
    this.el.find('.openwebrx-p25-destination').text(destination || '');
};

P25MetaPanel.prototype.setEncryption = function(encryption) {
    if (this.encryption === encryption) return;
    this.encryption = encryption;
    this.el.find('.openwebrx-p25-encryption').text(encryption || '');
};

P25MetaPanel.prototype.setMode = function(mode) {
    if (this.mode === mode) return;
    this.mode = mode;
    var classes = ['group', 'direct'].filter(function(c){
        return c !== mode;
    });
    this.el.find('.openwebrx-meta-slot').removeClass(classes.join(' ')).addClass(mode);
}

P25MetaPanel.prototype.update = function(data) {
    if (!this.isSupported(data)) return;

    if (data.sync === 'voice') {
        this.el.find('.openwebrx-meta-slot').addClass('active');

        this.setSource(data.source);
        this.setDestination(data.destination);
        this.setMode(['group', 'direct'].includes(data.type) ? data.type : undefined);

        if ((data.encryption === 'encrypted') && data.algid) {
            var encryption = data.algorithm || ('ALGID=0x' + parseInt(data.algid).toString(16).toUpperCase());
            this.setEncryption(encryption);
        } else {
            this.setEncryption();
        }
    } else {
        this.clear();
    }
};

P25MetaPanel.prototype.clear = function() {
    MetaPanel.prototype.clear.call(this);
    this.setMode();
    this.setSource();
    this.setDestination();
    this.setEncryption();
};

// Digital voice decoded by DSD-FME: who is talking, on each of the two time slots where there are
// two, what kind of signal the decoder has, and where it has gone to follow a call.
function DsdMetaPanel(el) {
    MetaPanel.call(this, el);
    this.modes = ['DSD'];
    this.slots = this.el.find('.openwebrx-meta-slot').toArray().map(function(slot) {
        return $(slot);
    });
    this.clear();
}

DsdMetaPanel.prototype = new MetaPanel();

DsdMetaPanel.prototype.update = function(data) {
    if (!this.isSupported(data)) return;
    if ('signal' in data) {
        this.signal = data.signal;
        this.showHeader();
    }
    if ('tuned' in data) {
        this.tuned = data.tuned;
        this.showHeader();
    }
    if ('slot' in data && data.slot in this.slots) {
        if (data.sync === 'voice') {
            this.showCall(data.slot, data);
        } else {
            this.showCall(data.slot);
        }
    }
};

// Where a name is known, show it with the number.
DsdMetaPanel.prototype.label = function(id, name) {
    if (typeof(id) === 'undefined') return '';
    return name ? name + ' (' + id + ')' : '' + id;
};

DsdMetaPanel.prototype.showCall = function(index, call) {
    var slot = this.slots[index];
    var notes = [];
    if (call && call.encrypted) notes.push('Encrypted');
    if (call && call.emergency) notes.push('Emergency');
    slot.toggleClass('active', !!call);
    slot.toggleClass('group', !!call && call.type === 'group');
    slot.toggleClass('direct', !!call && call.type === 'direct');
    slot.find('.openwebrx-dsd-source').text(call ? this.label(call.source, call.sourcename) : '');
    slot.find('.openwebrx-dsd-target').text(call ? this.label(call.target, call.targetname) : '');
    slot.find('.openwebrx-dsd-note').text(notes.join(', '));
    this.calls[index] = call;
    this.showHeader();
};

DsdMetaPanel.prototype.showHeader = function() {
    var first = this.calls[0] && this.calls[0].system || this.signal || 'No signal';
    if (this.tuned) first += ' ' + (this.tuned / 1e6).toFixed(5) + ' MHz';
    this.slots[0].find('.openwebrx-dsd-system').text(first);
    this.slots[1].find('.openwebrx-dsd-system').text(this.calls[1] ? 'Slot 2' : '');
};

// A line says that its channel is muted, and so does what mutes it: the loudspeaker at its end.
// What that is called stays the same, and whether it is pressed changes: a name that changes
// together with the state says it twice, the second time the other way round.
MetaPanel.showMuted = function(line, muted) {
    line.toggleClass('muted', muted);
    line.children('.openwebrx-channel-mute')
        .attr('aria-label', 'Mute')
        .attr('aria-pressed', muted ? 'true' : 'false')
        .attr('title', muted ? 'Muted: touch to hear it again' : 'Mute: not heard until this is touched again');
};

// A line for each of several channels that are listened to at once. The server says what is on all
// of them every time something changes, and every few seconds anyway; this shows what it is told.
// `describe` says of a channel what goes into its line: {what: text, signal: bool, active: bool}.
// The lines stay as long as the channels are the same, and are told anew what is on them: a touch
// that began on a line ends on that line.
MetaPanel.showChannels = function(list, channels, describe) {
    var same = channels.map(function(channel) { return channel.frequency; }).join(',');
    if (list.attr('data-channels') !== same) {
        list.empty().attr('data-channels', same);
        channels.forEach(function(channel) {
            list.append($('<div class="openwebrx-channel">'
                + '<span class="openwebrx-channel-name"></span>'
                + '<span class="openwebrx-channel-what"></span>'
                + '<span class="openwebrx-channel-mute" role="button" tabindex="0" aria-pressed="false">' + Zones.SPEAKER + '</span>'
                + '</div>').attr('data-frequency', channel.frequency));
        });
    }
    var lines = list.children();
    channels.forEach(function(channel, index) {
        var is = describe(channel);
        var line = lines.eq(index);
        var frequency = (channel.frequency / 1e6).toFixed(5);
        line.attr('data-zone', channel.id || '');
        line.find('.openwebrx-channel-name').text(channel.name || frequency);
        line.find('.openwebrx-channel-what').text(channel.off ? 'not picked' : is.what || '');
        // all there is to say about it, for whoever asks
        line.attr('title', [channel.name, frequency + ' MHz', channel.mode, channel.zone,
            channel.muted ? 'muted: touch to hear it again' : channel.picked ? 'picked: only what is picked of its zone is heard' : null
        ].filter(Boolean).join(', '));
        line.toggleClass('signal', !!is.signal);
        line.toggleClass('active', !!is.active);
        line.toggleClass('picked', !!channel.picked);
        MetaPanel.showMuted(line, !!channel.muted);
        // not heard because other channels of its zone are picked, or not even run
        line.toggleClass('aside', !!channel.aside || !!channel.off);
        line.toggleClass('held-open', !!channel.open);
    });
    // many of them go side by side, in two columns that are read downwards
    var many = channels.length > 10;
    list.toggleClass('many', many);
    list.css('grid-template-rows', many ? 'repeat(' + Math.ceil(channels.length / 2) + ', auto)' : '');
    if (channels.length > 0) {
        // not show(): that would put back how it was displayed before it had any lines
        list.css('display', '');
    } else {
        list.hide();
    }
};

DsdMetaPanel.prototype.clear = function() {
    MetaPanel.prototype.clear.call(this);
    if (!this.slots) return;
    this.signal = null;
    this.tuned = null;
    this.calls = [];
    this.showCall(0);
    this.showCall(1);
};

// The channels of the zones that are switched on, all listened to at once: which of them somebody is
// on right now, who it is where a decoder can tell, and when each was last heard.
function ChannelsMetaPanel(el) {
    MetaPanel.call(this, el);
    this.modes = ['CHANNELS'];
    this.clear();
}

ChannelsMetaPanel.prototype = new MetaPanel();

// who is called, and by whom
ChannelsMetaPanel.call = function(call) {
    if (call.encrypted) return 'encrypted';
    return (call.targetname || call.target || '?') + ' \u2190 ' + (call.sourcename || call.source || '?');
};

ChannelsMetaPanel.prototype.update = function(data) {
    if (!this.isSupported(data)) return;
    // what the meters of the mixer show comes on its own, several times a second
    if ('meters' in data) {
        Mixer.meters(data);
        return;
    }
    if (!('channels' in data)) return;
    var now = Date.now();
    var describe = function(channel) {
        // a channel with a decoder says who is on it
        var calls = channel.calls || [];
        if (calls.length) {
            return {what: calls.map(ChannelsMetaPanel.call).join(', '), signal: true, active: channel.active};
        }
        if (channel.active) {
            // by how much it stands out of the noise
            return {what: typeof(channel.level) === 'number' ? '+' + channel.level + ' dB' : '', active: true};
        }
        if (typeof(channel.ago) !== 'number') return {signal: !!channel.signal};
        // when it was last heard, by this device's clock
        var heard = new Date(now - channel.ago * 1000);
        return {
            what: heard.toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'}),
            signal: !!channel.signal || channel.ago < 60
        };
    };

    // A section for every zone that is listened to, which folds away like those of the receiver panel.
    // The channels come in the order of the zones.
    var groups = [];
    data.channels.forEach(function(channel) {
        var name = channel.zone || '';
        if (!groups.length || groups[groups.length - 1].name !== name) groups.push({name: name, id: channel.id || '', channels: []});
        groups[groups.length - 1].channels.push(channel);
    });
    var $sections = this.el.find('.openwebrx-zone-sections');
    // The headings stay where they are from one telling to the next, so that a touch that began on
    // one ends on it; only when other zones are listened to is all of it made anew.
    var names = groups.map(function(g) { return g.id + ':' + g.name; }).join('|');
    if ($sections.attr('data-zones') !== names) {
        $sections.empty().attr('data-zones', names);
        groups.forEach(function(group) {
            var $divider = $('<div class="openwebrx-section-divider openwebrx-zone-divider">'
                + '<span class="arrow"></span><span class="name"></span><span class="what"></span><span class="made"></span>'
                + '<span class="openwebrx-zone-all" title="Hear all of this zone again: nothing picked, nothing muted">All</span></div>');
            $divider.attr('data-section', 'zone:' + group.name).attr('data-zone', group.id);
            $divider.find('.name').text(group.name || 'Channels');
            $sections.append($divider, '<div class="openwebrx-section"><div class="openwebrx-channels"></div></div>');
            Zones.fold($divider);
        });
    }
    var $dividers = $sections.children('.openwebrx-zone-divider');
    groups.forEach(function(group, index) {
        var $divider = $dividers.eq(index);
        MetaPanel.showChannels($divider.next().find('.openwebrx-channels'), group.channels, describe);
        // Folded away, a zone still says who is on it, and what the listener has made of it: how many
        // of its channels are picked or muted is what explains that others are not heard. The two
        // stand apart. Who is on it is cut short where there is no room for all of them; how many
        // are muted never is: it is what stands against a mute that has been forgotten.
        var busy = group.channels.filter(function(c) { return c.active; });
        var picked = group.channels.filter(function(c) { return c.picked; }).length;
        var muted = group.channels.filter(function(c) { return c.muted; }).length;
        var made = [];
        if (picked && busy.length) made.push(picked + ' picked');
        if (muted) made.push(muted + ' muted');
        $divider.toggleClass('active', busy.length > 0).find('.what').text(busy.length
            ? busy.map(function(c) { return c.name || (c.frequency / 1e6).toFixed(5); }).join(', ')
            : (picked ? picked + ' of ' : '') + group.channels.length);
        $divider.find('.made').text(made.join(' ' + String.fromCharCode(0xB7) + ' '));
        $divider.find('.openwebrx-zone-all').toggle(picked + muted > 0);
    });
    Mixer.channels(data);
    Zones.heard(data.on);

    var more = data.more || 0;
    this.el.find('.openwebrx-channels-more')
        .text(more ? more + ' more not listened to' : '')
        .attr('title', 'More channels than can be listened to at once. Switch a zone off, or pick the channels that matter.')
        .toggle(more > 0);
};

ChannelsMetaPanel.prototype.clear = function() {
    MetaPanel.prototype.clear.call(this);
    if (this.el) {
        this.el.find('.openwebrx-zone-sections').empty().removeAttr('data-zones');
        this.el.find('.openwebrx-channels-more').hide().empty();
    }
};

MetaPanel.types = {
    channels: ChannelsMetaPanel,
    dsd: DsdMetaPanel,
    dmr: DmrMetaPanel,
    ysf: YsfMetaPanel,
    dstar: DStarMetaPanel,
    nxdn: NxdnMetaPanel,
    m17: M17MetaPanel,
    wfm: RdsMetaPanel,
    bcfm: RdsMetaPanel,
    dab: DabMetaPanel,
    hdr: HdrMetaPanel,
    drm: DrmMetaPanel,
    p25: P25MetaPanel,
    tetra: TetraMetaPanel
};

// The panel that goes with a modulation. All that DSD-FME decodes shares one.
MetaPanel.nameFor = function(modulation) {
    if (modulation === 'zones') return 'channels';
    return /^dsd/.test(modulation || '') ? 'dsd' : modulation;
};

$.fn.metaPanel = function() {
    return this.map(function() {
        var $self = $(this);
        if (!$self.data('metapanel')) {
            var matches = /^openwebrx-panel-metadata-([a-z0-9]+)$/.exec($self.prop('id'));
            var constructor = matches && MetaPanel.types[matches[1]] || MetaPanel;
            $self.data('metapanel', new constructor($self));
        }
        return $self.data('metapanel');
    });
};
