import { useEffect, useMemo, useRef, useState } from 'react'
import { Head, router, usePage } from '@inertiajs/react'
import {
  AtSign, BookOpen, Briefcase, Camera, Check, ChevronLeft, Globe, GraduationCap, ImagePlus, Lock, MapPin, Phone,
  Plus, School, ShieldCheck, Sparkles, Trash2, Undo2, UserRound, UsersRound, X,
} from 'lucide-react'
import { AppLink } from '../../lib/links'
import { Alert, Button, Card, Container, Input, Select, cx } from '../../components/ui'

const VIS_ICON = { public: Globe, members: UsersRound, private: Lock }
const BLANK = { id: null, title: '', organization: '', start_year: '', end_year: '', description: '', deleted: false }

function Section({ id, icon: Icon, title, hint, children }) {
  return (
    <Card as="section" id={id} className="scroll-mt-28 p-5 sm:p-7">
      <h2 className="flex items-center gap-2.5 text-lg font-bold">
        <span className="grid size-9 place-items-center rounded-xl bg-brand-50 text-brand-600"><Icon className="size-4.5" aria-hidden /></span>{title}
      </h2>
      {hint && <p className="mt-1.5 text-sm text-stone-500">{hint}</p>}
      <div className="mt-5 space-y-5">{children}</div>
    </Card>
  )
}

function Textarea({ label, value, onChange, error, max, rows = 4, placeholder, id }) {
  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between">
        <label htmlFor={id} className="text-sm font-semibold text-stone-800">{label}</label>
        {max && <span className={cx('text-xs', value.length > max * 0.9 ? 'text-amber-700' : 'text-stone-400')}>{value.length}/{max}</span>}
      </div>
      <textarea id={id} rows={rows} maxLength={max} value={value} placeholder={placeholder} onChange={(e) => onChange(e.target.value)}
        className={cx('block w-full rounded-xl border-0 px-3.5 py-2.5 text-[0.95rem] ring-1 ring-stone-300 ring-inset placeholder:text-stone-400 focus:ring-2 focus:ring-brand-500 focus:outline-none', error && 'ring-red-400')} />
      {error && <p className="mt-1.5 text-sm text-red-700">{error}</p>}
    </div>
  )
}

function Tags({ value, onChange }) {
  const [draft, setDraft] = useState('')
  const items = value.split(',').map((t) => t.trim()).filter(Boolean)
  const set = (list) => onChange(list.join(', '))
  const add = () => {
    const next = draft.replace(/,/g, ' ').trim()
    if (next && !items.some((t) => t.toLowerCase() === next.toLowerCase())) set([...items, next])
    setDraft('')
  }
  return (
    <div>
      <label htmlFor="spec-input" className="mb-1.5 block text-sm font-semibold text-stone-800">Specializations</label>
      <div className="flex flex-wrap items-center gap-1.5 rounded-xl px-2 py-2 ring-1 ring-stone-300 focus-within:ring-2 focus-within:ring-brand-500">
        {items.map((t) => (
          <span key={t} className="inline-flex items-center gap-1 rounded-full bg-brand-50 py-1 pr-1 pl-3 text-sm text-brand-900">
            {t}<button type="button" aria-label={`Remove ${t}`} onClick={() => set(items.filter((x) => x !== t))} className="grid size-5 place-items-center rounded-full hover:bg-brand-100"><X className="size-3" /></button>
          </span>
        ))}
        <input id="spec-input" value={draft} onChange={(e) => setDraft(e.target.value)} onBlur={add} placeholder={items.length ? 'Add another…' : 'Literature, Phonics, ESP, Assessment'}
          onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ',') { e.preventDefault(); add() } else if (e.key === 'Backspace' && !draft && items.length) set(items.slice(0, -1)) }}
          className="min-w-[8rem] flex-1 bg-transparent px-1.5 py-1 text-sm focus:outline-none" />
      </div>
      <p className="mt-1.5 text-sm text-stone-500">Press Enter after each one.</p>
    </div>
  )
}

