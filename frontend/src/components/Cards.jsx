import { useState } from 'react'
import { ArrowRight, ArrowUpRight, Award, CalendarDays, MapPin, Newspaper, CalendarRange } from 'lucide-react'
import { AppLink } from '../lib/links'
import { dateParts, formatDate, formatRange } from '../lib/format'
import { Badge, ButtonLink, Card, cx } from './ui'
import { CategoryChip } from './CategoryChip'
import { categoryIcon, categoryStyle } from '../lib/categories'

function Cover({ image, alt, muted, className, children, gradient = 'from-brand-400 via-brand-500 to-brand-700', icon: Icon = CalendarDays }) {
  const [broken, setBroken] = useState(false)
  if (broken) image = null
  return (
    <div className={cx('relative overflow-hidden bg-gradient-to-br', gradient, className)}>
      {image ? (
        <img src={image} alt={alt} loading="lazy" onError={() => setBroken(true)}
          className={cx('size-full object-cover transition duration-500 group-hover:scale-[1.04]', muted && 'saturate-[.6]')} />
      ) : (
        <div className="grid size-full place-items-center">
          <div aria-hidden className="absolute inset-0 bg-[radial-gradient(circle_at_20%_20%,rgb(255_255_255/0.25),transparent_45%)]" />
          <Icon className="size-12 text-white/80" aria-hidden />
        </div>
      )}
      {children}
    </div>
  )
}

export function EventCard({ event }) {
  const { day, month } = dateParts(event.start)
  const { category } = event
  const style = category && categoryStyle(category.colour)
  return (
    <Card as="article" interactive className="group relative flex flex-col overflow-hidden">
      <Cover image={event.image} alt="" muted={event.past} className="aspect-[16/9]"
        gradient={style?.cover} icon={category ? categoryIcon(category.icon) : undefined}>
        <div className="absolute top-3 left-3 grid w-14 place-items-center rounded-2xl bg-white/95 py-1.5 text-center shadow-sm backdrop-blur">
          <span className="text-[0.65rem] font-bold tracking-wider text-brand-600 uppercase">{month}</span>
          <span className="-mt-0.5 text-xl leading-none font-extrabold">{day}</span>
        </div>
        <div className="absolute top-3 right-3 flex flex-wrap justify-end gap-1.5">
          {event.live && <Badge tone="live">● Happening now</Badge>}
          {event.cancelled && <Badge tone="danger">Cancelled</Badge>}
        </div>
      </Cover>
      {style && <div aria-hidden className={cx('h-1.5', style.bar, event.past && 'opacity-50')} />}
      <div className="flex flex-1 flex-col p-5">
        <div className="mb-3 flex flex-wrap gap-1.5">
          {category && <CategoryChip category={category} />}
          {event.mode && <Badge tone="neutral">{event.mode}</Badge>}
          {event.membersOnly && <Badge tone="neutral">Members only</Badge>}
        </div>
        <h3 className="text-lg leading-snug font-bold text-balance">
          <AppLink href={event.url} className="after:absolute after:inset-0 focus:outline-none">{event.title}</AppLink>
        </h3>
        {event.summary && <p className="mt-2 line-clamp-2 text-sm leading-relaxed text-stone-600">{event.summary}</p>}
        <div className="mt-4 space-y-1.5 text-sm text-stone-600">
          <p className="flex items-center gap-2"><CalendarRange className="size-4 shrink-0 text-brand-500" aria-hidden />{formatRange(event.start, event.end)}</p>
          {event.location && <p className="flex items-center gap-2"><MapPin className="size-4 shrink-0 text-brand-500" aria-hidden /><span className="truncate">{event.location}</span></p>}
          {!event.past && event.issuesCertificates && category?.surveyHours && (
            <p className="flex items-center gap-2"><Award className="size-4 shrink-0 text-brand-500" aria-hidden />Badge: survey within {category.surveyHours} hours</p>
          )}
        </div>
        <div className="relative z-10 mt-auto flex items-center gap-2 pt-5">
          {event.registerUrl ? (
            <ButtonLink href={event.registerUrl} size="sm" external={event.registerExternal}>
              Register {event.registerExternal ? <ArrowUpRight className="size-4" aria-hidden /> : <ArrowRight className="size-4" aria-hidden />}
            </ButtonLink>
          ) : null}
          <ButtonLink href={event.url} size="sm" variant="secondary">Details</ButtonLink>
        </div>
      </div>
    </Card>
  )
}

