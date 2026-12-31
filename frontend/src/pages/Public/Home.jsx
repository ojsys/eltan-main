import { useEffect, useRef, useState } from 'react'
import { Head } from '@inertiajs/react'
import {
  ArrowRight, BadgeCheck, CalendarDays, Check, ChevronDown, Quote, Search, Sparkles,
} from 'lucide-react'
import { AppLink } from '../../lib/links'
import { formatRange } from '../../lib/format'
import { iconFor } from '../../lib/icons'
import { ButtonLink, Card, Container, EmptyState, Eyebrow, Html, SectionHeader, cx } from '../../components/ui'
import { AlbumCovers, PhotoShowcase } from '../../components/PhotoShowcase'
import { ConferenceFeature, EventCard, NewsCard } from '../../components/Cards'

const DEFAULT_FEATURES = [
  { icon: 'event_available', title: 'Conference and exhibition', body: 'The ELTAN National Conference and Workshop brings educators from across Nigeria together for professional development, networking and shared practice.', url: '/conferences/' },
  { icon: 'diversity_3', title: 'Special Interest Groups', body: 'Connect with teachers who share your focus, from literature to assessment, and learn from one another all year round.', url: '/sigs/' },
  { icon: 'library_books', title: 'PRELIM resources', body: 'Free lesson plans, teaching aids and templates for Grades 7 to 9, delivered with the British Council.', url: '/resources/' },
  { icon: 'school', title: 'Professional development', body: 'Trainings, workshops and webinars that count towards your CPD, with certificates when you take part.', url: '/events/' },
  { icon: 'volunteer_activism', title: 'Volunteer with ELTAN', body: 'Help shape English language teaching in Nigeria by volunteering with your state chapter or at national events.', url: '/accounts/register/' },
]

const DEFAULT_FAQS = [
  { q: 'How do I become an ELTAN member?', a: 'Create an account, choose your membership category and pay the fee online. Once your payment is confirmed you receive your ELTAN number and full access to member benefits.' },
  { q: 'What does membership cost?', a: 'New members pay ₦5,500 for the first year and renewing members pay ₦3,000 a year. Membership covers events, resources and the community features of this site.' },
  { q: 'What do members get?', a: 'Discounted conference rates, professional training, Special Interest Groups, the resource library, CPD certificates and a network of English language teachers in every state.' },
  { q: 'How often are events held?', a: 'ELTAN runs the national conference every year plus regional workshops, webinars and SIG meetings throughout the year. Members hear about them first.' },
  { q: 'Can I join more than one Special Interest Group?', a: 'Yes. Members can join as many SIGs as match their interests.' },
]

const ABOUT_POINTS = [
  'Annual national conference and workshop with expert speakers',
  'Professional development and CPD opportunities',
  'Special Interest Groups for teaching methodologies',
  'Free PRELIM resources for Junior Secondary teaching',
  'A network of English language professionals nationwide',
]

function useInView(options) {
  const ref = useRef(null)
  const [seen, setSeen] = useState(false)
  useEffect(() => {
    const node = ref.current
    if (!node || seen) return undefined
    const observer = new IntersectionObserver(([entry]) => { if (entry.isIntersecting) setSeen(true) }, options)
    observer.observe(node)
    return () => observer.disconnect()
  }, [seen, options])
  return [ref, seen]
}

