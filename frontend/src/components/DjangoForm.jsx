import { useEffect, useMemo, useState } from 'react'
import { router } from '@inertiajs/react'
import { FileCheck2, Plus, Trash2, Undo2, Upload } from 'lucide-react'
import RichText from './RichText'
import { Alert, Button, Field, cx } from './ui'

/*
 * Draws Django forms described by frontend/forms.py and posts them back as
 * ordinary form data, so the server validates exactly as it always has.
 *
 *   <DjangoForm action={url} parts={[{ form: schema }, { formset: fsSchema, title: 'Authors' }]} submit="Save" />
 */

const CONTROL = 'block w-full rounded-xl border-0 bg-white px-3.5 py-2.5 text-[0.95rem] ring-1 ring-inset ring-stone-300 placeholder:text-stone-400 focus:ring-2 focus:ring-brand-500 focus:outline-none'

function shortName(name, prefix) {
  return prefix ? name.replace(new RegExp(`^${prefix}-(\\d+|__prefix__)-`), '') : name
}

function initialValues(fields) {
  return Object.fromEntries(fields.map((f) => [f.name, f.value]))
}

/* A chosen File, a list of them, or CLEAR to take away the one already saved. */
const CLEAR = 'clear'

function SavedFile({ field, onChange }) {
  const picture = /image/.test(field.attrs?.accept || '')
  return (
    <div className="mb-2 flex items-center gap-3">
      {picture ? <img src={field.currentUrl} alt="" className="h-20 max-w-40 rounded-xl object-contain ring-1 ring-line" />
        : <a href={field.currentUrl} target="_blank" rel="noopener noreferrer" className="truncate text-sm font-semibold text-brand-700 hover:underline">Open the current file</a>}
      {field.clearable && <button type="button" onClick={() => onChange(CLEAR)} className="inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-sm font-semibold text-red-700 hover:bg-red-50"><Trash2 className="size-4" />Remove</button>}
    </div>
  )
}

function FileInput({ field, file: chosen, onChange }) {
  const file = chosen === CLEAR ? null : chosen
  return (
    <>
    {field.currentUrl && !chosen && <SavedFile field={field} onChange={onChange} />}
    {chosen === CLEAR && <p className="mb-2 text-sm text-stone-600">It will be removed when you save. <button type="button" onClick={() => onChange(null)} className="font-semibold text-brand-700 hover:underline">Keep it</button></p>}
    <label className={cx('flex cursor-pointer items-center gap-4 rounded-2xl border-2 border-dashed p-4 transition hover:border-brand-400',
      file ? 'border-emerald-300 bg-emerald-50/50' : field.error ? 'border-red-300' : 'border-stone-300')}>
      <span className={cx('grid size-10 shrink-0 place-items-center rounded-xl', file ? 'bg-emerald-100 text-emerald-700' : 'bg-stone-100 text-stone-500')}>
        {file ? <FileCheck2 className="size-5" aria-hidden /> : <Upload className="size-5" aria-hidden />}
      </span>
      <span className="min-w-0">
        <span className="block truncate text-sm font-semibold">{file ? (Array.isArray(file) ? `${file.length} files chosen` : file.name) : field.current ? `Replace ${field.current.split('/').pop()}` : 'Choose a file'}</span>
        {field.attrs?.accept && <span className="block text-xs text-stone-500">{field.attrs.accept === 'image/*' ? 'JPG or PNG' : field.attrs.accept}</span>}
      </span>
      <input type="file" className="sr-only" multiple={field.kind === 'files'} accept={field.attrs?.accept}
        onChange={(e) => onChange(field.kind === 'files' ? [...(e.target.files || [])] : e.target.files?.[0] || null)} />
    </label>
    </>
  )
}

