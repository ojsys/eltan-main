import { Head, router } from '@inertiajs/react'
import { CircleCheck, LogIn, LogOut, Mail, UserPlus, Users } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { Badge, Button, ButtonLink, Card, Container, Html } from '../../components/ui'
import { SigCover } from './List'

function Person({ p }) {
  const face = p.photo ? <img src={p.photo} alt="" className="size-10 rounded-full object-cover" />
    : <span className="grid size-10 place-items-center rounded-full bg-brand-100 text-sm font-bold text-brand-800">{p.initials}</span>
  const body = <><span className="shrink-0">{face}</span><span className="min-w-0"><span className="block truncate font-semibold">{p.name}</span>{p.headline && <span className="block truncate text-xs text-stone-500">{p.headline}</span>}</span></>
  return p.url ? <AppLink href={p.url} className="flex items-center gap-3 rounded-xl p-2 hover:bg-stone-50">{body}</AppLink> : <div className="flex items-center gap-3 p-2">{body}</div>
}

export default function Detail({ sig, members, signedIn, urls }) {
  const post = (url) => router.post(url, {}, { preserveScroll: true })
  return (
    <>
      <Head title={sig.title} />
      <section className="relative">
        <SigCover sig={sig} className="h-56 sm:h-72" />
        <div aria-hidden className="absolute inset-0 bg-gradient-to-t from-ink/80 to-transparent" />
        <Container className="absolute inset-x-0 bottom-0 pb-8 text-white">
          <AppLink href={urls.all} className="text-sm font-semibold text-white/75 hover:text-white">← All groups</AppLink>
          <h1 className="mt-2 text-3xl font-extrabold tracking-tight text-balance sm:text-4xl">{sig.title}</h1>
          <p className="mt-1 flex items-center gap-1.5 text-white/80"><Users className="size-4" aria-hidden />{sig.members} member{sig.members === 1 ? '' : 's'}{sig.moderator && <> · Moderated by {sig.moderator.name}</>}</p>
        </Container>
      </section>
      <Container className="grid gap-8 py-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0">
          <Card className="p-6 sm:p-8"><Html html={sig.description} /></Card>
          {signedIn && (
            <section className="mt-8">
              <h2 className="text-lg font-bold">Members <span className="text-stone-400">{members.length}</span></h2>
              {members.length ? <Card className="mt-3 grid gap-1 p-3 sm:grid-cols-2">{members.map((m, i) => <Person key={m.url || `${m.name}-${i}`} p={m} />)}</Card>
                : <p className="mt-2 text-stone-500">No one has joined yet. Be the first.</p>}
            </section>
          )}
        </div>
        <aside className="space-y-4">
          <Card className="p-5">
            {!signedIn ? (
              <>
                <p className="font-bold">Join this group</p>
                <p className="mt-1 text-sm text-stone-600">Sign in to join and to see who else belongs.</p>
                <ButtonLink href={urls.login} className="mt-4 w-full"><LogIn className="size-4" aria-hidden />Sign in to join</ButtonLink>
              </>
            ) : sig.joined ? (
              <>
                <Badge tone="live"><CircleCheck className="size-3" aria-hidden />You are a member</Badge>
                <Button variant="ghost" size="sm" className="mt-3 w-full text-stone-600" onClick={() => post(urls.leave)}><LogOut className="size-4" aria-hidden />Leave group</Button>
              </>
            ) : sig.active ? (
              <>
                <p className="font-bold">Join this group</p>
                <p className="mt-1 text-sm text-stone-600">Members are listed here, and the moderator can reach you about the group’s activities.</p>
                <Button className="mt-4 w-full" onClick={() => post(urls.join)}><UserPlus className="size-4" aria-hidden />Join group</Button>
              </>
            ) : <p className="text-sm text-stone-600">This group is not taking new members.</p>}
          </Card>
          {sig.moderator && (
            <Card className="p-5">
              <p className="text-xs font-bold tracking-wide text-stone-500 uppercase">Moderator</p>
              {sig.moderator.profile ? <div className="-mx-2 mt-1"><Person p={sig.moderator.profile} /></div> : <p className="mt-2 font-semibold">{sig.moderator.name}</p>}
              {sig.moderator.email && <a href={`mailto:${sig.moderator.email}`} className="mt-2 inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline"><Mail className="size-4" aria-hidden />{sig.moderator.email}</a>}
            </Card>
          )}
        </aside>
      </Container>
    </>
  )
}
