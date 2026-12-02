import { Head, useForm } from '@inertiajs/react'
import { ArrowRight, CircleCheck, KeyRound, Lock, Mail, MailCheck, TriangleAlert } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { Alert, Button, ButtonLink, Input } from '../../components/ui'
import { withAuthLayout } from '../../layouts/AuthLayout'

function Badge({ icon: Icon, tone = 'brand' }) {
  const tones = { brand: 'bg-brand-50 text-brand-600', ok: 'bg-emerald-50 text-emerald-600', warn: 'bg-amber-50 text-amber-600' }
  return <span className={`mb-6 grid size-14 place-items-center rounded-2xl ${tones[tone]}`}><Icon className="size-7" aria-hidden /></span>
}

function RequestLink({ email }) {
  const form = useForm({ email: email || '' })
  const submit = (event) => {
    event.preventDefault()
    form.post('/accounts/password_reset/', { forceFormData: true })
  }
  return (
    <>
      <Badge icon={KeyRound} />
      <h1 className="text-3xl font-extrabold tracking-tight">Forgot your password?</h1>
      <p className="mt-2 text-stone-600">Enter the email address on your account and we’ll send you a link to choose a new one.</p>
      <form onSubmit={submit} className="mt-8 space-y-5" noValidate>
        <Input label="Email address" type="email" autoComplete="email" icon={Mail} required autoFocus
          value={form.data.email} onChange={(e) => form.setData('email', e.target.value)} error={form.errors.email} />
        <Button type="submit" size="lg" className="w-full" disabled={form.processing}>
          {form.processing ? 'Sending…' : <>Send reset link <ArrowRight className="size-4.5" aria-hidden /></>}
        </Button>
      </form>
      <p className="mt-8 text-center text-sm text-stone-600">
        Remembered it? <AppLink href="/accounts/login/" className="font-semibold text-brand-700 hover:underline">Sign in</AppLink>
      </p>
    </>
  )
}

function ChooseNew() {
  const form = useForm({ new_password1: '', new_password2: '' })
  const submit = (event) => {
    event.preventDefault()
    form.post(window.location.pathname, { forceFormData: true, onFinish: () => form.reset() })
  }
  return (
    <>
      <Badge icon={Lock} />
      <h1 className="text-3xl font-extrabold tracking-tight">Choose a new password</h1>
      <p className="mt-2 text-stone-600">At least 8 characters, not too common and not all numbers.</p>
      {form.errors.__all__ && <Alert tone="error" className="mt-6">{form.errors.__all__}</Alert>}
      <form onSubmit={submit} className="mt-8 space-y-5" noValidate>
        <Input label="New password" type="password" autoComplete="new-password" icon={Lock} required autoFocus
          value={form.data.new_password1} onChange={(e) => form.setData('new_password1', e.target.value)} error={form.errors.new_password1} />
        <Input label="Confirm new password" type="password" autoComplete="new-password" icon={Lock} required
          value={form.data.new_password2} onChange={(e) => form.setData('new_password2', e.target.value)} error={form.errors.new_password2} />
        <Button type="submit" size="lg" className="w-full" disabled={form.processing}>
          {form.processing ? 'Saving…' : 'Change password'}
        </Button>
      </form>
    </>
  )
}

const MESSAGES = {
  sent: [MailCheck, 'ok', 'Check your email',
    'If an account uses that address, a link to reset your password is on its way. It can take a few minutes; check your spam folder too.'],
  invalid: [TriangleAlert, 'warn', 'That link has expired',
    'Password reset links work once and only for a short time. Ask for a new one and use it straight away.'],
  done: [CircleCheck, 'ok', 'Password changed', 'Your new password is set. You can sign in with it now.'],
}

export default function PasswordReset({ step, email }) {
  const [Icon, tone, title, body] = MESSAGES[step] || []
  return (
    <>
      <Head title={step === 'request' ? 'Reset your password' : step === 'choose' ? 'Choose a new password' : title} />
      {step === 'request' && <RequestLink email={email} />}
      {step === 'choose' && <ChooseNew />}
      {MESSAGES[step] && (
        <>
          <Badge icon={Icon} tone={tone} />
          <h1 className="text-3xl font-extrabold tracking-tight">{title}</h1>
          <p className="mt-3 leading-relaxed text-stone-600">{body}</p>
          <div className="mt-8">
            {step === 'invalid'
              ? <ButtonLink href="/accounts/password_reset/" size="lg" className="w-full">Send a new link</ButtonLink>
              : <ButtonLink href="/accounts/login/" size="lg" className="w-full">Go to sign in</ButtonLink>}
          </div>
        </>
      )}
    </>
  )
}

PasswordReset.layout = withAuthLayout
