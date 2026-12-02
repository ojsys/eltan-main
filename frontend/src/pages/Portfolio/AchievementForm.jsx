import { useState } from 'react'
import { Head, router, useForm } from '@inertiajs/react'
import { ChevronLeft, FileCheck2, Paperclip, Trash2, Upload } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { Alert, Button, ButtonLink, Card, Container, Field, Input, Select, cx } from '../../components/ui'

export default function AchievementForm({ values, categories, help, editing }) {
  const form = useForm({ ...values, evidence: null })
  const [fileName, setFileName] = useState('')
  const [confirming, setConfirming] = useState(false)
  const action = editing ? `/portfolio/${editing.id}/edit/` : '/portfolio/add/'
  const field = (name) => ({ value: form.data[name] ?? '', onChange: (e) => form.setData(name, e.target.value), error: form.errors[name], hint: help[name] })

  const submit = (event) => {
    event.preventDefault()
    form.transform((data) => {
      const { evidence, is_public: isPublic, ...rest } = data
      return { ...rest, ...(evidence ? { evidence } : {}), ...(isPublic ? { is_public: 'on' } : {}) }
    })
    form.post(action, { forceFormData: true })
  }

  const remove = () => router.post(editing.deleteUrl)
  const hasErrors = Object.keys(form.errors).length > 0

  return (
    <>
      <Head title={editing ? 'Edit entry' : 'Add an achievement'} />
      <section className="border-b border-line bg-white">
        <Container size="md" className="py-8 sm:py-10">
          <AppLink href="/portfolio/" className="inline-flex items-center gap-1 text-sm font-semibold text-stone-500 hover:text-brand-700">
            <ChevronLeft className="size-4" aria-hidden />Portfolio
          </AppLink>
          <h1 className="mt-3 text-3xl font-extrabold tracking-tight">{editing ? 'Edit entry' : 'Add an achievement'}</h1>
          <p className="mt-1.5 text-stone-600">Record professional development done outside ELTAN. It is shown as self-reported.</p>
        </Container>
      </section>

      <Container size="md" className="py-10">
        {hasErrors && <Alert tone="error" className="mb-6">{form.errors.__all__ || 'Please check the highlighted fields.'}</Alert>}
        <form onSubmit={submit} noValidate className="space-y-6">
          <Card className="space-y-5 p-6">
            <Input label="Title" required placeholder="e.g. TESOL Certificate" {...field('title')} />
            <div className="grid gap-5 sm:grid-cols-2">
              <Select label="Type" options={categories} {...field('category')} />
              <Input label="Date" type="date" required {...field('completed_on')} />
              <Input label="Provider" placeholder="Who ran or awarded it" {...field('provider')} />
              <Input label="CPD hours" type="number" min="0" step="0.5" inputMode="decimal" {...field('cpd_hours')} />
            </div>
            <Field label="Description" id="ach-description" error={form.errors.description} hint={help.description}>
              <textarea id="ach-description" rows={4} value={form.data.description} onChange={(e) => form.setData('description', e.target.value)}
                className="block w-full rounded-xl border-0 px-3.5 py-2.5 ring-1 ring-stone-300 ring-inset focus:ring-2 focus:ring-brand-500 focus:outline-none" />
            </Field>
            <Input label="Credential link" type="url" placeholder="https://" {...field('credential_url')} />
          </Card>

          <Card className="space-y-5 p-6">
            <div>
              <p className="mb-1.5 text-sm font-semibold text-stone-800">Evidence <span className="font-normal text-stone-500">(optional)</span></p>
              {editing?.evidence && !fileName && (
                <p className="mb-2 flex items-center gap-1.5 text-sm text-stone-600"><Paperclip className="size-4" aria-hidden />Current file: <a href={editing.evidenceUrl} className="font-semibold text-brand-700 hover:underline">{editing.evidence}</a></p>
              )}
              <label className={cx('flex cursor-pointer items-center gap-4 rounded-2xl border-2 border-dashed p-4 transition hover:border-brand-400',
                fileName ? 'border-emerald-300 bg-emerald-50/50' : form.errors.evidence ? 'border-red-300' : 'border-stone-300')}>
                <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-stone-100 text-stone-500">{fileName ? <FileCheck2 className="size-5 text-emerald-600" /> : <Upload className="size-5" />}</span>
                <span className="min-w-0">
                  <span className="block truncate text-sm font-semibold">{fileName || (editing?.evidence ? 'Replace the file' : 'Choose a file')}</span>
                  <span className="block text-xs text-stone-500">{help.evidence || 'A certificate or letter, up to 5 MB'}</span>
                </span>
                <input type="file" className="sr-only" onChange={(e) => { const f = e.target.files?.[0]; form.setData('evidence', f || null); setFileName(f?.name || '') }} />
              </label>
              {form.errors.evidence && <p className="mt-1.5 text-sm text-red-700">{form.errors.evidence}</p>}
            </div>
            <label className="flex cursor-pointer items-start gap-3">
              <input type="checkbox" checked={!!form.data.is_public} onChange={(e) => form.setData('is_public', e.target.checked)}
                className="mt-0.5 size-5 rounded accent-brand-500" />
              <span><span className="block text-sm font-semibold">Show on my shared portfolio</span><span className="block text-sm text-stone-500">{help.is_public}</span></span>
            </label>
          </Card>

          <div className="flex flex-col-reverse gap-3 sm:flex-row sm:items-center sm:justify-between">
            {editing ? (
              confirming ? (
                <span className="flex items-center gap-2 text-sm">
                  Remove this entry?
                  <Button type="button" size="sm" className="bg-red-600 shadow-none hover:bg-red-700" onClick={remove}>Remove</Button>
                  <Button type="button" size="sm" variant="ghost" onClick={() => setConfirming(false)}>Keep</Button>
                </span>
              ) : (
                <Button type="button" variant="ghost" className="text-red-700 hover:bg-red-50" onClick={() => setConfirming(true)}><Trash2 className="size-4" aria-hidden />Remove entry</Button>
              )
            ) : <span />}
            <div className="flex gap-2">
              <ButtonLink href="/portfolio/" variant="secondary">Cancel</ButtonLink>
              <Button type="submit" disabled={form.processing}>{form.processing ? 'Saving…' : 'Save'}</Button>
            </div>
          </div>
        </form>
      </Container>
    </>
  )
}