function Entries({ kind, rows, setRows, errors, prefix, labels, max }) {
  const live = rows.filter((r) => !r.deleted).length
  const update = (i, change) => setRows(rows.map((r, j) => (j === i ? { ...r, ...change } : r)))
  return (
    <div className="space-y-4">
      {rows.map((row, i) => (row.deleted ? (
        <div key={i} className="flex items-center justify-between rounded-2xl bg-stone-50 px-4 py-3 text-sm text-stone-500">
          <span className="line-through">{row.title || `${kind} entry`}</span>
          <button type="button" onClick={() => update(i, { deleted: false })} className="inline-flex items-center gap-1 font-semibold text-brand-700"><Undo2 className="size-4" />Undo</button>
        </div>
      ) : (
        <div key={i} className="rounded-2xl p-4 ring-1 ring-line">
          <div className="grid gap-4 sm:grid-cols-2">
            <Input label={labels.title} value={row.title} onChange={(e) => update(i, { title: e.target.value })} error={errors[`${prefix}-${i}-title`]} placeholder={labels.titleHint} />
            <Input label={labels.organization} value={row.organization} onChange={(e) => update(i, { organization: e.target.value })} error={errors[`${prefix}-${i}-organization`]} />
            <Input label="From (year)" type="number" inputMode="numeric" min="1950" max="2100" value={row.start_year} onChange={(e) => update(i, { start_year: e.target.value })} error={errors[`${prefix}-${i}-start_year`]} />
            <Input label={labels.end} type="number" inputMode="numeric" min="1950" max="2100" value={row.end_year} onChange={(e) => update(i, { end_year: e.target.value })} error={errors[`${prefix}-${i}-end_year`]} hint={labels.endHint} />
          </div>
          <div className="mt-4"><Textarea id={`${prefix}-${i}-d`} label="Description (optional)" rows={2} max={1000} value={row.description} onChange={(v) => update(i, { description: v })} /></div>
          <div className="mt-3 text-right">
            <button type="button" onClick={() => (row.id ? update(i, { deleted: true }) : setRows(rows.filter((_, j) => j !== i)))}
              className="inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm font-semibold text-red-700 hover:bg-red-50"><Trash2 className="size-4" />Remove</button>
          </div>
        </div>
      )))}
      {errors[prefix] && <Alert tone="error">{errors[prefix]}</Alert>}
      {live < max && (
        <button type="button" onClick={() => setRows([...rows, { ...BLANK }])}
          className="flex w-full items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-stone-300 py-4 text-sm font-semibold text-stone-600 transition hover:border-brand-400 hover:text-brand-700">
          <Plus className="size-4" />Add {kind.toLowerCase()}
        </button>
      )}
    </div>
  )
}

function ImagePicker({ label, current, file, onPick, cleared, onClear, round, children }) {
  const input = useRef(null)
  const url = useMemo(() => (file ? URL.createObjectURL(file) : null), [file])
  useEffect(() => () => { if (url) URL.revokeObjectURL(url) }, [url])
  const shown = url || (cleared ? null : current)
  return (
    <div>
      <input ref={input} type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" tabIndex={-1} onChange={(e) => onPick(e.target.files?.[0] || null)} />
      {children({ shown, open: () => input.current?.click() })}
      <div className={cx('mt-2 flex gap-3 text-sm font-semibold', round && 'justify-center')}>
        <button type="button" onClick={() => input.current?.click()} className="text-brand-700 hover:underline">{shown ? `Change ${label}` : `Add ${label}`}</button>
        {shown && <button type="button" onClick={onClear} className="text-stone-500 hover:text-red-700">Remove</button>}
      </div>
    </div>
  )
}

