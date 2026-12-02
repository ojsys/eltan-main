# ELTAN React UI

Django still owns URLs, permissions, forms and emails. Converted views call
`frontend.inertia.render_page(request, 'Folder/Page', props)`, and React renders
`src/pages/Folder/Page.jsx` inside the shared layout (`src/layouts/SiteLayout.jsx`).
This is the [Inertia.js](https://inertiajs.com) protocol, served by a small in-house adapter
(`frontend/inertia.py`), because the `inertia-django` package needs Django 5.2.

## Build (needed after any change in `src/`)

```sh
cd frontend
npm install        # first time only
npm run build      # writes static/frontend/bundle/, which is committed
```

The server has no Node. The built bundle is committed and reaches production with
`git pull` and `collectstatic`.

## Develop with hot reload

```sh
cd frontend && npm run dev                                         # terminal 1
VITE_DEV_SERVER=http://localhost:5173 ELTAN_ENV=development \
  ../venv/bin/python ../manage.py runserver                        # terminal 2
```

## Converting another page

1. Shape the data the page needs as plain props. Never pass whole models.
   Shared shapes live in `frontend/serializers.py`.
2. Return `render_page(...)` from the view. Forms post ordinary form data
   (`useForm().post(url, { forceFormData: true })`). On errors, re-render with
   `{'errors': form_errors(form)}`.
3. Redirect to a page that is still a Django template with `location(request, url)`,
   not `redirect()`.
4. Add the URL pattern to `REACT_PAGES` in `src/lib/links.jsx`, so links to it
   stay inside the app.
5. Delete the old template and run `npm run build`.