export function ConferenceFeature({ conference, dark = false }) {
  return (
    <article className={cx(
      'group relative grid overflow-hidden rounded-[1.75rem] md:grid-cols-[1.05fr_1fr]',
      dark ? 'bg-night text-white' : 'bg-white shadow-[var(--shadow-card)]',
    )}>
      <Cover image={conference.image} alt="" className="min-h-60 md:min-h-full">
        <div className="absolute inset-0 bg-gradient-to-t from-black/40 via-transparent to-transparent md:bg-gradient-to-r md:from-transparent md:to-black/10" />
        <div className="absolute top-4 left-4"><Badge tone="dark">★ National conference</Badge></div>
      </Cover>
      <div className="flex flex-col p-7 sm:p-10">
        <div className="flex flex-wrap items-center gap-2">
          {conference.open
            ? <Badge tone="live">Registration open</Badge>
            : <Badge tone={dark ? 'dark' : 'neutral'}>Registration closed</Badge>}
        </div>
        <h3 className="mt-4 text-2xl font-extrabold tracking-tight text-balance sm:text-3xl">{conference.title}</h3>
        {conference.theme && <p className={cx('mt-3 text-lg font-medium text-pretty', dark ? 'text-brand-200' : 'text-brand-700')}>“{conference.theme}”</p>}
        {conference.summary && <p className={cx('mt-4 line-clamp-4 leading-relaxed', dark ? 'text-stone-300' : 'text-stone-600')}>{conference.summary}</p>}
        <dl className={cx('mt-6 grid gap-3 text-sm sm:grid-cols-2', dark ? 'text-stone-200' : 'text-stone-700')}>
          <div className="flex items-start gap-2.5"><CalendarDays className="mt-0.5 size-4.5 shrink-0 text-brand-400" aria-hidden /><div><dt className="sr-only">Dates</dt><dd className="font-semibold">{formatRange(conference.start, conference.end)}</dd></div></div>
          <div className="flex items-start gap-2.5"><MapPin className="mt-0.5 size-4.5 shrink-0 text-brand-400" aria-hidden /><div><dt className="sr-only">Venue</dt><dd className="font-semibold">{conference.venue}</dd></div></div>
        </dl>
        <div className="mt-auto flex flex-wrap gap-3 pt-8">
          <ButtonLink href={conference.url} size="lg">
            {conference.open ? 'Register now' : 'View conference'} <ArrowRight className="size-4.5" aria-hidden />
          </ButtonLink>
        </div>
      </div>
    </article>
  )
}

export function PastConferenceCard({ conference }) {
  return (
    <Card as="article" interactive className="group relative flex flex-col overflow-hidden">
      <Cover image={conference.image} alt="" muted className="aspect-[16/9]" />
      <div className="flex flex-1 flex-col p-5">
        <p className="text-xs font-semibold text-stone-500">{formatRange(conference.start, conference.end)} · {conference.venue}</p>
        <h3 className="mt-1.5 font-bold text-balance">
          <AppLink href={conference.url} className="after:absolute after:inset-0">{conference.title}</AppLink>
        </h3>
        {conference.theme && <p className="mt-1.5 line-clamp-2 text-sm text-stone-600">{conference.theme}</p>}
      </div>
    </Card>
  )
}

export function NewsCard({ story, featured = false }) {
  const [broken, setBroken] = useState(false)
  return (
    <Card as="article" interactive className={cx('group relative flex overflow-hidden', featured ? 'flex-col md:flex-row' : 'flex-col')}>
      <div className={cx('relative overflow-hidden bg-stone-100', featured ? 'aspect-[16/10] md:aspect-auto md:w-[55%]' : 'aspect-[16/10]')}>
        {story.image && !broken ? (
          <img src={story.image} alt="" loading="lazy" onError={() => setBroken(true)} className="size-full object-cover transition duration-500 group-hover:scale-[1.04]" />
        ) : (
          <div className="grid size-full place-items-center bg-gradient-to-br from-stone-100 to-brand-50">
            <Newspaper className="size-10 text-brand-300" aria-hidden />
          </div>
        )}
      </div>
      <div className={cx('flex flex-1 flex-col', featured ? 'p-7 md:p-10' : 'p-5')}>
        <div className="flex items-center gap-2 text-xs font-semibold text-stone-500">
          {story.category && <><span className="text-brand-600">{story.category}</span><span aria-hidden>·</span></>}
          <time dateTime={story.date}>{formatDate(story.date)}</time>
        </div>
        <h3 className={cx('mt-2 font-bold text-balance', featured ? 'text-2xl tracking-tight sm:text-3xl' : 'text-lg leading-snug')}>
          <AppLink href={story.url} className="after:absolute after:inset-0">{story.headline}</AppLink>
        </h3>
        {story.summary && <p className={cx('mt-2.5 text-stone-600', featured ? 'line-clamp-4 leading-relaxed' : 'line-clamp-3 text-sm')}>{story.summary}</p>}
        <p className="mt-auto flex items-center gap-1.5 pt-5 text-sm font-semibold text-brand-700">
          Read story <ArrowRight className="size-4 transition group-hover:translate-x-0.5" aria-hidden />
        </p>
      </div>
    </Card>
  )
}
