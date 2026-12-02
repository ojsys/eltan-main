import { CalendarDays, Mail, MapPin, Phone, User } from 'lucide-react'
import { formatRange } from '../../lib/format'
import { AppLink } from '../../lib/links'
import { Card, Container, Eyebrow, cx } from '../../components/ui'

export const naira = (n) => (n == null ? '' : `₦${Number(n).toLocaleString('en-NG', { maximumFractionDigits: 2 })}`)

/* Dark banner across the top of every conference page. */
export function ConferenceBanner({ conference, eyebrow, title, back, children, size = 'xl' }) {
  return (
    <section className="relative isolate overflow-hidden bg-ink text-white">
      {conference.image && <img src={conference.image} alt="" className="absolute inset-0 -z-10 size-full object-cover opacity-30" onError={(e) => { e.currentTarget.style.display = 'none' }} />}
      <div aria-hidden className="absolute inset-0 -z-10 bg-gradient-to-br from-ink via-ink/85 to-brand-900/70" />
      <Container size={size} className="py-12 sm:py-16">
        {back && <AppLink href={back.url} className="text-sm font-semibold text-white/70 hover:text-white">← {back.label}</AppLink>}
        {eyebrow && <Eyebrow tone="light" className="mt-4 mb-3">{eyebrow}</Eyebrow>}
        <h1 className="max-w-4xl text-3xl font-extrabold tracking-tight text-balance sm:text-5xl">{title || conference.title}</h1>
        <p className="mt-4 flex flex-wrap gap-x-5 gap-y-1.5 text-white/80">
          <span className="inline-flex items-center gap-1.5"><CalendarDays className="size-4 text-brand-300" aria-hidden />{formatRange(conference.start, conference.end)}</span>
          {conference.venue && <span className="inline-flex items-center gap-1.5"><MapPin className="size-4 text-brand-300" aria-hidden />{conference.venue}</span>}
        </p>
        {children}
      </Container>
    </section>
  )
}

export function ContactCard({ contact, title = 'Need help?', className }) {
  if (!contact || !(contact.name || contact.email || contact.phone)) return null
  return (
    <Card className={cx('p-5', className)}>
      <p className="font-bold">{title}</p>
      <ul className="mt-3 space-y-2 text-sm text-stone-600">
        {contact.name && <li className="flex items-center gap-2"><User className="size-4 text-brand-500" aria-hidden />{contact.name}</li>}
        {contact.email && <li className="flex items-center gap-2"><Mail className="size-4 text-brand-500" aria-hidden /><a href={`mailto:${contact.email}`} className="hover:underline">{contact.email}</a></li>}
        {contact.phone && <li className="flex items-center gap-2"><Phone className="size-4 text-brand-500" aria-hidden /><a href={`tel:${contact.phone}`} className="hover:underline">{contact.phone}</a></li>}
      </ul>
    </Card>
  )
}
