import { useState } from 'react'
import { Head, useForm } from '@inertiajs/react'
import { ArrowRight, Eye, EyeOff, Lock, Mail } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { Alert, Button, Input } from '../../components/ui'
import { withAuthLayout } from '../../layouts/AuthLayout'

export default function Login({ email, next }) {
  const form = useForm({ username: email || '', password: '', next: next || '' })
  const [show, setShow] = useState(false)

  const submit = (event) => {
    event.preventDefault()
    form.post(window.location.pathname + window.location.search, {
      forceFormData: true,
      onFinish: () => form.reset('password'),
    })
  }

  return (
    <>
      <Head title="Sign in" />
      <h1 className="text-3xl font-extrabold tracking-tight">Welcome back</h1>
      <p className="mt-2 text-stone-600">Sign in to your ELTAN account.</p>

      {form.errors.__all__ && <Alert tone="error" className="mt-6">{form.errors.__all__}</Alert>}

      <form onSubmit={submit} className="mt-8 space-y-5" noValidate>
        <Input label="Email address" type="email" autoComplete="email" icon={Mail} required autoFocus
          value={form.data.username} onChange={(e) => form.setData('username', e.target.value)} error={form.errors.username} />
        <div>
          <div className="relative">
            <Input label="Password" type={show ? 'text' : 'password'} autoComplete="current-password" icon={Lock} required
              value={form.data.password} onChange={(e) => form.setData('password', e.target.value)} error={form.errors.password} />
            <button type="button" onClick={() => setShow((v) => !v)} aria-label={show ? 'Hide password' : 'Show password'}
              className="absolute top-[2.15rem] right-2 grid size-8 place-items-center rounded-lg text-stone-400 hover:text-stone-700">
              {show ? <EyeOff className="size-4.5" /> : <Eye className="size-4.5" />}
            </button>
          </div>
          <div className="mt-2 text-right">
            <AppLink href="/accounts/password_reset/" className="text-sm font-semibold text-brand-700 hover:underline">Forgot password?</AppLink>
          </div>
        </div>
        <Button type="submit" size="lg" className="w-full" disabled={form.processing}>
          {form.processing ? 'Signing in…' : <>Sign in <ArrowRight className="size-4.5" aria-hidden /></>}
        </Button>
      </form>

      <p className="mt-8 text-center text-sm text-stone-600">
        New to ELTAN? <AppLink href="/accounts/register/" className="font-semibold text-brand-700 hover:underline">Create an account</AppLink>
      </p>
    </>
  )
}

Login.layout = withAuthLayout
