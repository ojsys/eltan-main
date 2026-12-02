import { Head, useForm } from '@inertiajs/react'
import { ArrowRight, Lock, Mail, Phone } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { Alert, Button, Input, Select } from '../../components/ui'
import { withAuthLayout } from '../../layouts/AuthLayout'

export default function Register({ values, genders, states, passwordHelp }) {
  const form = useForm({ ...values, password1: '', password2: '' })
  const field = (name) => ({
    value: form.data[name],
    onChange: (e) => form.setData(name, e.target.value),
    error: form.errors[name],
  })

  const submit = (event) => {
    event.preventDefault()
    form.post('/accounts/register/', {
      forceFormData: true,
      onError: () => window.scrollTo({ top: 0, behavior: 'smooth' }),
      onFinish: () => form.reset('password1', 'password2'),
    })
  }

  const hasErrors = Object.keys(form.errors).length > 0

  return (
    <>
      <Head title="Join ELTAN" />
      <h1 className="text-3xl font-extrabold tracking-tight">Join ELTAN</h1>
      <p className="mt-2 text-stone-600">Create your account. You’ll choose a membership next.</p>

      {hasErrors && (
        <Alert tone="error" className="mt-6">
          {form.errors.__all__ || 'Please check the highlighted fields.'}
        </Alert>
      )}

      <form onSubmit={submit} className="mt-8 space-y-5" noValidate>
        <div className="grid gap-5 sm:grid-cols-2">
          <Input label="First name" autoComplete="given-name" required {...field('first_name')} />
          <Input label="Last name" autoComplete="family-name" required {...field('last_name')} />
        </div>
        <Input label="Email address" type="email" autoComplete="email" icon={Mail} required {...field('email')} />
        <Input label="Phone number" type="tel" autoComplete="tel" icon={Phone} required placeholder="0803 000 0000" {...field('phone_number')} />
        <div className="grid gap-5 sm:grid-cols-2">
          <Select label="Gender" options={genders} placeholder="Choose…" required {...field('gender')} />
          <Select label="State chapter" options={states} placeholder="Choose…" required {...field('state')} />
        </div>
        <Input label="Password" type="password" autoComplete="new-password" icon={Lock} required {...field('password1')}
          hint={passwordHelp.length ? 'At least 8 characters, not too common and not all numbers.' : undefined} />
        <Input label="Confirm password" type="password" autoComplete="new-password" icon={Lock} required {...field('password2')} />
        <p className="text-sm text-stone-500">By creating an account you agree to ELTAN’s terms of membership.</p>
        <Button type="submit" size="lg" className="w-full" disabled={form.processing}>
          {form.processing ? 'Creating your account…' : <>Create account <ArrowRight className="size-4.5" aria-hidden /></>}
        </Button>
      </form>

      <p className="mt-8 text-center text-sm text-stone-600">
        Already a member? <AppLink href="/accounts/login/" className="font-semibold text-brand-700 hover:underline">Sign in</AppLink>
      </p>
    </>
  )
}

Register.layout = withAuthLayout
