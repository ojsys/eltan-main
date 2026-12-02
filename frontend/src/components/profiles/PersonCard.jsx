import { CircleCheck, Clock, MapPin, School, UserPlus, UserRoundCheck } from 'lucide-react'
import { postForm } from '../../lib/http'
import { Button, ButtonLink, Card } from '../ui'
import Avatar from './Avatar'

/* A member as a card: directory results and "people you may know". */
export default function PersonCard({ person, canConnect }) {
  const here = typeof window !== 'undefined' ? window.location.pathname + window.location.search : ''
  let action
  if (person.isMe) action = <ButtonLink href={person.url} variant="secondary" size="sm" className="w-full">You</ButtonLink>
  else if (person.connection === 'connected') action = <ButtonLink href={person.url} variant="secondary" size="sm" className="w-full"><UserRoundCheck className="size-4" aria-hidden />Connected</ButtonLink>
  else if (person.connection === 'sent') action = <span className="inline-flex h-9 w-full items-center justify-center gap-1.5 rounded-full bg-stone-100 text-sm font-semibold text-stone-500"><Clock className="size-4" aria-hidden />Pending</span>
  else if (person.connection === 'received') action = <Button size="sm" className="w-full" onClick={() => postForm(`/members/connections/${person.connectionId}/respond/`, { accept: '1', next: here })}><CircleCheck className="size-4" aria-hidden />Accept</Button>
  else if (canConnect) action = <Button size="sm" variant="secondary" className="w-full ring-brand-300 text-brand-800 hover:bg-brand-50" onClick={() => postForm(`/members/${person.username}/connect/`, { next: here })}><UserPlus className="size-4" aria-hidden />Connect</Button>
  else action = <ButtonLink href={person.url} variant="secondary" size="sm" className="w-full">View profile</ButtonLink>

  return (
    <Card as="article" className="group relative flex flex-col items-center overflow-hidden pb-4 text-center transition hover:-translate-y-0.5 hover:shadow-[var(--shadow-lift)]">
      <div className="h-14 self-stretch bg-cover bg-center" style={{ backgroundImage: person.cover ? `url(${person.cover})` : 'radial-gradient(120% 160% at 100% 0%, #E67918 0%, rgba(230,121,24,0) 60%), linear-gradient(120deg,#1A1A1A,#7A3D08)' }} />
      <Avatar person={person} size="lg" ring className="-mt-8" />
      <h3 className="mt-2 px-4 leading-snug font-bold"><a href={person.url} className="after:absolute after:inset-0 hover:underline">{person.name}</a></h3>
      <p className="mt-1 line-clamp-2 min-h-[2.5em] px-4 text-xs text-stone-500">{person.headline || 'ELTAN member'}</p>
      {(person.institution || person.state) && (
        <div className="mt-2 space-y-0.5 px-4 text-xs text-stone-500">
          {person.institution && <p className="flex items-start justify-center gap-1"><School className="mt-px size-3.5 shrink-0 text-brand-500" aria-hidden /><span className="line-clamp-1">{person.institution}</span></p>}
          {person.state && <p className="flex items-center justify-center gap-1"><MapPin className="size-3.5 text-brand-500" aria-hidden />{person.state}</p>}
        </div>
      )}
      <div className="relative z-10 mt-auto w-full px-4 pt-4">{action}</div>
    </Card>
  )
}
