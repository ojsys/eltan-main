/*
 * eProfiles editor: live preview, photo pickers, tag input, collapsible
 * entries, privacy switches and an unsaved-changes guard.
 *
 * Everything here is an enhancement. Without it the form is a plain form that
 * still saves: the file inputs, the specializations text box, the formsets and
 * the radio buttons all post the same fields.
 */
(function () {
    'use strict';

    var form = document.querySelector('[data-ep-form]');
    if (!form) { return; }

    var MAX_BYTES = 5 * 1024 * 1024;
    function $(sel, root) { return (root || document).querySelector(sel); }
    function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

    // --- unsaved changes -------------------------------------------------
    var dirty = false, statuses = $$('[data-ep-status]');
    function markDirty() {
        if (dirty) { return; }
        dirty = true;
        statuses.forEach(function (s) { s.textContent = 'Unsaved changes'; s.classList.add('is-dirty'); });
    }
    form.addEventListener('input', markDirty);
    form.addEventListener('change', markDirty);
    form.addEventListener('submit', function () {
        dirty = false;
        $$('button[type=submit]', form).forEach(function (b) { b.disabled = true; b.lastChild.textContent = ' Saving…'; });
    });
    window.addEventListener('beforeunload', function (event) {
        if (dirty) { event.preventDefault(); event.returnValue = ''; }
    });

    // --- character counters and auto-growing text areas ------------------
    $$('[data-ep-count-for]').forEach(function (counter) {
        var input = document.getElementById(counter.dataset.epCountFor);
        var max = input && parseInt(input.getAttribute('maxlength'), 10);
        if (!max) { return; }
        var always = input.tagName === 'TEXTAREA' || /headline/.test(input.name);
        function update() {
            var n = input.value.length;
            counter.textContent = (always || n > max * 0.8) ? n + ' / ' + max : '';
            counter.classList.toggle('is-near', n > max * 0.9);
        }
        input.addEventListener('input', update);
        update();
    });
    function grow(area) { area.style.height = 'auto'; area.style.height = (area.scrollHeight + 3) + 'px'; }
    $$('textarea', form).forEach(function (area) {
        area.addEventListener('input', function () { grow(area); });
        grow(area);
    });

    // --- live header preview ---------------------------------------------
    function bindPreview(name, read) {
        var input = form.elements[name], out = $('[data-ep-preview="' + name + '"]'), wrap = $('[data-ep-preview-wrap="' + name + '"]');
        if (!input || !out) { return; }
        function update() {
            var text = read ? read(input) : input.value.trim();
            out.textContent = text || out.dataset.epEmpty || '';
            out.classList.toggle('ep-muted', !text);
            if (wrap) { wrap.hidden = !text; }
        }
        input.addEventListener(input.tagName === 'SELECT' ? 'change' : 'input', update);
        update();
    }
    bindPreview('headline');
    bindPreview('institution');
    bindPreview('state', function (select) { return select.value ? select.options[select.selectedIndex].text : ''; });

    // --- photo and cover ---------------------------------------------------
    var avatarWrap = $('[data-ep-avatar]');
    var avatarOriginal = avatarWrap && avatarWrap.querySelector('.pr-avatar').cloneNode(true);
    var cover = $('[data-ep-cover]');
    var coverOriginal = cover && cover.style.backgroundImage;
    var initials = (function () {
        var name = ($('.ep-editor .ep-name') || {}).textContent || '';
        return name.trim().split(/\s+/).map(function (w) { return w.charAt(0); }).join('').slice(0, 2).toUpperCase();
    }());

    function setAvatar(src) {
        var current = avatarWrap.querySelector('.pr-avatar'), next;
        if (src) {
            next = document.createElement('img');
            next.className = 'pr-avatar'; next.alt = 'New profile photo'; next.src = src;
        } else if (src === null) {
            next = document.createElement('span');
            next.className = 'pr-avatar'; next.setAttribute('aria-hidden', 'true'); next.textContent = initials;
        } else {
            next = avatarOriginal.cloneNode(true);
        }
        current.replaceWith(next);
    }

    $$('[data-ep-image]').forEach(function (input) {
        var kind = input.dataset.epImage;
        input.addEventListener('change', function () {
            var file = input.files && input.files[0];
            if (!file) { return; }
            if (file.size > MAX_BYTES) {
                window.alert('That image is larger than 5 MB. Please choose a smaller one.');
                input.value = '';
                return;
            }
            var url = URL.createObjectURL(file);
            var clear = $('[data-ep-clear="' + kind + '"]');
            if (clear && clear.checked) { clear.checked = false; clear.dispatchEvent(new Event('change')); }
            if (kind === 'photo') { setAvatar(url); }
            else { cover.style.backgroundImage = 'url("' + url + '")'; }
        });
    });

    $$('[data-ep-clear]').forEach(function (box) {
        var kind = box.dataset.epClear, label = $('[data-ep-clear-label="' + kind + '"]');
        var text = label && (label.querySelector('span:last-child') || label);
        var original = text && text.textContent;
        box.addEventListener('change', function () {
            var file = $('[data-ep-image="' + kind + '"]');
            if (box.checked && file) { file.value = ''; }
            if (kind === 'photo') { setAvatar(box.checked ? null : undefined); }
            else { cover.style.backgroundImage = box.checked ? 'none' : coverOriginal; }
            if (text) { text.textContent = box.checked ? 'Undo remove' : original; }
        });
    });

    // --- level pills (for browsers without :has) ------------------------
    $$('.ep-pill input').forEach(function (box) {
        var pill = box.closest('.ep-pill');
        function sync() { pill.classList.toggle('is-on', box.checked); }
        box.addEventListener('change', sync); sync();
    });

    // --- specializations as tags -----------------------------------------
    var tagField = $('[data-ep-tagfield]');
    if (tagField) {
        var source = tagField.querySelector('input[name="specializations"]');
        var box = document.createElement('div');
        var entry = document.createElement('input');
        var suggest = $('[data-ep-suggest]', tagField);
        var max = parseInt(source.getAttribute('maxlength'), 10) || 300;
        box.className = 'ep-tags';
        entry.type = 'text';
        entry.id = source.id;
        entry.placeholder = 'Type and press Enter';
        entry.setAttribute('aria-describedby', 'ep-tag-help');
        source.id = source.id + '-value';
        source.type = 'hidden';
        source.after(box);
        var hint = $('[data-ep-tag-hint]', tagField);
        if (hint) { hint.id = 'ep-tag-help'; hint.textContent = 'Press Enter or comma after each one. Up to 10.'; }

        var tags = source.value.split(',').map(function (t) { return t.trim(); }).filter(Boolean);

        function has(tag) { return tags.some(function (t) { return t.toLowerCase() === tag.toLowerCase(); }); }
        function write() {
            source.value = tags.join(', ');
            box.querySelectorAll('.ep-tag').forEach(function (n) { n.remove(); });
            tags.forEach(function (tag, index) {
                var chip = document.createElement('span');
                chip.className = 'ep-tag';
                chip.textContent = tag;
                var remove = document.createElement('button');
                remove.type = 'button';
                remove.setAttribute('aria-label', 'Remove ' + tag);
                remove.innerHTML = '<span class="material-icons" aria-hidden="true">close</span>';
                remove.addEventListener('click', function () { tags.splice(index, 1); write(); markDirty(); entry.focus(); });
                chip.appendChild(remove);
                box.insertBefore(chip, entry);
            });
            entry.placeholder = tags.length ? 'Add another' : 'Type and press Enter';
            entry.disabled = tags.length >= 10;
            if (suggest) {
                suggest.querySelectorAll('button').forEach(function (b) { b.hidden = has(b.dataset.tag); });
                suggest.hidden = !suggest.querySelector('button:not([hidden])') || tags.length >= 10;
            }
        }
        function add(raw) {
            raw.split(',').forEach(function (part) {
                var tag = part.trim().replace(/\s+/g, ' ');
                if (!tag || has(tag) || tags.length >= 10) { return; }
                if ((tags.concat(tag)).join(', ').length > max) { return; }
                tags.push(tag);
            });
            write(); markDirty();
        }
        box.appendChild(entry);
        box.addEventListener('click', function (e) { if (e.target === box) { entry.focus(); } });
        entry.addEventListener('keydown', function (e) {
            if (e.key === 'Enter' || e.key === ',') {
                e.preventDefault();
                if (entry.value.trim()) { add(entry.value); entry.value = ''; }
            } else if (e.key === 'Backspace' && !entry.value && tags.length) {
                tags.pop(); write(); markDirty();
            }
        });
        entry.addEventListener('blur', function () { if (entry.value.trim()) { add(entry.value); entry.value = ''; } });
        // Typed text not yet turned into a tag still counts when saving.
        form.addEventListener('submit', function () { if (entry.value.trim()) { add(entry.value); } entry.disabled = true; });

        if (suggest && window.EP_SUGGESTIONS) {
            window.EP_SUGGESTIONS.forEach(function (tag) {
                var b = document.createElement('button');
                b.type = 'button'; b.dataset.tag = tag;
                b.innerHTML = '<span class="material-icons" aria-hidden="true">add</span>';
                b.appendChild(document.createTextNode(tag));
                b.addEventListener('click', function () { add(tag); entry.focus(); });
                suggest.appendChild(b);
            });
        }
        write();
    }

    // --- experience and qualification entries -----------------------------
    function wireEntry(entry) {
        var title = entry.querySelector('input[name$="-title"]');
        var org = entry.querySelector('input[name$="-organization"]');
        var start = entry.querySelector('input[name$="-start_year"]');
        var end = entry.querySelector('input[name$="-end_year"]');
        var sumTitle = entry.querySelector('[data-ep-sum-title]');
        var sumSub = entry.querySelector('[data-ep-sum-sub]');
        var current = entry.querySelector('[data-ep-current] input');
        var removeBox = entry.querySelector('input[name$="-DELETE"]');
        var removeLabel = entry.querySelector('[data-ep-remove-label]');
        var isNew = entry.classList.contains('is-new');

        function summary() {
            var t = title && title.value.trim();
            if (sumTitle) { sumTitle.textContent = t || sumTitle.dataset.epEmpty; }
            var bits = [];
            if (org && org.value.trim()) { bits.push(org.value.trim()); }
            var years = '';
            if (start && start.value) { years = start.value + ' – '; }
            if (end && end.value) { years += end.value; } else if (current && current.checked && years) { years += 'present'; }
            if (years) { bits.push(years); }
            if (sumSub) { sumSub.textContent = bits.join(' · '); }
            if (isNew && t) { entry.classList.remove('is-new'); refreshAddButtons(); }
        }
        [title, org, start, end].forEach(function (input) { if (input) { input.addEventListener('input', summary); } });

        if (current && end) {
            var sync = function () {
                if (current.checked) { end.dataset.kept = end.value; end.value = ''; }
                else if (!end.value && end.dataset.kept) { end.value = end.dataset.kept; }
                end.disabled = current.checked;
                end.closest('.ep-field').style.opacity = current.checked ? '.5' : '';
                summary();
            };
            current.addEventListener('change', sync);
            if (current.checked) { end.disabled = true; end.closest('.ep-field').style.opacity = '.5'; }
            // A disabled input is not posted, which is exactly "no end year".
        }
        if (removeBox) {
            var original = removeLabel && removeLabel.textContent;
            removeBox.addEventListener('change', function () {
                entry.classList.toggle('is-removed', removeBox.checked);
                if (removeLabel) { removeLabel.textContent = removeBox.checked ? 'Undo remove' : original; }
                if (removeBox.checked) { entry.open = false; }
            });
        }
        entry.addEventListener('toggle', function () {
            if (entry.open && title && !title.value) { title.focus(); }
            refreshAddButtons();
        });
    }

    function refreshAddButtons() {
        $$('[data-ep-add]').forEach(function (button) {
            var list = $('[data-ep-formset="' + button.dataset.epAdd + '"]');
            var blank = list.querySelector('.ep-entry.is-new:not([open])');
            var total = form.elements[button.dataset.epAdd + '-TOTAL_FORMS'];
            var maxForms = form.elements[button.dataset.epAdd + '-MAX_NUM_FORMS'];
            var full = total && maxForms && parseInt(total.value, 10) >= parseInt(maxForms.value, 10);
            // Offer "Add another" only once the closed "Add" row is used.
            button.hidden = Boolean(blank) || full;
        });
    }

    $$('[data-ep-entry]').forEach(wireEntry);
    $$('[data-ep-add]').forEach(function (button) {
        var prefix = button.dataset.epAdd;
        var template = $('[data-ep-template="' + prefix + '"]');
        var list = $('[data-ep-formset="' + prefix + '"]');
        button.addEventListener('click', function () {
            var total = form.elements[prefix + '-TOTAL_FORMS'];
            var index = parseInt(total.value, 10);
            var holder = document.createElement('div');
            holder.innerHTML = template.innerHTML.replace(/__prefix__/g, index);
            var entry = holder.querySelector('[data-ep-entry]');
            list.appendChild(entry);
            total.value = index + 1;
            wireEntry(entry);
            entry.open = true;
            markDirty();
            refreshAddButtons();
        });
    });
    refreshAddButtons();

    // --- privacy switches ---------------------------------------------------
    var chipIcons = { public: 'public', members: 'groups', private: 'lock' };
    function syncSeg(seg) {
        var checked = seg.querySelector('input:checked');
        seg.querySelectorAll('label').forEach(function (l) { l.classList.toggle('is-on', l.contains(checked)); });
        var chip = checked && $('[data-ep-vis-chip="' + seg.dataset.epVis + '"]');
        if (chip) {
            chip.lastChild.textContent = checked.dataset.label;
            chip.querySelector('.material-icons').textContent = chipIcons[checked.value] || 'lock';
        }
    }
    $$('[data-ep-vis]').forEach(function (seg) {
        seg.addEventListener('change', function () { syncSeg(seg); });
        syncSeg(seg);
    });
    var quick = $('[data-ep-quick]');
    if (quick) {
        quick.hidden = false;
        quick.addEventListener('click', function (e) {
            var value = e.target.dataset && e.target.dataset.epSetAll;
            if (!value) { return; }
            $$('[data-ep-vis]').forEach(function (seg) {
                if (/^(email|phone)_/.test(seg.dataset.epVis)) { return; }
                var radio = seg.querySelector('input[value="' + value + '"]');
                if (radio) { radio.checked = true; syncSeg(seg); }
            });
            markDirty();
        });
    }

    // --- section nav follows the scroll -------------------------------------
    var nav = $('[data-ep-nav]');
    if (nav && 'IntersectionObserver' in window) {
        var links = {};
        nav.querySelectorAll('a[href^="#"]').forEach(function (a) { links[a.getAttribute('href').slice(1)] = a; });
        var observer = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (!entry.isIntersecting) { return; }
                Object.keys(links).forEach(function (id) {
                    var on = id === entry.target.id;
                    links[id].classList.toggle('is-active', on);
                    if (on && links[id].scrollIntoView && window.matchMedia('(max-width: 960px)').matches) {
                        nav.scrollTo({ left: links[id].offsetLeft - 16, behavior: 'smooth' });
                    }
                });
            });
        }, { rootMargin: '-160px 0px -55% 0px' });
        Object.keys(links).forEach(function (id) { var el = document.getElementById(id); if (el) { observer.observe(el); } });
    }

    // Open the first section with an error.
    var firstError = $('.ep-field.has-error, .ep-entry-flag');
    if (firstError) {
        var details = firstError.closest('details');
        if (details) { details.open = true; }
        firstError.scrollIntoView({ block: 'center' });
    }
}());