export default function Edit(props) {
  const { errors } = usePage().props
  const { photo, cover, name, initials, profileUrl, siteUrl, states, levels, visibilityChoices, visibilityGroups, completeness, missing, maxEntries } = props
  const [v, setV] = useState(props.values)
  const [quals, setQuals] = useState(props.qualifications)
  const [exps, setExps] = useState(props.experiences)
  const [photoFile, setPhotoFile] = useState(null)
  const [coverFile, setCoverFile] = useState(null)
  const [photoCleared, setPhotoCleared] = useState(false)
  const [coverCleared, setCoverCleared] = useState(false)
  const [saving, setSaving] = useState(false)
  const [dirty, setDirty] = useState(false)
  const set = (key) => (e) => { setV((d) => ({ ...d, [key]: e?.target ? e.target.value : e })); setDirty(true) }
  const hasErrors = Object.keys(errors).length > 0

  useEffect(() => { setDirty(true) }, [quals, exps, photoFile, coverFile, photoCleared, coverCleared])
  useEffect(() => { setDirty(false) }, [])
  useEffect(() => {
    if (!dirty) return undefined
    const warn = (e) => { e.preventDefault(); e.returnValue = '' }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])
  useEffect(() => { if (hasErrors) window.scrollTo({ top: 0, behavior: 'smooth' }) }, [errors, hasErrors])

  const appendRows = (fd, prefix, rows, max) => {
    const kept = rows.filter((r) => r.id || !r.deleted)
    const initial = kept.filter((r) => r.id)
    const ordered = [...initial, ...kept.filter((r) => !r.id)]
    fd.append(`${prefix}-TOTAL_FORMS`, ordered.length)
    fd.append(`${prefix}-INITIAL_FORMS`, initial.length)
    fd.append(`${prefix}-MIN_NUM_FORMS`, 0)
    fd.append(`${prefix}-MAX_NUM_FORMS`, max)
    ordered.forEach((r, i) => {
      if (r.id) fd.append(`${prefix}-${i}-id`, r.id)
      ;['title', 'organization', 'start_year', 'end_year', 'description'].forEach((k) => fd.append(`${prefix}-${i}-${k}`, r[k] ?? ''))
      if (r.deleted) fd.append(`${prefix}-${i}-DELETE`, 'on')
    })
  }

  const save = (e) => {
    e.preventDefault()
    const fd = new FormData()
    Object.entries(v).forEach(([key, value]) => {
      if (key === 'teaching_levels') value.forEach((lvl) => fd.append(key, lvl))
      else fd.append(key, value ?? '')
    })
    if (photoFile) fd.append('photo', photoFile)
    else if (photoCleared) fd.append('photo-clear', 'on')
    if (coverFile) fd.append('cover', coverFile)
    else if (coverCleared) fd.append('cover-clear', 'on')
    appendRows(fd, 'qualifications', quals, maxEntries.qualifications)
    appendRows(fd, 'experiences', exps, maxEntries.experiences)
    setDirty(false)
    router.post('/members/me/edit/', fd, {
      forceFormData: true,
      onStart: () => setSaving(true),
      onFinish: () => setSaving(false),
    })
  }

  const coverBlob = useMemo(() => (coverFile ? URL.createObjectURL(coverFile) : null), [coverFile])
  const photoBlob = useMemo(() => (photoFile ? URL.createObjectURL(photoFile) : null), [photoFile])
  useEffect(() => () => { if (coverBlob) URL.revokeObjectURL(coverBlob) }, [coverBlob])
  useEffect(() => () => { if (photoBlob) URL.revokeObjectURL(photoBlob) }, [photoBlob])
  const coverUrl = coverBlob || (coverCleared ? null : cover)
  const photoUrl = photoBlob || (photoCleared ? null : photo)
  const stateLabel = states.find((s) => s.value === v.state)?.label

  return (
    <>
      <Head title="Edit your eProfile" />
      <form onSubmit={save} noValidate className="bg-[#f4f2ee]">
        <div className="sticky top-[4.25rem] z-30 border-b border-line bg-white/90 backdrop-blur-xl">
          <Container size="lg" className="flex items-center gap-3 py-3">
            <AppLink href={profileUrl} className="grid size-9 place-items-center rounded-full text-stone-500 hover:bg-stone-100" aria-label="Back to my profile"><ChevronLeft className="size-5" /></AppLink>
            <div className="min-w-0 flex-1">
              <h1 className="truncate font-extrabold">Edit your eProfile</h1>
              <p className="text-xs text-stone-500">Profile strength {completeness}%</p>
            </div>
            <AppLink href={profileUrl} className="hidden rounded-full px-4 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-100 sm:block">Cancel</AppLink>
            <Button type="submit" size="sm" disabled={saving}>{saving ? 'Saving…' : <><Check className="size-4" aria-hidden />Save</>}</Button>
          </Container>
        </div>

        <Container size="lg" className="grid grid-cols-[minmax(0,1fr)] gap-6 py-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="min-w-0 space-y-5">
            {hasErrors && <Alert tone="error">{errors.__all__ || 'Some details need another look. They are marked below.'}</Alert>}

            <Section id="sec-photos" icon={Camera} title="Photo and cover" hint="JPEG, PNG or WebP, up to 5 MB. A friendly, clear face photo helps colleagues recognise you.">
              <div className="grid gap-6 sm:grid-cols-[10rem_minmax(0,1fr)]">
                <ImagePicker label="photo" current={photo} file={photoFile} round cleared={photoCleared}
                  onPick={(f) => { setPhotoFile(f); setPhotoCleared(false) }} onClear={() => { setPhotoFile(null); setPhotoCleared(true) }}>
                  {({ shown, open }) => (
                    <button type="button" onClick={open} className="group relative mx-auto block size-36 overflow-hidden rounded-full bg-gradient-to-br from-brand-300 to-brand-600 ring-4 ring-brand-50">
                      {shown ? <img src={shown} alt="" className="size-full object-cover" /> : <span className="grid size-full place-items-center text-4xl font-extrabold text-white">{initials}</span>}
                      <span className="absolute inset-0 grid place-items-center bg-black/40 text-white opacity-0 transition group-hover:opacity-100"><Camera className="size-7" /></span>
                    </button>
                  )}
                </ImagePicker>
                <ImagePicker label="cover" current={cover} file={coverFile} cleared={coverCleared}
                  onPick={(f) => { setCoverFile(f); setCoverCleared(false) }} onClear={() => { setCoverFile(null); setCoverCleared(true) }}>
                  {({ shown, open }) => (
                    <button type="button" onClick={open} className="group relative block aspect-[4/1] w-full overflow-hidden rounded-2xl bg-cover bg-center"
                      style={{ backgroundImage: shown ? `url(${shown})` : 'radial-gradient(120% 160% at 100% 0%, #E67918 0%, rgba(230,121,24,0) 60%), linear-gradient(120deg,#1A1A1A,#7A3D08)' }}>
                      <span className="absolute inset-0 grid place-items-center bg-black/30 text-white opacity-0 transition group-hover:opacity-100"><ImagePlus className="size-7" /></span>
                    </button>
                  )}
                </ImagePicker>
              </div>
              {(errors.photo || errors.cover) && <Alert tone="error">{errors.photo || errors.cover}</Alert>}
            </Section>

            <Section id="sec-basics" icon={UserRound} title="The basics">
              <div>
                <Input label="Profile address" icon={AtSign} value={v.username} onChange={set('username')} error={errors.username} />
                <p className="mt-1.5 truncate text-sm text-stone-500">{siteUrl}<strong className="text-ink">{v.username || 'your-name'}</strong>/</p>
              </div>
              <Input label="Headline" value={v.headline} onChange={set('headline')} error={errors.headline} placeholder="e.g. English teacher · Phonics and early literacy" maxLength={120} />
              <div className="grid gap-5 sm:grid-cols-2">
                <Input label="School or institution" icon={School} value={v.institution} onChange={set('institution')} error={errors.institution} placeholder="e.g. Government Secondary School, Kaduna" />
                <Select label="State" options={states} placeholder="Choose a state" value={v.state} onChange={set('state')} error={errors.state} />
              </div>
            </Section>

            <Section id="sec-about" icon={Sparkles} title="About you">
              <Textarea id="bio" label="About" max={2000} rows={5} value={v.bio} onChange={(t) => set('bio')(t)} error={errors.bio}
                placeholder="Who you teach, what you care about, what you are working on…" />
              <fieldset>
                <legend className="mb-2 text-sm font-semibold text-stone-800">Levels you teach</legend>
                <div className="flex flex-wrap gap-2">
                  {levels.map((l) => {
                    const on = v.teaching_levels.includes(l.value)
                    return (
                      <button key={l.value} type="button" aria-pressed={on}
                        onClick={() => set('teaching_levels')(on ? v.teaching_levels.filter((x) => x !== l.value) : [...v.teaching_levels, l.value])}
                        className={cx('inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-sm font-semibold ring-1 transition', on ? 'bg-ink text-white ring-ink' : 'bg-white ring-stone-300 hover:ring-brand-400')}>
                        {on && <Check className="size-3.5" strokeWidth={3} />}{l.label}
                      </button>
                    )
                  })}
                </div>
              </fieldset>
              <Tags value={v.specializations} onChange={(t) => set('specializations')(t)} />
            </Section>

            <Section id="sec-experience" icon={Briefcase} title="Experience" hint="Where you have taught or worked, most recent first.">
              <Entries kind="Experience" prefix="experiences" rows={exps} setRows={setExps} errors={errors} max={maxEntries.experiences}
                labels={{ title: 'Role', titleHint: 'e.g. English teacher', organization: 'School or organization', end: 'To (year)', endHint: 'Leave blank if you are still there.' }} />
            </Section>

            <Section id="sec-qualifications" icon={GraduationCap} title="Qualifications">
              <Entries kind="Qualification" prefix="qualifications" rows={quals} setRows={setQuals} errors={errors} max={maxEntries.qualifications}
                labels={{ title: 'Qualification', titleHint: 'e.g. B.A. (Ed) English, PGDE, CELTA', organization: 'Awarded by', end: 'Year completed' }} />
            </Section>

            <Section id="sec-contact" icon={Phone} title="Contact" hint={`Your email (${props.email}) and phone are private unless you choose otherwise below.`}>
              <Input label="Phone number" type="tel" icon={Phone} value={v.phone} onChange={set('phone')} error={errors.phone} placeholder="080…" />
            </Section>

            <Section id="sec-privacy" icon={ShieldCheck} title="Who can see what" hint="Public means anyone, including search engines. Members means signed-in ELTAN members.">
              {visibilityGroups.map((group) => (
                <div key={group.title}>
                  <h3 className="mb-2 text-sm font-bold text-stone-500">{group.title}</h3>
                  <ul className="divide-y divide-line rounded-2xl ring-1 ring-line">
                    {group.fields.map((f) => (
                      <li key={f.name} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                        <span className="text-sm font-medium">{f.label}</span>
                        <div role="radiogroup" aria-label={`Who can see ${f.label}`} className="flex rounded-full bg-stone-100 p-1">
                          {visibilityChoices.map((c) => {
                            const Icon = VIS_ICON[c.value] || Globe
                            const on = v[f.name] === c.value
                            return (
                              <button key={c.value} type="button" role="radio" aria-checked={on} onClick={() => set(f.name)(c.value)}
                                className={cx('inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition', on ? 'bg-white text-ink shadow-sm' : 'text-stone-500 hover:text-ink')}>
                                <Icon className="size-3.5" aria-hidden />{c.label}
                              </button>
                            )
                          })}
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </Section>
          </div>

          <aside className="hidden lg:block">
            <div className="sticky top-40 space-y-4">
              <p className="px-1 text-xs font-bold tracking-wider text-stone-500 uppercase">Live preview</p>
              <Card className="overflow-hidden text-center">
                <div className="h-20 bg-cover bg-center" style={{ backgroundImage: coverUrl ? `url(${coverUrl})` : 'radial-gradient(120% 160% at 100% 0%, #E67918 0%, rgba(230,121,24,0) 60%), linear-gradient(120deg,#1A1A1A,#7A3D08)' }} />
                <div className="-mt-10 inline-block size-20 overflow-hidden rounded-full bg-gradient-to-br from-brand-300 to-brand-600 ring-4 ring-white">
                  {photoUrl ? <img src={photoUrl} alt="" className="size-full object-cover" /> : <span className="grid size-full place-items-center text-xl font-extrabold text-white">{initials}</span>}
                </div>
                <div className="px-5 pb-5">
                  <p className="mt-2 font-bold">{name}</p>
                  <p className="mt-0.5 text-sm text-stone-600">{v.headline || <span className="text-stone-400">Your headline</span>}</p>
                  <div className="mt-3 space-y-1 text-xs text-stone-500">
                    {v.institution && <p className="flex items-center justify-center gap-1"><School className="size-3.5 text-brand-500" />{v.institution}</p>}
                    {stateLabel && <p className="flex items-center justify-center gap-1"><MapPin className="size-3.5 text-brand-500" />{stateLabel}</p>}
                  </div>
                  {v.teaching_levels.length > 0 && (
                    <div className="mt-3 flex flex-wrap justify-center gap-1">
                      {v.teaching_levels.map((l) => <span key={l} className="rounded-full bg-stone-100 px-2 py-0.5 text-[0.7rem]">{levels.find((x) => x.value === l)?.label}</span>)}
                    </div>
                  )}
                </div>
              </Card>
              {missing.length > 0 && (
                <Card className="p-5">
                  <p className="flex items-center gap-2 text-sm font-bold"><BookOpen className="size-4 text-brand-500" />To reach 100%</p>
                  <ul className="mt-2 space-y-1.5 text-sm text-stone-600">{missing.map((m) => <li key={m} className="flex gap-2"><Plus className="mt-0.5 size-3.5 shrink-0 text-brand-500" />{m}</li>)}</ul>
                </Card>
              )}
            </div>
          </aside>
        </Container>
      </form>
    </>
  )
}
