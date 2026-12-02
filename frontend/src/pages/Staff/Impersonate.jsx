import { Head } from '@inertiajs/react'
import { LogIn, UserCog } from 'lucide-react'
import { csrfToken } from '../../lib/csrf'
import { formatDate } from '../../lib/format'
import { Button, ButtonLink, Card, Container, Eyebrow } from '../../components/ui'

const STEPS = [
  'You will see the site exactly as this member sees it.',
  'Anything you change is saved as this member.',
  'A red banner stays on screen until you stop. Your own session waits behind it.',
  'This is recorded against your account, with the time and your IP address.',
  'It ends by itself after an hour if you forget to stop.',
]

/*
 * A native form, not an Inertia visit: the switch must end in a full page load,
 * because that is where the red "you are signed in as…" banner is painted.
 */
export default function Impersonate({ target, action, cancelUrl }) {
  return (
    <>
      <Head title={`Sign in as ${target.email}`} />
      <Container size="md" className="py-10">
        <Eyebrow className="mb-2">Staff tools</Eyebrow>
        <h1 className="text-3xl font-extrabold tracking-tight">Sign in as a member</h1>
        <p className="mt-1 text-stone-600">Confirm before you take over this account’s view of the site.</p>
        <Card className="mt-6 p-6 sm:p-8">
          <div className="flex items-center gap-4">
            <span className="grid size-14 place-items-center rounded-full bg-red-50 text-red-700"><UserCog className="size-7" aria-hidden /></span>
            <div><p className="text-lg font-bold">{target.name || target.email}</p><p className="text-sm text-stone-500">{target.email}</p></div>
          </div>
          <dl className="mt-6 grid gap-3 text-sm sm:grid-cols-3">
            <div><dt className="text-stone-500">ELTAN number</dt><dd className="font-semibold">{target.eltanNumber || 'Not assigned'}</dd></div>
            <div><dt className="text-stone-500">Joined</dt><dd className="font-semibold">{formatDate(target.joined)}</dd></div>
            <div><dt className="text-stone-500">Last login</dt><dd className="font-semibold">{target.lastLogin ? formatDate(target.lastLogin) : 'Never'}</dd></div>
          </dl>
          <h2 className="mt-8 font-bold">What happens next</h2>
          <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm text-stone-600">{STEPS.map((s) => <li key={s}>{s}</li>)}</ul>
          <form method="post" action={action} className="mt-8 flex flex-wrap gap-2">
            <input type="hidden" name="csrfmiddlewaretoken" value={csrfToken()} />
            <Button type="submit" className="bg-red-600 shadow-none hover:bg-red-700"><LogIn className="size-4" aria-hidden />Sign in as this member</Button>
            <ButtonLink href={cancelUrl} variant="secondary">Cancel</ButtonLink>
          </form>
        </Card>
      </Container>
    </>
  )
}
