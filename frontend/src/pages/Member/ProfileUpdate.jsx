import { useEffect, useRef, useState } from 'react'
import { Head, useForm, usePage } from '@inertiajs/react'
import { Camera, CircleUserRound, Phone } from 'lucide-react'
import { Alert, Button, ButtonLink, Card, Container, Input, Select } from '../../components/ui'
import MemberHeader from '../../components/MemberHeader'

export default function ProfileUpdate({ values, photo, genders, states, eprofileUrl }) {
  const { auth } = usePage().props
  const form = useForm({ ...values, profile_pic: null })
  const [preview, setPreview] = useState(photo)
  const fileRef = useRef(null)
  const field = (name) => ({ value: form.data[name] ?? '', onChange: (e) => form.setData(name, e.target.value), error: form.errors[name] })

  useEffect(() => () => { if (preview && preview.startsWith('blob:')) URL.revokeObjectURL(preview) }, [preview])

  const pick = (event) => {
    const file = event.target.files?.[0]
    if (!file) return
    form.setData('profile_pic', file)
    setPreview(URL.createObjectURL(file))
  }

  const submit = (event) => {
    event.preventDefault()
    const { profile_pic: pic, ...rest } = form.data
    form.transform(() => (pic ? { ...rest, profile_pic: pic } : rest))
    form.post('/profile/update/', { forceFormData: true })
  }

  const hasErrors = Object.keys(form.errors).length > 0

  return (
    <>
      <Head title="Update your details" />
      <MemberHeader title="Update your details" intro="The contact details ELTAN holds for your membership." />
      <Container size="md" className="py-10">
        {hasErrors && <Alert tone="error" className="mb-6">{form.errors.__all__ || 'Please check the highlighted fields.'}</Alert>}
        <form onSubmit={submit} noValidate className="space-y-6">
          <Card className="flex flex-col items-center gap-5 p-6 sm:flex-row">
            <div className="relative">
              {preview
                ? <img src={preview} alt="" className="size-24 rounded-full object-cover ring-4 ring-brand-50" />
                : <span className="grid size-24 place-items-center rounded-full bg-gradient-to-br from-brand-400 to-brand-600 text-2xl font-extrabold text-white">{auth.user?.initials}</span>}
              <button type="button" onClick={() => fileRef.current?.click()} aria-label="Change photo"
                className="absolute -right-1 -bottom-1 grid size-9 place-items-center rounded-full bg-ink text-white ring-4 ring-white transition hover:bg-brand-600">
                <Camera className="size-4" />
              </button>
              <input ref={fileRef} type="file" accept="image/*" className="sr-only" onChange={pick} tabIndex={-1} />
            </div>
            <div className="text-center sm:text-left">
              <p className="text-lg font-bold">{auth.user?.name}</p>
              <p className="text-sm text-stone-500">{auth.user?.email}</p>
              {form.errors.profile_pic && <p className="mt-1 text-sm text-red-700">{form.errors.profile_pic}</p>}
            </div>
          </Card>

          <Card className="space-y-5 p-6">
            <h2 className="font-bold">Personal</h2>
            <div className="grid gap-5 sm:grid-cols-2">
              <Select label="Gender" options={genders} placeholder="Choose…" {...field('gender')} />
              <Input label="Date of birth" type="date" {...field('date_of_birth')} />
            </div>
            <Input label="Phone number" type="tel" autoComplete="tel" icon={Phone} {...field('phone_number')} />
          </Card>

          <Card className="space-y-5 p-6">
            <h2 className="font-bold">Address</h2>
            <Input label="Address" autoComplete="street-address" {...field('address')} />
            <div className="grid gap-5 sm:grid-cols-2">
              <Input label="City" autoComplete="address-level2" {...field('city')} />
              <Select label="State chapter" options={states} placeholder="Choose…" {...field('state')} />
              <Input label="Postcode" autoComplete="postal-code" {...field('zip_code')} />
              <Input label="Country" autoComplete="country-name" {...field('country')} />
            </div>
          </Card>

          <div className="flex flex-col-reverse items-stretch gap-3 sm:flex-row sm:items-center sm:justify-between">
            <ButtonLink href={eprofileUrl} variant="ghost"><CircleUserRound className="size-4" aria-hidden />Edit your public eProfile instead</ButtonLink>
            <div className="flex gap-2">
              <ButtonLink href="/dash/" variant="secondary">Cancel</ButtonLink>
              <Button type="submit" disabled={form.processing}>{form.processing ? 'Saving…' : 'Save changes'}</Button>
            </div>
          </div>
        </form>
      </Container>
    </>
  )
}
