import { Head, useForm } from '@inertiajs/react'
import { Ban, ChevronLeft, EyeOff, Globe, Hourglass, MessageSquare, ShieldCheck, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { AppLink } from '../../lib/links'
import { formatDate } from '../../lib/format'
import { postForm } from '../../lib/http'
import { Alert, Button, ButtonLink, Card, Container, Field } from '../../components/ui'

export default function Privacy({ errors, published, profileUrl, pending, confirmLabel, reason, messaging }) {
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

        <MessagingSettings messaging={messaging} />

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

function MessagingSettings({ messaging }) {
  const [privacy, setPrivacy] = useState(messaging.privacy)
  const [emails, setEmails] = useState(messaging.emails)
  const save = (e) => {
    e.preventDefault()
    postForm('/members/me/privacy/', { section: 'messaging', message_privacy: privacy, message_emails: emails ? '1' : '0' })
  }
  return (
    <Card id="messaging" className="scroll-mt-24 p-6">
      <h2 className="flex items-center gap-2 font-bold"><MessageSquare className="size-5 text-brand-500" aria-hidden />Messaging</h2>
      <form onSubmit={save} className="mt-4 space-y-5">
        <fieldset>
          <legend className="text-sm font-semibold">Who can start a conversation with you</legend>
          <div className="mt-2 grid gap-2 sm:grid-cols-2">
            {messaging.choices.map((c) => (
              <label key={c.value} className="flex cursor-pointer items-center gap-3 rounded-xl px-4 py-3 ring-1 ring-line has-checked:bg-brand-50 has-checked:ring-brand-400">
                <input type="radio" name="message_privacy" value={c.value} checked={privacy === c.value} onChange={() => setPrivacy(c.value)} className="accent-brand-600" />
                <span className="text-sm font-semibold">{c.label}</span>
              </label>
            ))}
          </div>
          <p className="mt-2 text-xs text-stone-500">People you are already talking to can always reply.</p>
        </fieldset>
        <label className="flex cursor-pointer items-start gap-3">
          <input type="checkbox" checked={emails} onChange={(e) => setEmails(e.target.checked)} className="mt-1 accent-brand-600" />
          <span className="text-sm"><span className="font-semibold">Email me when I have a new message</span><br /><span className="text-stone-500">Once per conversation until you read it, never for every message.</span></span>
        </label>
        <Button type="submit" variant="secondary">Save messaging settings</Button>
      </form>
      {messaging.blocked.length > 0 && (
        <div className="mt-6 border-t border-line pt-5">
          <h3 className="flex items-center gap-2 text-sm font-bold"><Ban className="size-4 text-stone-500" aria-hidden />People you have blocked</h3>
          <ul className="mt-2 divide-y divide-line">
            {messaging.blocked.map((b) => (
              <li key={b.unblockUrl} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                <span>{b.name}</span>
                <Button size="sm" variant="ghost" onClick={() => postForm(b.unblockUrl, { unblock: '1', next: '/members/me/privacy/' })}>Unblock</Button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Card>
  )
}