function CountUp({ value, suffix, start }) {
  const [shown, setShown] = useState(0)
  useEffect(() => {
    if (!start) return undefined
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) { setShown(value); return undefined }
    let frame
    const began = performance.now()
    const tick = (now) => {
      const t = Math.min((now - began) / 1400, 1)
      setShown(Math.round(value * (1 - Math.pow(1 - t, 3))))
      if (t < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [value, start])
  return <>{shown.toLocaleString('en')}{suffix}</>
}

function HeroVisual({ slides, art, event }) {
  // A slide whose picture fails to load drops out; with none left, the group photo shows.
  const [failed, setFailed] = useState([])
  const working = slides.filter((slide) => !failed.includes(slide.image))
  const images = working.length ? working : [{ image: art.hero, title: '' }]
  const [index, setIndex] = useState(0)
  useEffect(() => { if (index >= images.length) setIndex(0) }, [index, images.length])
  useEffect(() => {
    if (images.length < 2) return undefined
    const timer = setInterval(() => setIndex((i) => (i + 1) % images.length), 6000)
    return () => clearInterval(timer)
  }, [images.length])
  const current = images[index] || images[0]
  // Pictures are fetched one ahead, not all at once.
  const [reached, setReached] = useState(1)
  useEffect(() => setReached((n) => Math.max(n, index + 1)), [index])

  return (
    <div className="relative mx-auto w-full max-w-xl lg:max-w-none">
      <div aria-hidden className="absolute -inset-6 -z-10 rotate-3 rounded-[2.5rem] bg-gradient-to-br from-brand-200 via-brand-100 to-amber-50" />
      <div className="relative aspect-[4/3.4] overflow-hidden rounded-[2rem] bg-stone-200 shadow-[var(--shadow-lift)]">
        {images.map((slide, i) => i <= reached && (
          <img key={slide.image} src={slide.image} alt={i === index ? (slide.title || 'ELTAN members at an event') : ''}
            onError={() => slide.image !== art.hero && setFailed((list) => [...list, slide.image])}
            className={cx('absolute inset-0 size-full object-cover transition-opacity duration-1000', i === index ? 'opacity-100' : 'opacity-0')} />
        ))}
        <div className="absolute inset-0 bg-gradient-to-t from-black/55 via-black/0 to-transparent" />
        {current.title && (
          <div className="absolute inset-x-0 bottom-0 p-6 text-white">
            <p className="text-lg font-bold text-balance drop-shadow">{current.title}</p>
            {current.cta && <AppLink href={current.cta.url} className="mt-1 inline-flex items-center gap-1 text-sm font-semibold text-brand-200 hover:text-white">{current.cta.text} <ArrowRight className="size-4" /></AppLink>}
          </div>
        )}
        {images.length > 1 && (
          <div className="absolute top-4 right-4 flex gap-1.5">
            {images.map((slide, i) => (
              <button key={slide.image} type="button" onClick={() => setIndex(i)} aria-label={`Show picture ${i + 1}`}
                className={cx('h-1.5 rounded-full transition-all', i === index ? 'w-6 bg-white' : 'w-1.5 bg-white/60 hover:bg-white')} />
            ))}
          </div>
        )}
      </div>
      {event && (
        <AppLink href={event.url}
          className="absolute -bottom-6 -left-2 flex max-w-[17rem] items-center gap-3 rounded-2xl bg-white p-3 pr-4 shadow-[var(--shadow-lift)] transition hover:-translate-y-0.5 sm:-left-8">
          <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-brand-500 text-white"><CalendarDays className="size-5" aria-hidden /></span>
          <span className="min-w-0">
            <span className="block text-[0.68rem] font-bold tracking-wider text-brand-600 uppercase">Next event</span>
            <span className="block truncate text-sm font-bold">{event.title}</span>
            <span className="block text-xs text-stone-500">{formatRange(event.start, event.end)}</span>
          </span>
        </AppLink>
      )}
    </div>
  )
}

function Faq({ items }) {
  const [open, setOpen] = useState(0)
  return (
    <div className="divide-y divide-line overflow-hidden rounded-[var(--radius-card)] bg-white shadow-[var(--shadow-card)]">
      {items.map((item, i) => {
        const isOpen = open === i
        return (
          <div key={item.q}>
            <h3>
              <button type="button" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? -1 : i)}
                className="flex w-full items-center justify-between gap-6 px-6 py-5 text-left font-semibold transition hover:bg-stone-50">
                {item.q}
                <ChevronDown className={cx('size-5 shrink-0 text-brand-500 transition-transform duration-200', isOpen && 'rotate-180')} aria-hidden />
              </button>
            </h3>
            <div className={cx('grid transition-[grid-template-rows] duration-300', isOpen ? 'grid-rows-[1fr]' : 'grid-rows-[0fr]')}>
              <div className="overflow-hidden">
                <Html html={item.a} className="px-6 pb-6 text-[0.97rem]" />
              </div>
            </div>
          </div>
        )
      })}
    </div>
  )
}

