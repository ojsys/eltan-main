/*
 * eProfiles feed: composer, reactions, comments, "see more", sharing and
 * "Show more posts".
 *
 * Every control is a working link or form without this script; it only
 * replaces page reloads with in-place updates. Handlers are delegated from the
 * document so posts appended by "Show more" work without re-binding.
 */
(function () {
    'use strict';

    var MAX_IMAGE = 5 * 1024 * 1024;
    var csrf = (document.querySelector('[name=csrfmiddlewaretoken]') || {}).value;

    function toast(text) {
        var el = document.querySelector('.fp-toast');
        if (!el) { el = document.createElement('div'); el.className = 'fp-toast'; el.setAttribute('role', 'status'); document.body.appendChild(el); }
        el.textContent = text;
        el.classList.add('is-on');
        clearTimeout(el._t);
        el._t = setTimeout(function () { el.classList.remove('is-on'); }, 2600);
    }

    function postForm(form, extra) {
        var body = new FormData(form);
        if (extra) { Object.keys(extra).forEach(function (k) { body.set(k, extra[k]); }); }
        return fetch(form.action, {
            method: 'POST', body: body, credentials: 'same-origin',
            headers: { 'Accept': 'application/json', 'X-CSRFToken': csrf || body.get('csrfmiddlewaretoken') }
        }).then(function (r) {
            return r.json().then(function (data) { if (!r.ok) { throw new Error(data.error || 'Something went wrong.'); } return data; });
        });
    }

    function grow(area, max) {
        area.style.height = 'auto';
        area.style.height = Math.min(area.scrollHeight + 2, max || 400) + 'px';
    }

    // --- "see more" on long posts ---------------------------------------
    function clamp(root) {
        (root || document).querySelectorAll('[data-fp-text]:not([data-fp-checked])').forEach(function (text) {
            text.setAttribute('data-fp-checked', '');
            if (document.body.classList.contains('fp-single-page')) { return; }
            text.classList.add('is-clamped');
            if (text.scrollHeight <= text.clientHeight + 4) { text.classList.remove('is-clamped'); return; }
            var more = document.createElement('button');
            more.type = 'button'; more.className = 'fp-see-more'; more.textContent = '…see more';
            more.addEventListener('click', function () { text.classList.remove('is-clamped'); more.remove(); });
            text.after(more);
        });
    }
    if (document.querySelector('.fp-single')) { document.body.classList.add('fp-single-page'); }
    clamp();

    // --- composer ---------------------------------------------------------------
    var composer = document.querySelector('[data-fp-composer]');
    if (composer) {
        var compose = composer.querySelector('[data-fp-compose]');
        var area = compose.querySelector('textarea');
        var count = compose.querySelector('[data-fp-count]');
        var image = compose.querySelector('[data-fp-image]');
        var preview = compose.querySelector('[data-fp-image-preview]');
        var linkRow = compose.querySelector('[data-fp-link-row]');
        composer.addEventListener('toggle', function () { if (composer.open) { area.focus(); grow(area); } });
        area.addEventListener('input', function () {
            grow(area);
            var n = area.value.length;
            count.textContent = n > 1600 ? (2000 - n) + ' left' : '';
        });
        image.addEventListener('change', function () {
            var file = image.files && image.files[0];
            if (!file) { preview.hidden = true; return; }
            if (file.size > MAX_IMAGE) { toast('That image is larger than 5 MB.'); image.value = ''; return; }
            preview.querySelector('img').src = URL.createObjectURL(file);
            preview.hidden = false;
        });
        compose.querySelector('[data-fp-image-clear]').addEventListener('click', function () {
            image.value = ''; preview.hidden = true; area.focus();
        });
        compose.querySelector('[data-fp-link-toggle]').addEventListener('click', function () {
            linkRow.hidden = !linkRow.hidden;
            if (!linkRow.hidden) { linkRow.querySelector('input').focus(); }
        });
        compose.addEventListener('submit', function (e) {
            if (!area.value.trim()) { e.preventDefault(); area.focus(); toast('Write something to post.'); return; }
            compose.querySelector('button[type=submit]').disabled = true;
        });
    }

    // --- reactions ------------------------------------------------------------
    var ICON = { like: 'thumb_up', celebrate: 'celebration', insightful: 'lightbulb', support: 'volunteer_activism' };
    function applyReaction(post, data) {
        var main = post.querySelector('[data-fp-react-main]');
        main.className = 'fp-action fp-react-main' + (data.mine ? ' is-on fp-on-' + data.mine : '');
        main.value = data.mine || 'like';
        main.setAttribute('aria-pressed', data.mine ? 'true' : 'false');
        main.querySelector('[data-fp-react-icon]').textContent = data.icon;
        main.querySelector('[data-fp-react-label]').textContent = data.label;
        var tally = post.querySelector('[data-fp-tally]');
        tally.hidden = !data.total;
        post.querySelector('[data-fp-tally-count]').textContent = data.total;
        var icons = post.querySelector('[data-fp-tally-icons]');
        icons.innerHTML = '';
        data.kinds.forEach(function (icon) {
            var kind = Object.keys(ICON).filter(function (k) { return ICON[k] === icon; })[0];
            var span = document.createElement('span');
            span.className = 'fp-r fp-r-' + kind;
            span.innerHTML = '<span class="material-icons" aria-hidden="true">' + icon + '</span>';
            icons.appendChild(span);
        });
        syncSocial(post);
    }
    function syncSocial(post) {
        var social = post.querySelector('[data-fp-social]');
        social.hidden = post.querySelector('[data-fp-tally]').hidden && post.querySelector('[data-fp-comment-count]').hidden;
    }

    document.addEventListener('submit', function (e) {
        var form = e.target;
        if (form.matches('[data-fp-react]')) {
            e.preventDefault();
            var submitter = e.submitter || form.querySelector('[data-fp-react-main]');
            var post = form.closest('[data-fp-post]');
            form.classList.remove('is-open');
            if (document.activeElement) { document.activeElement.blur(); }
            postForm(form, { kind: submitter.value }).then(function (data) { applyReaction(post, data); })
                .catch(function (err) { toast(err.message); });
        } else if (form.matches('[data-fp-reply]')) {
            e.preventDefault();
            var box = form.querySelector('textarea');
            if (!box.value.trim()) { box.focus(); return; }
            var send = form.querySelector('.fp-reply-send');
            var holder = form.closest('[data-fp-post]');
            var error = holder.querySelector('[data-fp-reply-error]');
            send.disabled = true;
            postForm(form).then(function (data) {
                var thread = holder.querySelector('[data-fp-thread]');
                thread.insertAdjacentHTML('beforeend', data.html);
                box.value = ''; grow(box, 180);
                var counter = holder.querySelector('[data-fp-comment-count]');
                counter.textContent = data.total + ' comment' + (data.total === 1 ? '' : 's');
                counter.hidden = false;
                syncSocial(holder);
                if (error) { error.hidden = true; }
            }).catch(function (err) {
                if (error) { error.textContent = err.message; error.hidden = false; } else { toast(err.message); }
            }).then(function () { send.disabled = !box.value.trim(); });
        }
    });

    // Touch: a long press on the reaction button opens the picker instead of liking.
    var pressTimer = null, longPressed = false;
    document.addEventListener('touchstart', function (e) {
        var main = e.target.closest && e.target.closest('[data-fp-react-main]');
        if (!main) { return; }
        longPressed = false;
        pressTimer = setTimeout(function () { longPressed = true; main.closest('[data-fp-react]').classList.add('is-open'); }, 450);
    }, { passive: true });
    ['touchend', 'touchmove', 'touchcancel'].forEach(function (name) {
        document.addEventListener(name, function () { clearTimeout(pressTimer); }, { passive: true });
    });
    document.addEventListener('click', function (e) {
        var main = e.target.closest('[data-fp-react-main]');
        if (main && longPressed) { e.preventDefault(); longPressed = false; return; }
        document.querySelectorAll('[data-fp-react].is-open').forEach(function (f) { if (!f.contains(e.target)) { f.classList.remove('is-open'); } });
        document.querySelectorAll('.fp-menu[open]').forEach(function (m) { if (!m.contains(e.target)) { m.open = false; } });

        var focus = e.target.closest('[data-fp-comment-focus]');
        if (focus) {
            var reply = focus.closest('[data-fp-post]').querySelector('[data-fp-reply] textarea');
            if (reply) { e.preventDefault(); reply.focus(); reply.scrollIntoView({ block: 'center', behavior: 'smooth' }); }
        }

        var share = e.target.closest('[data-fp-share]');
        if (share) {
            var url = share.dataset.fpShare;
            if (navigator.share) {
                navigator.share({ title: share.dataset.fpShareTitle, url: url }).catch(function () {});
            } else if (navigator.clipboard) {
                navigator.clipboard.writeText(url).then(function () { toast('Link to the post copied.'); });
            }
        }
        var copy = e.target.closest('[data-fp-copy]');
        if (copy && navigator.clipboard) {
            navigator.clipboard.writeText(copy.dataset.fpCopy).then(function () { toast('Link to the post copied.'); });
            copy.closest('.fp-menu').open = false;
        }

        var more = e.target.closest('[data-fp-more-link]');
        if (more && window.fetch) {
            e.preventDefault();
            var block = more.closest('[data-fp-more]');
            more.textContent = 'Loading…';
            fetch(more.dataset.fpMoreLink, { credentials: 'same-origin' }).then(function (r) { return r.text(); }).then(function (html) {
                var holder = document.createElement('div');
                holder.innerHTML = html;
                var list = block.parentNode;
                block.remove();
                while (holder.firstChild) { list.appendChild(holder.firstChild); }
                clamp(list);
            }).catch(function () { window.location = more.href; });
        }
    });

    // Comment boxes grow, and the send button wakes up when there is text.
    document.addEventListener('input', function (e) {
        if (!e.target.matches('[data-fp-reply] textarea')) { return; }
        grow(e.target, 180);
        e.target.form.querySelector('.fp-reply-send').disabled = !e.target.value.trim();
    });
    document.querySelectorAll('[data-fp-reply] .fp-reply-send').forEach(function (b) { b.disabled = true; });
    document.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && e.target.matches('[data-fp-reply] textarea, [data-fp-compose] textarea')) {
            e.preventDefault();
            e.target.form.requestSubmit();
        }
        if (e.key === 'Escape') {
            document.querySelectorAll('[data-fp-react].is-open').forEach(function (f) { f.classList.remove('is-open'); });
            document.querySelectorAll('.fp-menu[open]').forEach(function (m) { m.open = false; });
        }
    });

    // Arriving at a post's #comments link focuses its comment box.
    if (location.hash === '#comments') {
        var first = document.querySelector('[data-fp-reply] textarea');
        if (first) { setTimeout(function () { first.focus(); }, 300); }
    }
}());
