/*
 * ELTAN gallery viewer (PRD 2027, GA-3, GA-8, GA-9).
 *
 * Every thumbnail is a plain link to the full image, so the album works with
 * no JavaScript at all. This script turns those links into a full-screen
 * viewer: swipe on touch screens, arrow keys and buttons on desktop, Esc, the
 * backdrop or a downward swipe to close, a counter and the caption, and a
 * #photo-<id> address so a single photo can be linked to directly.
 */
(function () {
    'use strict';

    var items = Array.prototype.slice.call(document.querySelectorAll('[data-gallery-item]'));
    var box = document.getElementById('ga-lightbox');
    if (!items.length || !box) { return; }

    var stage = box.querySelector('.ga-lb-stage');
    var img = box.querySelector('.ga-lb-image');
    var caption = box.querySelector('.ga-lb-caption');
    var counter = box.querySelector('.ga-lb-counter');
    var download = box.querySelector('.ga-lb-download');
    var shareButton = box.querySelector('.ga-lb-share');
    var status = box.querySelector('.ga-lb-status');
    var closeButton = box.querySelector('.ga-lb-close');
    var prevButton = box.querySelector('.ga-lb-prev');
    var nextButton = box.querySelector('.ga-lb-next');

    var current = -1;
    var opener = null;
    var preloaded = {};

    function data(i) {
        var el = items[i];
        return {
            id: el.dataset.id,
            full: el.getAttribute('href'),
            caption: el.dataset.caption || '',
            alt: (el.querySelector('img') || {}).alt || ''
        };
    }

    function preload(i) {
        if (i < 0 || i >= items.length || preloaded[i]) { return; }
        preloaded[i] = new Image();
        preloaded[i].src = data(i).full;
    }

    function show(i) {
        current = (i + items.length) % items.length;
        var d = data(current);
        box.classList.add('is-loading');
        img.onload = function () { box.classList.remove('is-loading'); };
        img.onerror = function () { box.classList.remove('is-loading'); status.textContent = 'This photo could not be loaded.'; };
        status.textContent = '';
        img.src = d.full;
        img.alt = d.alt;
        caption.textContent = d.caption;
        caption.hidden = !d.caption;
        counter.textContent = (current + 1) + ' / ' + items.length;
        download.href = d.full;
        var single = items.length < 2;
        prevButton.hidden = single;
        nextButton.hidden = single;
        preload(current + 1);
        preload(current - 1);
        if (history.replaceState) {
            history.replaceState(null, '', '#photo-' + d.id);
        }
    }

    function open(i) {
        opener = document.activeElement;
        box.hidden = false;
        document.documentElement.classList.add('ga-lb-open');
        show(i);
        closeButton.focus();
    }

    function close() {
        if (box.hidden) { return; }
        box.hidden = true;
        document.documentElement.classList.remove('ga-lb-open');
        img.removeAttribute('src');
        stage.style.transform = '';
        if (history.replaceState) {
            history.replaceState(null, '', location.pathname + location.search);
        }
        if (opener && opener.focus) { opener.focus(); }
    }

    items.forEach(function (el, i) {
        el.addEventListener('click', function (event) {
            if (event.metaKey || event.ctrlKey || event.shiftKey || event.button === 1) { return; }
            event.preventDefault();
            open(i);
        });
    });

    closeButton.addEventListener('click', close);
    prevButton.addEventListener('click', function () { show(current - 1); });
    nextButton.addEventListener('click', function () { show(current + 1); });

    // The backdrop closes; the photo and the controls do not.
    box.addEventListener('click', function (event) {
        if (event.target === box || event.target === stage) { close(); }
    });

    document.addEventListener('keydown', function (event) {
        if (box.hidden) { return; }
        if (event.key === 'Escape') { event.preventDefault(); close(); }
        else if (event.key === 'ArrowRight') { event.preventDefault(); show(current + 1); }
        else if (event.key === 'ArrowLeft') { event.preventDefault(); show(current - 1); }
        else if (event.key === 'Tab') { trapFocus(event); }
    });

    function trapFocus(event) {
        var focusable = Array.prototype.filter.call(
            box.querySelectorAll('button, a[href]'), function (el) { return !el.hidden && el.offsetParent !== null; }
        );
        if (!focusable.length) { return; }
        var first = focusable[0], last = focusable[focusable.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }

    // Touch: follow the finger, then decide. Sideways changes photo, down closes.
    var startX = 0, startY = 0, dx = 0, dy = 0, tracking = false;
    stage.addEventListener('touchstart', function (event) {
        if (event.touches.length !== 1) { tracking = false; return; }
        tracking = true;
        startX = event.touches[0].clientX;
        startY = event.touches[0].clientY;
        dx = dy = 0;
        stage.style.transition = 'none';
    }, { passive: true });

    stage.addEventListener('touchmove', function (event) {
        if (!tracking) { return; }
        dx = event.touches[0].clientX - startX;
        dy = event.touches[0].clientY - startY;
        if (Math.abs(dx) > Math.abs(dy)) {
            stage.style.transform = 'translateX(' + dx + 'px)';
        } else if (dy > 0) {
            stage.style.transform = 'translateY(' + dy + 'px)';
            box.style.backgroundColor = 'rgba(0,0,0,' + Math.max(0.35, 0.94 - dy / 600) + ')';
        }
    }, { passive: true });

    stage.addEventListener('touchend', function () {
        if (!tracking) { return; }
        tracking = false;
        stage.style.transition = '';
        stage.style.transform = '';
        box.style.backgroundColor = '';
        if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy)) {
            show(dx < 0 ? current + 1 : current - 1);
        } else if (dy > 90 && dy > Math.abs(dx)) {
            close();
        }
    });

    if (shareButton) {
        shareButton.addEventListener('click', function () {
            var url = location.origin + location.pathname + '#photo-' + data(current).id;
            if (navigator.share) {
                navigator.share({ title: document.title, url: url }).catch(function () {});
            } else if (navigator.clipboard) {
                navigator.clipboard.writeText(url).then(function () { status.textContent = 'Link to this photo copied.'; });
            }
        });
    }

    // A link to one photo opens the viewer on it (GA-8).
    function openFromHash() {
        var match = /^#photo-(\d+)$/.exec(location.hash);
        if (!match) { return; }
        for (var i = 0; i < items.length; i++) {
            if (items[i].dataset.id === match[1]) { open(i); return; }
        }
    }
    openFromHash();
    window.addEventListener('hashchange', function () { if (box.hidden) { openFromHash(); } });
}());
