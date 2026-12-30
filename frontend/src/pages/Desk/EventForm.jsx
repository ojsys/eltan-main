import { useEffect, useMemo, useState } from 'react'
import { Head, router } from '@inertiajs/react'
import {
  Building2, Check, ChevronDown, ClipboardCheck, Copy, ExternalLink, Eye, Laptop, MonitorSmartphone, RefreshCw, Trash2, Users,
} from 'lucide-react'
import { EventCard } from '../../components/Cards'
import {
  FieldRow, FormsetFields, appendField, appendFormset, useFormState, useFormsetState,
} from '../../components/DjangoForm'
import { Alert, Button, ButtonLink, Card, cx } from '../../components/ui'
import { DeskTitle, staffLayout } from '../../layouts/StaffLayout'
import { categoryIcon, categoryStyle, formatMoment } from '../../lib/categories'
import { AppLink } from '../../lib/links'
import useUnsaved, { showFirstError } from '../../lib/useUnsaved'
import { StatusBadge } from './shared'

const MODES = [['online', 'Online', Laptop], ['in_person', 'In person', Building2], ['hybrid', 'Both', MonitorSmartphone]]

function Section({ title, intro, children }) {
  return (
    <Card as="section" className="p-5 sm:p-7">
      <h2 className="text-lg font-bold">{title}</h2>
      {intro && <p className="mt-1 text-sm text-stone-600">{intro}</p>}
      <div className="mt-5 grid gap-5 sm:grid-cols-2">{children}</div>
    </Card>
  )
}

/* Options most events never need. Opens by itself when something inside needs fixing. */
function Extra({ title, open, children }) {
  const [shown, setShown] = useState(open)
  useEffect(() => { if (open) setShown(true) }, [open])
  return (
    <div className="border-t border-line pt-4 sm:col-span-2">
      <button type="button" aria-expanded={shown} onClick={() => setShown((v) => !v)} className="flex items-center gap-1.5 text-sm font-semibold text-stone-700 hover:text-ink">
        <ChevronDown className={cx('size-4 transition', shown && 'rotate-180')} aria-hidden />{title}
      </button>
      {shown && <div className="mt-4 grid gap-5 sm:grid-cols-2">{children}</div>}
    </div>
  )
}

function Segmented({ label, value, options, onChange }) {
  return (
    <div role="radiogroup" aria-label={label} className="flex flex-wrap gap-2 sm:col-span-2">
      {options.map(([key, text, Icon]) => (
        <button key={key} type="button" role="radio" aria-checked={value === key} onClick={() => onChange(key)}
          className={cx('inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold ring-1 transition', value === key ? 'bg-brand-50 text-brand-800 ring-2 ring-brand-500' : 'bg-white text-stone-700 ring-stone-300 hover:ring-stone-400')}>
          {Icon && <Icon className="size-4" aria-hidden />}{text}
        </button>
      ))}
    </div>
  )
}

function Tick({ checked, onChange, children }) {
  return (
    <label className="flex cursor-pointer items-center gap-3 text-sm font-semibold sm:col-span-2">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className="size-5 rounded accent-brand-500" />{children}
    </label>
  )
}

function CategoryPicker({ categories, value, onPick, error }) {
  return (
    <div>
      <div role="radiogroup" aria-label="Category" className="grid gap-3 sm:grid-cols-2">
        {categories.map((c) => {
          const Icon = categoryIcon(c.icon)
          const on = value === c.id
          return (
            <button key={c.id} type="button" role="radio" aria-checked={on} onClick={() => onPick(c)}
              className={cx('flex gap-3.5 rounded-2xl bg-white p-4 text-left ring-1 transition', on ? 'ring-2 ring-brand-500' : 'ring-line hover:ring-stone-400')}>
              <span className={cx('grid size-11 shrink-0 place-items-center rounded-xl', categoryStyle(c.colour).solid)}><Icon className="size-5" aria-hidden /></span>
              <span><span className="block font-bold">{c.name}</span><span className="block text-sm text-stone-600">{c.description}</span></span>
            </button>
          )
        })}
      </div>
      {error && <p id="f-event_type-error" className="mt-2 text-sm text-red-700">{error}</p>}
    </div>
  )
}

