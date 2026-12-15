// Checks, in a real page, the tags of the bookmarks (owrx/tags.py, UI.js, BookmarkBar.js, Phone.js):
// that every tag of the band is offered with how many bookmarks it has, that a bookmark is drawn
// while any of its tags is drawn, that what is switched off is said with a count and is struck
// through rather than dimmed, that there is a way back to all of them, and that a browser keeps
// what was chosen. Runs on either layout: the page of a desk has checkboxes on its Display section,
// the layout for phones a chip for each tag over its list of bookmarks.
//
//     node devtools/screenshot.js "http://receiver:8073/?layout=mobile" out.jpg --width 390 \
//         --height 820 --scale 2 --mobile --wait 10000 --eval-file devtools/tags_check.js
//     node devtools/screenshot.js "http://receiver:8073/" out.jpg --wait 11000 \
//         --eval-file devtools/tags_check.js
//
// It changes nothing for anybody else: no profile, no gain, no band. The bookmarks it works with
// are made up, in the band the receiver is on, and are told to the page the way the receiver tells
// it bookmarks; the receiver's own are put back afterwards, and so is what this browser had
// switched off.
(async function() {
    var results = [];
    var check = function(what, ok, detail) {
        results.push((ok ? 'ok    ' : 'FAIL  ') + what + (ok || detail === undefined ? '' : '  -> ' + JSON.stringify(detail)));
    };
    var sleep = function(ms) { return new Promise(function(r) { setTimeout(r, ms); }); };

    if (typeof(UI) === 'undefined' || typeof(UI.bookmarkShown) !== 'function') {
        return ['FAIL  this receiver has no tags on bookmarks'];
    }
    var phone = typeof(Phone) !== 'undefined' && Phone.active;
    results.push('      the layout of ' + (phone ? 'a phone' : 'a desk'));

    // what the receiver has said, to be said again at the end
    var kept = (bookmarks.bookmarks['server'] || []).slice();
    var keptOff = UI.tagsOff.slice();

    // Four bookmarks in the band the receiver is on, in two sets, one of them in both: that is
    // what tells the rule "drawn while any of its tags is drawn" from "drawn while all of them are".
    var at = function(share) { return Math.round(center_freq - bandwidth / 2 + bandwidth * share); };
    var made = [
        {name: 'Check one', frequency: at(0.2), modulation: 'nfm', description: '', tags: ['Alpha']},
        {name: 'Check two', frequency: at(0.4), modulation: 'nfm', description: '', tags: ['Alpha']},
        {name: 'Check three', frequency: at(0.6), modulation: 'nfm', description: '', tags: ['Beta']},
        {name: 'Check both', frequency: at(0.8), modulation: 'nfm', description: '', tags: ['Alpha', 'Beta']}
    ];
    var say = function(list) {
        bookmarks.replace_bookmarks(JSON.parse(JSON.stringify(list)), 'server');
    };

    // what the page draws of them: the flags over the scale, by name
    var drawn = function() {
        return Array.prototype.map.call(
            document.querySelectorAll('#openwebrx-bookmarks-container .bookmark .bookmark-content'),
            function(el) { return el.textContent; }
        ).filter(function(name) { return name.indexOf('Check ') === 0; });
    };
    // the tags the page offers, with how many bookmarks each has and whether it is on
    var offered = function() {
        if (phone) {
            return Array.prototype.map.call(document.querySelectorAll('.ph-bm-tags .ph-bm-tag'), function(el) {
                return {said: el.textContent, on: !el.classList.contains('off')};
            });
        }
        return Array.prototype.map.call(document.querySelectorAll('#openwebrx-bookmark-tags input'), function(el) {
            return {said: el.parentNode.textContent.trim(), on: el.checked};
        });
    };
    var switchOff = function(tag) {
        if (phone) $('.ph-bm-tags .ph-bm-tag').filter(function() {
            return this.getAttribute('data-tag') === tag;
        }).click();
        else UI.toggleTag(tag, false);
    };
    // What the page says about how many of the band's bookmarks are not drawn. On a phone that
    // stands in the list of the bookmarks, which is one page away, and on the button that opens
    // it, which is read where the channels are; on the page of a desk next to the switches.
    var hiddenSaid = function() {
        var el = document.querySelector(phone ? '.ph-bm-hidden' : '.openwebrx-tags-hidden');
        if (!phone) return el && el.offsetParent !== null ? el.textContent.trim() : '';
        return el ? el.textContent.trim() : '';
    };
    var hiddenOnTheButton = function() {
        var el = document.querySelector('.ph-seg [data-list=bookmarks] .ph-seg-count');
        return el ? el.textContent.trim() : '';
    };

    UI.setTagsOff([]);
    say(made);
    await sleep(100);

    if (!phone) {
        // the switches are a step away, so that a band of many services does not push what is
        // under them off the screen; what is switched off is said on the line that opens them
        check('the switches are not open to begin with',
            !UI.tagListOpen && !$('#openwebrx-bookmark-tags').is(':visible'));
        check('the line that opens them is there', $('.openwebrx-bookmark-tags-line').is(':visible'));
        UI.toggleTagList(true);
        await sleep(50);
        check('one click opens them', $('#openwebrx-bookmark-tags').is(':visible'));
    }

    check('every tag of the band is offered, with how many bookmarks it has',
        JSON.stringify(offered()) === JSON.stringify([{said: 'Alpha 3', on: true}, {said: 'Beta 2', on: true}]) ||
        JSON.stringify(offered()) === JSON.stringify([{said: 'Alpha (3)', on: true}, {said: 'Beta (2)', on: true}]),
        offered());
    check('all of them are drawn', drawn().length === 4, drawn());
    check('nothing says that anything is hidden', hiddenSaid() === '', hiddenSaid());

    switchOff('Alpha');
    await sleep(100);
    check('a tag switched off takes its bookmarks off the band',
        drawn().indexOf('Check one') < 0 && drawn().indexOf('Check two') < 0, drawn());
    check('one that is in another tag that is on stays: drawn while any of its tags is drawn',
        drawn().indexOf('Check both') >= 0 && drawn().indexOf('Check three') >= 0, drawn());
    check('how many of the band are not drawn is said', hiddenSaid() === '2 hidden', hiddenSaid());
    if (phone) check('and on the button that opens the list, which is read from outside it',
        hiddenOnTheButton() === '2 off', hiddenOnTheButton());
    check('and the tag says that it is off', offered()[0] && !offered()[0].on, offered());

    if (phone) {
        var chip = document.querySelector('.ph-bm-tags .ph-bm-tag.off');
        var style = chip && window.getComputedStyle(chip);
        check('what is switched off is struck through',
            !!style && style.textDecorationLine.indexOf('line-through') >= 0, style && style.textDecorationLine);
        // dimmed reads as something that cannot be touched, and this is what gets the bookmarks back
        check('and is not dimmed', !!style && parseFloat(style.opacity) === 1, style && style.opacity);
        var rows = Array.prototype.map.call(document.querySelectorAll('.ph-bm-list .ph-bm'), function(el) {
            return el.textContent;
        }).filter(function(t) { return t.indexOf('Check ') >= 0; });
        check('the list beside the scale shows the same two', rows.length === 2, rows);
    }

    switchOff('Beta');
    await sleep(100);
    check('with every tag off, nothing of the band is drawn', drawn().length === 0, drawn());
    check('and it says how many that is', hiddenSaid() === '4 hidden', hiddenSaid());
    check('this browser keeps what is switched off',
        (localStorage.getItem('ui_bm_tags_off') || '').indexOf('Alpha') > 0,
        localStorage.getItem('ui_bm_tags_off'));

    if (phone) $('.ph-bm-all').click(); else $('.openwebrx-tags-all').click();
    await sleep(100);
    check('one touch brings all of them back', drawn().length === 4 && UI.tagsOff.length === 0, drawn());
    check('and nothing is said about anything being hidden',
        hiddenSaid() === '' && (!phone || hiddenOnTheButton() === ''), [hiddenSaid(), hiddenOnTheButton()]);

    // Where everything in the band is one thing there is nothing to choose.
    say([made[0]]);
    await sleep(100);
    check('a band whose bookmarks are all one tag offers nothing to switch', offered().length === 0, offered());

    if (!phone) UI.toggleTagList(false);
    // as it was: the receiver's own bookmarks, and what this browser had switched off
    say(kept);
    UI.setTagsOff(keptOff);
    await sleep(100);
    check('the receiver\'s own bookmarks are back', drawn().length === 0 &&
        (bookmarks.bookmarks['server'] || []).length === kept.length, (bookmarks.bookmarks['server'] || []).length);
    if (phone) check('nothing the page wrote to its console went wrong since', Phone.problems.length === 0, Phone.problems);
    return results;
})()
