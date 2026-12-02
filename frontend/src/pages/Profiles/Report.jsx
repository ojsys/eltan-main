import { Head, useForm } from '@inertiajs/react'
import { Flag } from 'lucide-react'
import { Alert, Button, ButtonLink, Card, Container, Field, cx } from '../../components/ui'

export default function Report({ what, excerpt, reasons, values, next, cancelUrl }) {
  const form = useForm(values)
  const submit = (e) => {
    e.preventDefault()
    form.post(window.location.pathname + (next ? `?next=${encodeURIComponent(next)}` : ''), { forceFormData: true })
  }
  return (
    <>
      <Head title="Report" />
      <Container size="md" className="py-10 sm:py-14">
        <Card className="p-6 sm:p-8">
          <span className="grid size-12 place-items-center rounded-2xl bg-red-50 text-red-600"><Flag className="size-6" aria-hidden /></span>
          <h1 className="mt-4 text-2xl font-extrabold tracking-tight">Report {what}</h1>
          <p className="mt-1 text-stone-600">An ELTAN admin will review it. The member is not told who reported them.</p>
          {excerpt && <blockquote className="mt-5 rounded-2xl bg-stone-50 p-4 text-sm whitespace-pre-line text-stone-700 ring-1 ring-line">{excerpt}</blockquote>}
          <form onSubmit={submit} className="mt-6 space-y-5" noValidate>
            {form.errors.__all__ && <Alert tone="error">{form.errors.__all__}</Alert>}
            <fieldset>
              <legend className="mb-2 text-sm font-semibold">Why are you reporting this?</legend>
              <div className="grid gap-2">
                {reasons.map((r) => (
                  <label key={r.value} className={cx('flex cursor-pointer items-center gap-3 rounded-xl px-4 py-3 ring-1 transition',
                    form.data.reason === r.value ? 'bg-brand-50 ring-brand-400' : 'ring-line hover:bg-stone-50')}>
                    <input type="radio" name="reason" value={r.value} checked={form.data.reason === r.value} onChange={() => form.setData('reason', r.value)} className="accent-brand-500" />
                    <span className="text-sm font-medium">{r.label}</span>
                  </label>
                ))}
              </div>
              {form.errors.reason && <p className="mt-1.5 text-sm text-red-700">{form.errors.reason}</p>}
            </fieldset>
            <Field label="Anything else we should know? (optional)" id="report-details" error={form.errors.details}>
              <textarea id="report-details" rows={3} value={form.data.details} onChange={(e) => form.setData('details', e.target.value)}
                className="block w-full rounded-xl border-0 px-3.5 py-2.5 ring-1 ring-stone-300 ring-inset focus:ring-2 focus:ring-brand-500 focus:outline-none" />
            </Field>
            <div className="flex gap-2">
              <Button type="submit" disabled={!form.data.reason || form.processing}>Send report</Button>
              <ButtonLink href={cancelUrl} variant="secondary">Cancel</ButtonLink>
            </div>
          </form>
        </Card>
      </Container>
    </>
  )
}
