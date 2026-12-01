/*
 * Album manage page: bulk upload with progress, and drag-to-reorder (GA-4, GA-5).
 *
 * Without JavaScript the upload form posts every file at once, and captions,
 * the cover and deletions still save; only reordering needs the script.
 * With it, photos go up one per request — a hall full of phone photos would
 * otherwise be one enormous request that times out on a slow connection — and
 * the page reloads when they are all in.
 */
(function () {
    'use strict';

    // --- upload ------------------------------------------------------------
    var form = document.getElementById('ga-upload');
    if (form && window.fetch && window.FormData) {
        var input = form.querySelector('input[type=file]');
        var progress = document.getElementById('ga-upload-progress');
        var drop = document.getElementById('ga-drop');
        var token = form.querySelector('[name=csrfmiddlewaretoken]').value;

        function uploadAll(files) {
            files = Array.prototype.slice.call(files);
            if (!files.length) { return; }
            var done = 0, failed = [];
            form.classList.add('is-uploading');

            function next() {
                if (!files.length) {
                    progress.textContent = done + ' photo' + (done === 1 ? '' : 's') + ' added.' +
                        (failed.length ? ' Not added: ' + failed.join('; ') : '') + ' Reloading…';
                    window.setTimeout(function () { window.location.reload(); }, failed.length ? 4000 : 600);
                    return;
                }
                var file = files.shift();
                progress.textContent = 'Uploading ' + (done + failed.length + 1) + ' of ' +
                    (done + failed.length + files.length + 1) + '…';
                var body = new FormData();
                body.append('images', file);
                fetch(form.action, {
                    method: 'POST', body: body, credentials: 'same-origin',
                    headers: { 'X-CSRFToken': token, 'Accept': 'application/json' }
                }).then(function (response) {
                    return response.json().catch(function () { return { added: [], errors: [file.name + ' failed'] }; });
                }).then(function (result) {
                    done += result.added.length;
                    failed = failed.concat(result.errors || []);
                }).catch(function () {
                    failed.push(file.name + ' (connection lost)');
                }).then(next);
            }
            next();
        }

        form.addEventListener('submit', function (event) {
            event.preventDefault();
            uploadAll(input.files);
        });
        input.addEventListener('change', function () { uploadAll(input.files); });

        if (drop) {
            ['dragenter', 'dragover'].forEach(function (name) {
                drop.addEventListener(name, function (event) { event.preventDefault(); drop.classList.add('is-over'); });
            });
            ['dragleave', 'drop'].forEach(function (name) {
                drop.addEventListener(name, function () { drop.classList.remove('is-over'); });
            });
            drop.addEventListener('drop', function (event) {
                event.preventDefault();
                uploadAll(event.dataTransfer.files);
            });
        }
    }

    // --- reorder -----------------------------------------------------------
    var list = document.getElementById('ga-photos');
    if (!list) { return; }
    var dragged = null;
    var saveHint = document.getElementById('ga-unsaved');

    function changed() { if (saveHint) { saveHint.hidden = false; } }

    list.addEventListener('dragstart', function (event) {
        dragged = event.target.closest('[data-photo]');
        if (!dragged) { return; }
        dragged.classList.add('is-dragging');
        event.dataTransfer.effectAllowed = 'move';
        event.dataTransfer.setData('text/plain', dragged.dataset.photo);
    });
    list.addEventListener('dragend', function () {
        if (dragged) { dragged.classList.remove('is-dragging'); }
        dragged = null;
    });
    list.addEventListener('dragover', function (event) {
        if (!dragged) { return; }
        event.preventDefault();
        var target = event.target.closest('[data-photo]');
        if (!target || target === dragged) { return; }
        var box = target.getBoundingClientRect();
        var after = (event.clientX - box.left) > box.width / 2;
        list.insertBefore(dragged, after ? target.nextSibling : target);
        changed();
    });

    list.addEventListener('click', function (event) {
        var button = event.target.closest('[data-move]');
        if (!button) { return; }
        event.preventDefault();
        var card = button.closest('[data-photo]');
        if (button.dataset.move === 'earlier' && card.previousElementSibling) {
            list.insertBefore(card, card.previousElementSibling);
        } else if (button.dataset.move === 'later' && card.nextElementSibling) {
            list.insertBefore(card.nextElementSibling, card);
        }
        button.focus();
        changed();
    });

    list.addEventListener('change', changed);
    list.addEventListener('input', changed);
}());