export function FieldControl({ field, value, file, onValue, onFile, id }) {
  const common = { id, name: field.name, required: field.required, 'aria-invalid': field.error ? true : undefined }
  switch (field.kind) {
    case 'hidden': return null
    case 'richtext':
      return <RichText id={id} value={value ?? ''} onChange={onValue} invalid={!!field.error} />
    case 'textarea':
      return <textarea {...common} rows={field.attrs?.rows || 4} maxLength={field.attrs?.maxlength} placeholder={field.attrs?.placeholder} value={value ?? ''} onChange={(e) => onValue(e.target.value)} className={cx(CONTROL, field.error && 'ring-red-400')} />
    case 'select':
      return (
        <select {...common} value={value ?? ''} onChange={(e) => onValue(e.target.value)} className={cx(CONTROL, 'pr-10', field.error && 'ring-red-400')}>
          {field.choices.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
        </select>
      )
    case 'multiselect':
    case 'checkboxes': {
      const list = Array.isArray(value) ? value : []
      return (
        <div className="flex flex-wrap gap-2">
          {field.choices.map((c) => {
            const on = list.includes(c.value)
            return (
              <button key={c.value} type="button" aria-pressed={on} onClick={() => onValue(on ? list.filter((v) => v !== c.value) : [...list, c.value])}
                className={cx('rounded-full px-3.5 py-1.5 text-sm font-semibold ring-1 transition', on ? 'bg-ink text-white ring-ink' : 'bg-white ring-stone-300 hover:ring-brand-400')}>{c.label}</button>
            )
          })}
        </div>
      )
    }
    case 'radio':
      return (
        <div role="radiogroup" className="grid gap-2">
          {field.choices.filter((c) => c.value !== '').map((c) => (
            <label key={c.value} className={cx('flex cursor-pointer items-center gap-3 rounded-xl px-4 py-3 ring-1 transition', value === c.value ? 'bg-brand-50 ring-brand-400' : 'bg-white ring-line hover:bg-stone-50')}>
              <input type="radio" name={field.name} value={c.value} checked={value === c.value} onChange={() => onValue(c.value)} className="accent-brand-500" />
              <span className="text-sm font-medium">{c.label}</span>
            </label>
          ))}
        </div>
      )
    case 'checkbox':
      return null
    case 'file':
    case 'files':
      return <FileInput field={field} file={file} onChange={onFile} />
    default:
      return <input {...common} type={field.kind} value={value ?? ''} min={field.attrs?.min} max={field.attrs?.max} step={field.attrs?.step} maxLength={field.attrs?.maxlength}
        placeholder={field.attrs?.placeholder} onChange={(e) => onValue(e.target.value)} className={cx(CONTROL, field.error && 'ring-red-400')} />
  }
}

export function FieldRow({ field, value, file, onValue, onFile, half }) {
  const id = `f-${field.name}`
  if (field.kind === 'hidden') return null
  if (field.kind === 'checkbox') {
    return (
      <div className={half ? '' : 'sm:col-span-2'}>
        <label className="flex cursor-pointer items-start gap-3">
          <input id={id} type="checkbox" checked={!!value} onChange={(e) => onValue(e.target.checked)} className="mt-0.5 size-5 shrink-0 rounded accent-brand-500" />
          <span><span className="block text-sm font-semibold">{field.label}</span>{field.help && <span className="block text-sm text-stone-500">{field.help}</span>}</span>
        </label>
        {field.error && <p className="mt-1 text-sm text-red-700">{field.error}</p>}
      </div>
    )
  }
  const wide = ['textarea', 'richtext', 'file', 'files', 'radio', 'checkboxes', 'multiselect'].includes(field.kind)
  return (
    <Field label={<>{field.label}{!field.required && !/optional/i.test(field.label) && <span className="font-normal text-stone-500"> (optional)</span>}</>} error={field.error} hint={field.help} id={id}
      className={wide || !half ? 'sm:col-span-2' : ''}>
      <FieldControl field={field} value={value} file={file} onValue={onValue} onFile={onFile} id={id} />
    </Field>
  )
}

export function useFormState(fields) {
  const [values, setValues] = useState(() => initialValues(fields))
  const [files, setFiles] = useState({})
  const key = useMemo(() => JSON.stringify(fields.map((f) => [f.name, f.value, f.error])), [fields])
  // After a failed submit the server sends back what was typed; files the member
  // chose are still good, so they are kept rather than asked for again.
  useEffect(() => { setValues(initialValues(fields)) }, [key]) // eslint-disable-line react-hooks/exhaustive-deps
  return [values, setValues, files, setFiles]
}

export function FormFields({ schema, state, columns = 2 }) {
  const [values, setValues, files, setFiles] = state
  return (
    <div className={cx('grid gap-5', columns === 2 && 'sm:grid-cols-2')}>
      {schema.fields.map((f) => (
        <FieldRow key={f.name} field={f} value={values[f.name]} file={files[f.name]} half={columns === 2}
          onValue={(v) => setValues((d) => ({ ...d, [f.name]: v }))} onFile={(v) => setFiles((d) => ({ ...d, [f.name]: v }))} />
      ))}
    </div>
  )
}

export function appendField(fd, name, field, value, file) {
  if (field.kind === 'file' || field.kind === 'files') {
    if (file === CLEAR) fd.append(`${name}-clear`, 'on')
    else if (Array.isArray(file)) file.forEach((x) => fd.append(name, x))
    else if (file) fd.append(name, file)
  } else if (field.kind === 'checkbox') {
    if (value) fd.append(name, 'on')
  } else if (Array.isArray(value)) {
    value.forEach((v) => fd.append(name, v))
  } else {
    fd.append(name, value ?? '')
  }
}

export function useFormsetState(fs) {
  const toRow = (row, i, existing) => ({
    key: `${i}-${Math.random()}`,
    existing,
    deleted: false,
    fields: row.fields.map((f) => ({ ...f, short: shortName(f.name, fs.prefix) })),
    values: Object.fromEntries(row.fields.map((f) => [shortName(f.name, fs.prefix), f.value])),
    files: {},
  })
  const build = () => fs.rows.map((row, i) => toRow(row, i, i < fs.initial))
  const [rows, setRows] = useState(build)
  const key = JSON.stringify(fs.rows.map((r) => r.fields.map((f) => [f.name, f.value, f.error])))
  useEffect(() => {
    setRows((current) => build().map((row, i) => ({ ...row, files: current[i]?.files || {} })))
  }, [key]) // eslint-disable-line react-hooks/exhaustive-deps
  const add = () => setRows((r) => [...r, toRow(fs.empty, r.length, false)])
  return [rows, setRows, add]
}

export function FormsetFields({ fs, state, title, itemLabel = 'entry', rowHeaders, fixedRows, allowEmpty }) {
  const [rows, setRows, add] = state
  const live = rows.filter((r) => !r.deleted).length
  const update = (i, change) => setRows((list) => list.map((r, j) => (j === i ? { ...r, ...change } : r)))
  return (
    <div className="space-y-4">
      {title && <h3 className="font-bold">{title}</h3>}
      {fs.error && <Alert tone="error">{fs.error}</Alert>}
      {rows.map((row, i) => (row.deleted ? (
        <div key={row.key} className="flex items-center justify-between rounded-2xl bg-stone-50 px-4 py-3 text-sm text-stone-500">
          <span className="line-through">Removed {itemLabel}</span>
          <button type="button" onClick={() => update(i, { deleted: false })} className="inline-flex items-center gap-1 font-semibold text-brand-700"><Undo2 className="size-4" />Undo</button>
        </div>
      ) : (
        <div key={row.key} className="rounded-2xl p-4 ring-1 ring-line">
          <div className="mb-3 flex items-start justify-between gap-3">
            {rowHeaders?.[i] ? (
              <span className="min-w-0">
                <span className="block truncate text-sm font-semibold">{rowHeaders[i].title}</span>
                <span className="block text-xs text-stone-500">{rowHeaders[i].meta}{rowHeaders[i].url && <> · <a href={rowHeaders[i].url} className="font-semibold text-brand-700 hover:underline">Edit in full</a></>}</span>
              </span>
            ) : <span className="text-xs font-bold tracking-wider text-stone-500 uppercase">{itemLabel} {i + 1}</span>}
            {(fs.canDelete || !row.existing) && (fixedRows || live > (allowEmpty ? 0 : Math.max(fs.min || 0, 1))) && (
              <button type="button" onClick={() => (row.existing ? update(i, { deleted: true }) : setRows((list) => list.filter((_, j) => j !== i)))}
                className="inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-sm font-semibold text-red-700 hover:bg-red-50"><Trash2 className="size-4" />{fixedRows ? 'Discard' : 'Remove'}</button>
            )}
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            {row.fields.filter((f) => f.short !== 'DELETE').map((f) => (
              <FieldRow key={f.short} field={f} value={row.values[f.short]} file={row.files[f.short]} half
                onValue={(v) => update(i, { values: { ...row.values, [f.short]: v } })}
                onFile={(v) => update(i, { files: { ...row.files, [f.short]: v } })} />
            ))}
          </div>
        </div>
      )))}
      {!fixedRows && live < (fs.max || 1000) && (
        <button type="button" onClick={add} className="flex w-full items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-stone-300 py-3.5 text-sm font-semibold text-stone-600 transition hover:border-brand-400 hover:text-brand-700">
          <Plus className="size-4" />Add {itemLabel}
        </button>
      )}
    </div>
  )
}

export function appendFormset(fd, fs, rows) {
  const ordered = [...rows.filter((r) => r.existing), ...rows.filter((r) => !r.existing && !r.deleted)]
  fd.append(`${fs.prefix}-TOTAL_FORMS`, ordered.length)
  fd.append(`${fs.prefix}-INITIAL_FORMS`, fs.initial)
  fd.append(`${fs.prefix}-MIN_NUM_FORMS`, fs.min || 0)
  fd.append(`${fs.prefix}-MAX_NUM_FORMS`, fs.max || 1000)
  ordered.forEach((row, i) => {
    row.fields.forEach((f) => {
      if (f.short === 'DELETE') return
      appendField(fd, `${fs.prefix}-${i}-${f.short}`, f, row.values[f.short], row.files[f.short])
    })
    if (row.deleted) fd.append(`${fs.prefix}-${i}-DELETE`, 'on')
  })
}

function Part({ part, state }) {
  if (part.formset) return <FormsetFields fs={part.formset} state={state} title={part.title} itemLabel={part.itemLabel} rowHeaders={part.rowHeaders} fixedRows={part.fixedRows} />
  return (
    <div className="space-y-4">
      {part.title && <h3 className="font-bold">{part.title}</h3>}
      {part.form.error && <Alert tone="error">{part.form.error}</Alert>}
      <FormFields schema={part.form} state={state} columns={part.columns ?? 2} />
    </div>
  )
}

function PartState({ part, children }) {
  const formState = useFormState(part.form ? part.form.fields : [])
  const formsetState = useFormsetState(part.formset || { prefix: '', rows: [], empty: { fields: [] }, initial: 0 })
  return children(part.formset ? formsetState : formState)
}

/* A whole form: one or more parts (plain forms or formsets), posted together. */
export default function DjangoForm({ action, parts, submit = 'Save', secondary, extra = {}, method = 'inertia', danger, confirm, className, onSuccess, alternate }) {
  const [busy, setBusy] = useState(false)
  const states = []
  const send = (e) => {
    e.preventDefault()
    if (confirm && !window.confirm(confirm)) return
    const fd = new FormData()
    Object.entries(extra).forEach(([k, v]) => fd.append(k, v))
    // A second submit button (e.g. "Save and add another") says which one was pressed.
    const pressed = e.nativeEvent?.submitter
    if (pressed?.name) fd.append(pressed.name, pressed.value || '1')
    parts.forEach((part, i) => {
      const state = states[i]
      if (part.formset) appendFormset(fd, part.formset, state[0])
      else {
        const [values, , files] = state
        part.form.fields.forEach((f) => appendField(fd, f.name, f, values[f.name], files[f.name]))
      }
    })
    router.post(action, fd, { forceFormData: true, preserveScroll: method === 'stay', onStart: () => setBusy(true), onFinish: () => setBusy(false), onSuccess })
  }
  return (
    <form onSubmit={send} noValidate className={cx('space-y-8', className)}>
      {parts.map((part, i) => (
        <PartState key={i} part={part}>
          {(state) => { states[i] = state; return <Part part={part} state={state} /> }}
        </PartState>
      ))}
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" disabled={busy} className={danger ? 'bg-red-600 shadow-none hover:bg-red-700' : ''}>{busy ? 'Please wait…' : submit}</Button>
        {alternate && <Button type="submit" name={alternate.name} value="1" variant="secondary" disabled={busy}>{alternate.label}</Button>}
        {secondary}
      </div>
    </form>
  )
}