export default function Home({ content, slides, stats, features, faqs, partners, testimonials, conference, events, news, gallery, art }) {
  const [statsRef, statsSeen] = useInView({ threshold: 0.3 })
  const featureList = [
    { icon: 'search', title: 'Verify a member', body: 'Check whether someone is a registered ELTAN member and see their membership status.', url: '/accounts/member_search/', cta: 'Search members' },
    ...(features.length ? features : DEFAULT_FEATURES),
  ]
  const secondary = conference
    ? { text: 'Register for the conference', url: conference.url }
    : content.secondaryCta

  return (
    <>
      <Head title="" />

      {/* ---- hero ---- */}
      <section className="relative overflow-hidden bg-white">
        <div aria-hidden className="pointer-events-none absolute inset-0 bg-[radial-gradient(60rem_30rem_at_85%_-10%,var(--color-brand-100),transparent_70%)]" />
        <div aria-hidden className="pointer-events-none absolute inset-0 bg-[linear-gradient(to_right,rgb(23_24_26/0.04)_1px,transparent_1px),linear-gradient(to_bottom,rgb(23_24_26/0.04)_1px,transparent_1px)] bg-[size:56px_56px] [mask-image:radial-gradient(ellipse_at_top_left,black,transparent_70%)]" />
        <Container className="relative grid items-center gap-16 pt-12 pb-20 sm:pt-16 lg:grid-cols-[1.05fr_1fr] lg:gap-12 lg:pt-20 lg:pb-28">
          <div className="animate-fade-up">
            <p className="inline-flex items-center gap-2 rounded-full bg-white py-1 pr-3.5 pl-1 text-sm font-semibold text-stone-700 shadow-[var(--shadow-card)]">
              <span className="grid size-6 place-items-center rounded-full bg-brand-500 text-white"><BadgeCheck className="size-3.5" aria-hidden /></span>
              {content.heroBadge}
            </p>
            <h1 className="mt-6 text-[2.6rem] leading-[1.05] font-extrabold tracking-tight text-balance sm:text-6xl lg:text-[4.1rem]">
              {content.heroTitle}
            </h1>
            <p className="mt-6 max-w-xl text-lg leading-relaxed text-stone-600 text-pretty sm:text-xl">{content.heroSubtitle}</p>
            <div className="mt-9 flex flex-col gap-3 sm:flex-row">
              <ButtonLink href={content.heroCta.url} size="lg">{content.heroCta.text} <ArrowRight className="size-4.5" aria-hidden /></ButtonLink>
              <ButtonLink href={secondary.url} size="lg" variant="secondary">{secondary.text}</ButtonLink>
            </div>
            {stats[0]?.value > 0 && (
              <p className="mt-9 flex items-center gap-3 text-sm text-stone-600">
                <span className="flex -space-x-2" aria-hidden>
                  {['from-brand-300 to-brand-500', 'from-amber-300 to-orange-500', 'from-stone-400 to-stone-600', 'from-brand-500 to-brand-800'].map((g) => (
                    <span key={g} className={cx('size-8 rounded-full bg-gradient-to-br ring-2 ring-white', g)} />
                  ))}
                </span>
                <span><strong className="text-ink">{stats[0].value.toLocaleString('en')}+ teachers</strong> already belong to ELTAN</span>
              </p>
            )}
          </div>
          <HeroVisual slides={slides} art={art} event={events[0]} />
        </Container>
      </section>

      {/* ---- numbers ---- */}
      {content.show.stats && (
        <section ref={statsRef} className="border-y border-line bg-paper">
          <Container className="grid grid-cols-2 gap-px overflow-hidden lg:grid-cols-4">
            {stats.map((stat) => {
              const Icon = iconFor(stat.icon)
              return (
                <div key={stat.label} className="flex flex-col gap-1 px-2 py-9 sm:px-6">
                  <Icon className="mb-2 size-5 text-brand-500" aria-hidden />
                  <p className="text-3xl font-extrabold tracking-tight tabular-nums sm:text-4xl"><CountUp value={stat.value} suffix={stat.suffix} start={statsSeen} /></p>
                  <p className="text-sm font-medium text-stone-500">{stat.label}</p>
                </div>
              )
            })}
          </Container>
        </section>
      )}

      {/* ---- conference and events ---- */}
      <section id="events" className="py-20 sm:py-28">
        <Container>
          <SectionHeader
            align="left"
            eyebrow="Join us"
            title="Upcoming events and conferences"
            intro="Meet English language educators at conferences, workshops and webinars across Nigeria."
            action={<ButtonLink href="/events/" variant="secondary">All events <ArrowRight className="size-4" aria-hidden /></ButtonLink>}
          />
          {conference && <div className="mb-8"><ConferenceFeature conference={conference} dark /></div>}
          {events.length > 0 ? (
            <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {events.map((event) => <EventCard key={event.id} event={event} />)}
            </div>
          ) : !conference && (
            <EmptyState icon={CalendarDays} title="No events scheduled just now"
              action={<ButtonLink href="/events/" variant="secondary">See past events</ButtonLink>}>
              New conferences and trainings are announced here first.
            </EmptyState>
          )}
        </Container>
      </section>

      {/* ---- gallery ---- */}
      {gallery && (
        <section id="gallery" className="bg-night py-20 text-white sm:py-28">
          <Container>
            <SectionHeader align="left" eyebrow="Gallery" title={gallery.title}
              action={<ButtonLink href={gallery.url} variant="white" className="shrink-0">See all {gallery.count} photos <ArrowRight className="size-4" aria-hidden /></ButtonLink>} />
            <PhotoShowcase photos={gallery.photos} count={gallery.count} url={gallery.url} />
            <AlbumCovers albums={gallery.others} />
            <p className="mt-8"><AppLink href="/gallery/" className="inline-flex items-center gap-1.5 font-semibold text-brand-200 hover:text-white">More event photos <ArrowRight className="size-4" aria-hidden /></AppLink></p>
          </Container>
        </section>
      )}

      {/* ---- what we offer ---- */}
      {content.show.features && (
        <section id="features" className="bg-white py-20 sm:py-28">
          <Container>
            <SectionHeader eyebrow={content.featuresEyebrow} title={content.featuresTitle} intro={content.featuresIntro} />
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {featureList.map((feature, i) => {
                const Icon = feature.icon === 'search' ? Search : iconFor(feature.icon)
                return (
                  <Card key={feature.title} interactive
                    className={cx('group relative flex flex-col p-7', i === 0 && 'bg-gradient-to-br from-brand-500 to-brand-700 text-white')}>
                    <span className={cx('grid size-12 place-items-center overflow-hidden rounded-2xl', i === 0 ? 'bg-white/15 text-white' : 'bg-brand-50 text-brand-600')}>
                      {feature.image ? <img src={feature.image} alt="" className="size-full object-cover" /> : <Icon className="size-6" aria-hidden />}
                    </span>
                    <h3 className="mt-5 text-lg font-bold">{feature.title}</h3>
                    <p className={cx('mt-2 leading-relaxed', i === 0 ? 'text-brand-50' : 'text-stone-600')}>{feature.body}</p>
                    {feature.url && (
                      <AppLink href={feature.url} className={cx('mt-auto inline-flex items-center gap-1.5 pt-5 text-sm font-semibold after:absolute after:inset-0', i === 0 ? 'text-white' : 'text-brand-700')}>
                        {feature.cta || 'Learn more'} <ArrowRight className="size-4 transition group-hover:translate-x-0.5" aria-hidden />
                      </AppLink>
                    )}
                  </Card>
                )
              })}
            </div>
          </Container>
        </section>
      )}

      {/* ---- about ---- */}
      <section id="about" className="py-20 sm:py-28">
        <Container className="grid items-center gap-14 lg:grid-cols-2">
          <div className="relative">
            <img src={art.community} alt="ELTAN members at a national gathering" loading="lazy"
              className="aspect-[5/4] w-full rounded-[2rem] object-cover shadow-[var(--shadow-lift)]" />
            <div className="absolute -right-3 -bottom-6 hidden rounded-2xl bg-night px-6 py-5 text-white shadow-[var(--shadow-lift)] sm:block">
              <p className="text-3xl font-extrabold">2004</p>
              <p className="text-sm text-stone-300">First chapters formed, Kano</p>
            </div>
          </div>
          <div>
            <Eyebrow className="mb-3">About ELTAN</Eyebrow>
            <h2 className="text-3xl font-extrabold tracking-tight text-balance sm:text-4xl">Empowering English language teachers across Nigeria</h2>
            <p className="mt-5 text-lg leading-relaxed text-stone-600">
              The English Language Teachers Association of Nigeria brings together teachers of English language and literature
              at every level, from primary school to university, to raise the standard of teaching and learning.
            </p>
            <ul className="mt-7 space-y-3">
              {ABOUT_POINTS.map((point) => (
                <li key={point} className="flex gap-3">
                  <span className="mt-0.5 grid size-6 shrink-0 place-items-center rounded-full bg-brand-100 text-brand-700"><Check className="size-3.5" strokeWidth={3} aria-hidden /></span>
                  <span className="text-stone-700">{point}</span>
                </li>
              ))}
            </ul>
            <div className="mt-9 flex flex-wrap gap-3">
              <ButtonLink href="/accounts/register/">Join ELTAN today <ArrowRight className="size-4" aria-hidden /></ButtonLink>
              <ButtonLink href="/about/" variant="secondary">Our story</ButtonLink>
            </div>
          </div>
        </Container>
      </section>

      {/* ---- growth (CMS copy) ---- */}
      <section className="bg-night py-20 text-white sm:py-28">
        <Container className="grid items-center gap-14 lg:grid-cols-[1fr_1.1fr]">
          <div>
            <Eyebrow tone="light" className="mb-3">{content.growth.eyebrow}</Eyebrow>
            <h2 className="text-3xl font-extrabold tracking-tight text-balance sm:text-4xl">{content.growth.title}</h2>
            {content.growth.html ? (
              <Html html={content.growth.html} className="mt-6 text-stone-300 [&_li]:text-stone-300 [&_strong]:text-white" />
            ) : (
              <p className="mt-6 text-lg leading-relaxed text-stone-300">
                Membership is continuous learning: webinars, Special Interest Groups, the annual conference, a resource library and
                colleagues who can mentor you through each stage of your career.
              </p>
            )}
            <ButtonLink href={content.growth.cta.url} variant="white" className="mt-9">{content.growth.cta.text}</ButtonLink>
          </div>
          <div className="grid grid-cols-2 gap-4">
            {[
              ['CPD certificates', 'Every training you attend counts towards your professional development.'],
              ['eProfiles', 'A professional profile and feed to connect with colleagues nationwide.'],
              ['JELTAN', 'Publish your research in the association’s peer-reviewed journal.'],
              ['Resources', 'Lesson plans and teaching aids you can use in class tomorrow.'],
            ].map(([title, body], i) => (
              <div key={title} className={cx('rounded-3xl p-6 ring-1 ring-white/10', i % 3 === 0 ? 'bg-brand-500/15' : 'bg-white/[0.04]')}>
                <Sparkles className="size-5 text-brand-300" aria-hidden />
                <h3 className="mt-4 font-bold">{title}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-stone-400">{body}</p>
              </div>
            ))}
          </div>
        </Container>
      </section>

      {/* ---- news ---- */}
      {news.length > 0 && (
        <section className="py-20 sm:py-28">
          <Container>
            <SectionHeader align="left" eyebrow="Latest" title="News from ELTAN"
              action={<ButtonLink href="/news/" variant="secondary">All news <ArrowRight className="size-4" aria-hidden /></ButtonLink>} />
            <div className="grid gap-6 md:grid-cols-3">
              {news.map((story) => <NewsCard key={story.id} story={story} />)}
            </div>
          </Container>
        </section>
      )}

      {/* ---- testimonials ---- */}
      {content.show.testimonials && testimonials.length > 0 && (
        <section className="bg-white py-20 sm:py-28">
          <Container>
            <SectionHeader eyebrow="Members say" title="Why teachers join ELTAN" />
            <div className="grid gap-6 md:grid-cols-3">
              {testimonials.map((t) => (
                <Card key={t.name} as="figure" className="flex flex-col p-7">
                  <Quote className="size-8 text-brand-300" aria-hidden />
                  <blockquote className="mt-4 flex-1 leading-relaxed text-stone-700">{t.body}</blockquote>
                  <figcaption className="mt-6 flex items-center gap-3">
                    {t.image ? <img src={t.image} alt="" className="size-11 rounded-full object-cover" />
                      : <span className="grid size-11 place-items-center rounded-full bg-brand-100 font-bold text-brand-700">{t.name[0]}</span>}
                    <span><span className="block font-bold">{t.name}</span><span className="block text-sm text-stone-500">{t.role}</span></span>
                  </figcaption>
                </Card>
              ))}
            </div>
          </Container>
        </section>
      )}

      {/* ---- partners ---- */}
      {content.show.partners && partners.length > 0 && (
        <section className="border-y border-line bg-white py-14">
          <Container>
            <p className="text-center text-sm font-semibold text-stone-500">Working with</p>
            <div className="mt-8 flex flex-wrap items-center justify-center gap-x-14 gap-y-8">
              {partners.map((partner) => {
                const logo = <img src={partner.logo} alt={partner.name} className="h-12 w-auto object-contain opacity-70 grayscale transition hover:opacity-100 hover:grayscale-0" />
                return partner.url
                  ? <a key={partner.name} href={partner.url} target="_blank" rel="noopener noreferrer">{logo}</a>
                  : <span key={partner.name}>{logo}</span>
              })}
            </div>
          </Container>
        </section>
      )}

      {/* ---- FAQ ---- */}
      {content.show.faq && (
        <section id="faq" className="py-20 sm:py-28">
          <Container size="lg" className="grid gap-12 lg:grid-cols-[1fr_1.6fr]">
            <div>
              <Eyebrow className="mb-3">Questions</Eyebrow>
              <h2 className="text-3xl font-extrabold tracking-tight text-balance sm:text-4xl">{content.faqTitle}</h2>
              <p className="mt-4 leading-relaxed text-stone-600">
                {content.faqIntro || 'Can’t find what you need?'}{' '}
                <a href="#contact" className="font-semibold text-brand-700 underline decoration-brand-300 underline-offset-2">Get in touch</a>.
              </p>
            </div>
            <Faq items={faqs.length ? faqs : DEFAULT_FAQS} />
          </Container>
        </section>
      )}

      {/* ---- call to action ---- */}
      <section className="pb-20 sm:pb-28">
        <Container>
          <div className="relative overflow-hidden rounded-[2rem] bg-gradient-to-br from-brand-500 via-brand-600 to-brand-800 px-7 py-14 text-center text-white sm:px-14 sm:py-20">
            <div aria-hidden className="absolute -top-24 -right-24 size-80 rounded-full bg-white/10 blur-2xl" />
            <div aria-hidden className="absolute -bottom-32 -left-20 size-96 rounded-full bg-black/10 blur-2xl" />
            <h2 className="relative mx-auto max-w-2xl text-3xl font-extrabold tracking-tight text-balance sm:text-5xl">{content.cta.title}</h2>
            <p className="relative mx-auto mt-5 max-w-xl text-lg text-brand-50 text-pretty">{content.cta.body}</p>
            <div className="relative mt-9 flex flex-col justify-center gap-3 sm:flex-row">
              <ButtonLink href={content.cta.primary.url} variant="white" size="lg">{content.cta.primary.text} <ArrowRight className="size-4.5" aria-hidden /></ButtonLink>
              <ButtonLink href={content.cta.secondary.url} variant="outlineLight" size="lg">{content.cta.secondary.text}</ButtonLink>
            </div>
          </div>
        </Container>
      </section>
    </>
  )
}