function newCode() {
  const letters = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'
  return [...crypto.getRandomValues(new Uint32Array(6))].map((n) => letters[n % letters.length]).join('')
}

/* What visitors will see, and what is still missing before it can go live. */
function Preview({ values, category, picture, todo, published }) {
  const card = {
    title: values.event_title || 'Your event title', summary: values.short_description, start: values.event_date || new Date().toISOString().slice(0, 10),
    end: values.event_end_date && values.event_end_date !== values.event_date ? values.event_end_date : null, image: picture, category,
    mode: { online: 'Online', in_person: 'In person', hybrid: 'Hybrid' }[values.mode], membersOnly: values.registration === 'here' && values.members_only,
    location: values.mode === 'online' ? '' : values.event_location, issuesCertificates: values.registration === 'here' && values.issues_certificates,
    registerUrl: values.registration === 'none' ? null : '#', registerExternal: false, url: '#', cancelled: values.is_cancelled,
  }
  return (
    <div className="space-y-4">
      <div>
        <p className="mb-2 text-sm font-semibold text-stone-600">How it will look</p>
        <div inert><EventCard event={card} /></div>
      </div>
      {!published && (
        <Card className="p-4">
          <p className="text-sm font-bold">{todo.every((t) => t.done) ? 'Ready to publish' : 'Before you publish'}</p>
          <ul className="mt-2 space-y-1.5 text-sm">
            {todo.map((t) => (
              <li key={t.text} className={cx('flex items-center gap-2', t.done ? 'text-stone-500' : 'font-medium')}>
                <span className={cx('grid size-4.5 shrink-0 place-items-center rounded-full', t.done ? 'bg-emerald-600 text-white' : 'ring-1 ring-stone-300')}>{t.done && <Check className="size-3" aria-hidden />}</span>
                {t.text}<span className="sr-only">{t.done ? ', done' : ', still needed'}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  )
}

function Form({ form, speakers, questions, categories, action, event, copyOf, recent }) {
  const [values, setValues, files, setFiles] = useFormState(form.fields)
  const speakerState = useFormsetState(speakers)
  const questionState = useFormsetState(questions)
  const [busy, setBusy] = useState('')
  const [dirty, setDirty] = useState(false)
  const [picking, setPicking] = useState(false)
  const [manyDays, setManyDays] = useState(!!values.event_end_date && values.event_end_date !== values.event_date)
  const [paid, setPaid] = useState(Number(values.member_fee) > 0 || Number(values.guest_fee) > 0)
  useUnsaved(dirty && !busy)

  const fields = useMemo(() => Object.fromEntries(form.fields.map((f) => [f.name, f])), [form])
  const category = categories.find((c) => c.id === String(values.event_type))
  const set = (change) => { setDirty(true); setValues((v) => ({ ...v, ...change })) }
  const touched = ([rows, setRows, add]) => [rows, (c) => { setDirty(true); setRows(c) }, () => { setDirty(true); add() }]
  // Wanted before publishing, so not to be called optional.
  const needed = ['event_desc', 'event_location', 'registration_link', values.registration === 'here' && 'start_time',
    values.registration === 'here' && category?.surveyHours && 'end_time', manyDays && 'event_end_date']
  const failed = (...names) => names.some((n) => fields[n]?.error)
  const field = (name, props = {}) => fields[name] && (
    <FieldRow key={name} field={{ ...fields[name], ...(needed.includes(name) && { required: true }), ...props.field }} value={values[name]} file={files[name]} half={props.half ?? true}
      onValue={(v) => set({ [name]: v })} onFile={(f) => { setDirty(true); setFiles((d) => ({ ...d, [name]: f })) }} />
  )

  const pick = (c) => {
    const before = category
    const change = { event_type: c.id }
    // The category's usual settings, unless they were already changed by hand.
    if (!event && !copyOf) {
      if (!before || values.mode === before.mode) change.mode = c.mode
      if (!before || values.certificate_title === before.certificateTitle) change.certificate_title = c.certificateTitle
    }
    set(change)
    setPicking(false)
  }

  const chosen = files.event_image instanceof File ? files.event_image : null
  const chosenUrl = useMemo(() => (chosen ? URL.createObjectURL(chosen) : null), [chosen])
  useEffect(() => () => { if (chosenUrl) URL.revokeObjectURL(chosenUrl) }, [chosenUrl])
  const picture = chosenUrl || (files.event_image === 'clear' ? null : fields.event_image.currentUrl)

  const here = values.registration === 'here'
  const survey = here && category?.surveyHours
  const todo = [
    { text: 'Title', done: !!values.event_title.trim() },
    { text: 'Full description', done: !!values.event_desc.replace(/<[^>]*>|&nbsp;/g, '').trim() || /<img|<iframe/.test(values.event_desc) },
    { text: 'Date', done: !!values.event_date },
    here && { text: survey ? 'Start and end times' : 'Start time', done: !!values.start_time && (!survey || !!values.end_time) },
    values.mode !== 'online' && { text: 'Venue', done: !!values.event_location.trim() },
    values.registration === 'external' && { text: 'Registration web address', done: !!values.registration_link.trim() },
  ].filter(Boolean)

  const save = (e) => {
    e.preventDefault()
    const button = e.nativeEvent.submitter?.name || (event?.published ? 'save' : 'draft')
    const fd = new FormData()
    form.fields.forEach((f) => appendField(fd, f.name, f, values[f.name], files[f.name]))
    appendFormset(fd, speakers, speakerState[0])
    appendFormset(fd, questions, questionState[0])
    fd.append(button, '1')
    router.post(action, fd, { forceFormData: true, preserveScroll: 'errors', onStart: () => setBusy(button), onFinish: () => { setBusy(''); showFirstError() } })
  }
  const post = (url, question) => window.confirm(question) && router.post(url, {}, { forceFormData: true })

  const anyError = form.error || form.fields.some((f) => f.error) || [speakers, questions].some((fs) => fs.error || fs.rows.some((r) => r.error || r.fields.some((f) => f.error)))
  const questionError = questions.error || questions.rows.some((r) => r.fields.some((f) => f.error))

  if (!category || picking) {
    return (
      <div className="mx-auto max-w-4xl">
        <DeskTitle title={picking ? 'Change the category' : 'What kind of event is it?'} intro="The category sets how the event looks and how attendees earn their certificate and badge." >
          {picking && <Button variant="secondary" size="sm" onClick={() => setPicking(false)}>Keep {category.name}</Button>}
        </DeskTitle>
        <CategoryPicker categories={categories} value={String(values.event_type || '')} onPick={pick} error={fields.event_type.error} />
        {!picking && recent.length > 0 && (
          <section className="mt-10">
            <h2 className="mb-3 text-lg font-bold">Or start from an earlier event</h2>
            <Card className="overflow-hidden">
              <ul className="divide-y divide-line">
                {recent.map((r) => (
                  <li key={r.id}><AppLink href={r.copyUrl} className="flex items-center gap-3 px-5 py-3 text-sm hover:bg-stone-50"><Copy className="size-4 shrink-0 text-stone-400" aria-hidden /><span className="min-w-0 flex-1 truncate font-semibold">{r.title}</span><span className="shrink-0 text-stone-500">{new Date(`${r.start}T12:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })}</span></AppLink></li>
                ))}
              </ul>
            </Card>
          </section>
        )}
      </div>
    )
  }

  const Icon = categoryIcon(category.icon)
  return (
    <>
      <DeskTitle title={event ? event.title : copyOf ? 'Duplicate an event' : `New ${category.name.toLowerCase()}`}
        intro={copyOf ? `Copied from “${copyOf}”. Set the new date and check the details.` : undefined}>
        {event && <StatusBadge event={event} />}
        {event && <a href={event.pageUrl} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1.5 rounded-full px-3 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-100">{event.published ? <>View page<ExternalLink className="size-4" aria-hidden /></> : <>Preview page<Eye className="size-4" aria-hidden /></>}</a>}
        {event?.copyUrl && <AppLink href={event.copyUrl} className="inline-flex items-center gap-1.5 rounded-full px-3 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-100"><Copy className="size-4" aria-hidden />Duplicate</AppLink>}
      </DeskTitle>

      {event?.registeredHere && event.published && (
        <Card className="mb-6 flex flex-wrap items-center gap-x-6 gap-y-3 p-4 text-sm sm:px-5">
          <span className="inline-flex items-center gap-2 font-semibold"><Users className="size-4 text-stone-400" aria-hidden />{event.registered} registered{event.capacity ? ` of ${event.capacity} places` : ''}</span>
          {event.surveyDeadline && <span className="text-stone-600">{event.answered} survey {event.answered === 1 ? 'answer' : 'answers'}. {new Date(event.surveyDeadline) < new Date() ? 'Survey closed' : 'Survey closes'} {formatMoment(event.surveyDeadline)}.</span>}
          <span className="ml-auto flex gap-2">
            {event.checkInUrl && <ButtonLink href={event.checkInUrl} size="sm" variant="secondary"><ClipboardCheck className="size-4" aria-hidden />Check-in</ButtonLink>}
            {event.registrantsUrl && <ButtonLink href={event.registrantsUrl} size="sm" variant="secondary">Registrants</ButtonLink>}
          </span>
        </Card>
      )}

      {/* Enter in a text box would press the first button, which is Publish. */}
      <form onSubmit={save} noValidate onKeyDown={(e) => { if (e.key === 'Enter' && e.target.tagName === 'INPUT') e.preventDefault() }}>
        <div className="grid grid-cols-[minmax(0,1fr)] gap-8 xl:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="space-y-6">
            {anyError && <Alert tone="error">{form.error || 'Not saved yet. Please fix the fields marked in red.'}</Alert>}

            <Card className="flex flex-wrap items-center gap-4 p-4 sm:px-7">
              <span className={cx('grid size-11 shrink-0 place-items-center rounded-xl', categoryStyle(category.colour).solid)}><Icon className="size-5" aria-hidden /></span>
              <span className="min-w-0 flex-1"><span className="block font-bold">{category.name}</span><span className="block text-sm text-stone-600">{category.description}</span></span>
              <Button type="button" variant="secondary" size="sm" onClick={() => setPicking(true)}>Change</Button>
            </Card>

            <Section title="About the event">
              {field('event_title', { half: false })}
              {field('short_description', { half: false, field: { help: `Shown on the event card. ${200 - values.short_description.length} characters left.` } })}
              {field('event_desc')}
              {field('event_image')}
              {field('is_featured')}
            </Section>

            <Section title="When and where" intro="Times are Nigerian time.">
              {field('event_date', { field: { label: manyDays ? 'First day' : 'Date' } })}
              {manyDays ? field('event_end_date') : <div className="hidden sm:block" />}
              {field('start_time')}
              {field('end_time')}
              <Tick checked={manyDays} onChange={(on) => { setManyDays(on); if (!on) set({ event_end_date: '' }) }}>It runs for more than one day</Tick>
              <Segmented label="Format" value={values.mode} options={MODES} onChange={(mode) => set({ mode, ...(mode !== 'online' && /^online$/i.test(values.event_location.trim()) && { event_location: '' }) })} />
              {values.mode !== 'online' && field('event_location', { half: false })}
              {values.mode !== 'in_person' && field('join_link', { half: false })}
              {here && field('joining_instructions')}
            </Section>

            <Section title="Registration">
              <Segmented label="How people register" value={values.registration} onChange={(registration) => set({ registration })}
                options={[['here', 'On this site'], ['external', 'On another website'], ['none', 'No registration needed']]} />
              {values.registration === 'external' && field('registration_link', { half: false })}
              {values.registration === 'none' && <p className="text-sm text-stone-600 sm:col-span-2">Without registration on this site, attendees cannot receive certificates or badges from it.</p>}
              {here && (
                <>
                  {field('capacity')}
                  {field('registration_closes_at')}
                  <Tick checked={paid} onChange={(on) => { setPaid(on); if (!on) set({ member_fee: '0', guest_fee: '0' }) }}>There is a fee</Tick>
                  {paid && field('member_fee')}
                  {paid && field('guest_fee')}
                  {field('members_only', { half: false })}
                  {values.capacity && field('waitlist_enabled', { half: false })}
                </>
              )}
            </Section>

            {here && (
              <Section title="Certificate and badge">
                {field('issues_certificates', { half: false })}
                {values.issues_certificates && (
                  <>
                    <p className="rounded-xl bg-stone-50 px-4 py-3 text-sm text-stone-700 sm:col-span-2">{category.howEarned}</p>
                    {category.earnedBy === 'survey' && (
                      <div className="flex items-start gap-2 sm:col-span-2">
                        <div className="max-w-xs flex-1">{field('attendance_code')}</div>
                        <Button type="button" variant="secondary" className="mt-6.5 rounded-xl" onClick={() => set({ attendance_code: newCode() })}><RefreshCw className="size-4" aria-hidden />Make one</Button>
                      </div>
                    )}
                    {!category.surveyHours && field('activity_is_open', { half: false })}
                    {field('certificate_title')}
                    {field('cpd_hours')}
                    <Extra title={`${category.earnedBy === 'survey' ? 'Survey' : 'Feedback'} questions (${questionState[0].filter((r) => !r.deleted).length})`} open={!!questionError || failed('activity_intro')}>
                      {field('activity_intro')}
                      <div className="sm:col-span-2"><FormsetFields fs={questions} state={touched(questionState)} itemLabel="question" /></div>
                    </Extra>
                  </>
                )}
              </Section>
            )}

            <Section title="Speakers" intro="Optional. Shown on the event page in this order.">
              <div className="sm:col-span-2"><FormsetFields fs={speakers} state={touched(speakerState)} itemLabel="speaker" allowEmpty /></div>
            </Section>

            {event && (
              <Card as="section" className="p-5 sm:p-7">
                <h2 className="text-lg font-bold">Cancel or remove</h2>
                <div className="mt-5 grid gap-5">
                  {field('is_cancelled', { half: false })}
                  {values.is_cancelled && field('cancellation_note', { half: false })}
                  <div className="flex flex-wrap gap-2">
                    {event.unpublishUrl && <Button type="button" variant="secondary" size="sm" onClick={() => post(event.unpublishUrl, 'Move this event to drafts? Visitors will no longer see it. Changes you have not saved will be lost.')}>Move to drafts</Button>}
                    {event.deleteUrl && <Button type="button" variant="ghost" size="sm" className="text-red-700 hover:bg-red-50" onClick={() => post(event.deleteUrl, 'Delete this draft? This cannot be undone.')}><Trash2 className="size-4" aria-hidden />Delete draft</Button>}
                    <a href={event.adminUrl} className="rounded-full px-4 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-100">Certificate artwork and more in the full admin</a>
                  </div>
                </div>
              </Card>
            )}
          </div>

          <aside className="xl:sticky xl:top-24 xl:self-start"><Preview values={values} category={category} picture={picture} todo={todo} published={event?.published} /></aside>
        </div>

        <div className="sticky bottom-0 z-20 -mx-4 mt-6 flex flex-wrap items-center gap-3 border-t border-line bg-paper/95 px-4 py-4 backdrop-blur sm:mx-0 sm:px-0">
          {event?.published ? <Button type="submit" name="save" disabled={!!busy}>{busy ? 'Saving…' : 'Save changes'}</Button> : (
            <>
              <Button type="submit" name="publish" disabled={!!busy}>{busy === 'publish' ? 'Publishing…' : 'Publish'}</Button>
              <Button type="submit" name="draft" variant="secondary" disabled={!!busy}>{busy === 'draft' ? 'Saving…' : 'Save draft'}</Button>
            </>
          )}
          {dirty && !busy && <span className="text-sm text-stone-500">Unsaved changes</span>}
        </div>
      </form>
    </>
  )
}

// A fresh form after each save, so a picture already uploaded is not sent again.
export default function EventForm(props) {
  return (
    <>
      <Head title={props.event ? props.event.title : 'Create an event'} />
      <Form key={`${props.action}-${props.saved}`} {...props} />
    </>
  )
}
EventForm.layout = staffLayout
