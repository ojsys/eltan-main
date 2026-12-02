import { Head, useForm } from '@inertiajs/react'
import { ChevronLeft, EyeOff, Globe, Hourglass, ShieldCheck, Trash2 } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { formatDate } from '../../lib/format'
import { postForm } from '../../lib/http'
import { Alert, Button, ButtonLink, Card, Container, Field } from '../../components/ui'

export default function Privacy({ errors, published, profileUrl, pending, confirmLabel, reason }) {
  const form = useForm({ reason, confirm: false })
  const submit = (e) => {
    e.preventDefault()
    form.transform((d) => ({ reason: d.reason, ...(d.confirm ? { confirm: 'on' } : {}) }))
    form.post('/members/me/privacy/', { forceFormData: true, preserveScroll: true })
  }
  return (
    <>
      <Head title="Privacy and account" />
      <section className="border-b border-line bg-white">
        <Container size="md" className="py-8 sm:py-10">
          <AppLink href={profileUrl} className="inline-flex items-center gap-1 text-sm font-semibold text-stone-500 hover:text-brand-700"><ChevronLeft className="size-4" aria-hidden />My profile</AppLink>
          <h1 className="mt-3 text-3xl font-extrabold tracking-tight">Privacy and account</h1>
        </Container>
      </section>
      <Container size="md" className="space-y-6 py-10">
        <Card className="p-6">
          <h2 className="flex items-center gap-2 font-bold"><ShieldCheck className="size-5 text-brand-500" aria-hidden />Who sees your profile</h2>
          <p className="mt-2 text-sm leading-relaxed text-stone-600">
            Choose who sees each part of your profile on the <a href="/members/me/edit/" className="font-semibold text-brand-700 hover:underline">edit page</a>.
            Your email and phone are private unless you change them.
          </p>
        </Card>

        <Card className="p-6">
          {published ? (
            <>
              <h2 className="flex items-center gap-2 font-bold"><EyeOff className="size-5 text-brand-500" aria-hidden />Unpublish my profile</h2>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">Unpublishing hides your profile and posts from everyone else straight away. You can publish again at any time.</p>
              <Button variant="secondary" className="mt-4" onClick={() => postForm('/members/me/publish/', { publish: '0' })}>Unpublish my profile</Button>
            </>
          ) : (
            <>
              <h2 className="flex items-center gap-2 font-bold"><Globe className="size-5 text-brand-500" aria-hidden />Your profile is not published</h2>
              <p className="mt-2 text-sm text-stone-600">Only you can see it.</p>
              <ButtonLink href={profileUrl} variant="secondary" className="mt-4">Review and publish</ButtonLink>
            </>
          )}
        </Card>

        <Card className="p-6 ring-1 ring-red-100">
          <h2 className="flex items-center gap-2 font-bold text-red-800"><Trash2 className="size-5" aria-hidden />Delete my account</h2>
          {pending ? (
            <p className="mt-3 flex items-start gap-2 rounded-xl bg-amber-50 p-4 text-sm text-amber-950"><Hourglass className="mt-0.5 size-4 shrink-0" aria-hidden />
              You asked for your account to be deleted on {formatDate(pending, { day: 'numeric', month: 'long', year: 'numeric' })}. ELTAN will confirm by email when it is done.</p>
          ) : (
            <form onSubmit={submit} className="mt-2 space-y-4" noValidate>
              <p className="text-sm leading-relaxed text-stone-600">Under the Nigeria Data Protection Act 2023 you can ask ELTAN to delete your personal data. Certificates already issued to you will no longer be verifiable.</p>
              {Object.keys(form.errors).length > 0 && <Alert tone="error">{form.errors.confirm || form.errors.__all__ || 'Please check the form.'}</Alert>}
              <Field label="Why are you leaving? (optional)" id="del-reason">
                <textarea id="del-reason" rows={3} maxLength={1000} value={form.data.reason} onChange={(e) => form.setData('reason', e.target.value)}
                  className="block w-full rounded-xl border-0 px-3.5 py-2.5 ring-1 ring-stone-300 ring-inset focus:ring-2 focus:ring-brand-500 focus:outline-none" />
              </Field>
              <label className="flex cursor-pointer items-start gap-3 text-sm">
                <input type="checkbox" checked={form.data.confirm} onChange={(e) => form.setData('confirm', e.target.checked)} className="mt-0.5 size-5 accent-red-600" />
                <span>{confirmLabel}</span>
              </label>
              <Button type="submit" disabled={!form.data.confirm || form.processing} className="bg-red-600 shadow-none hover:bg-red-700">Request deletion</Button>
            </form>
          )}
        </Card>
      </Container>
    </>
  )
}
