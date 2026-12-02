import { Head } from '@inertiajs/react'
import { ArrowRight, Building2, Eye, Flag, Mail, Phone, Target, UsersRound } from 'lucide-react'
import { ButtonLink, Card, Container, EmptyState, Eyebrow, PageHero, SectionHeader } from '../../components/ui'
import { brandIcon } from '../../components/BrandIcons'

const Linkedin = brandIcon('linkedin')

const TIMELINE = [
  {
    year: '2004',
    title: 'A training in Kano',
    body: 'The British Council trained English language teachers from across Nigeria, with Ministry of Education staff, primary and secondary teachers and the Nigeria English Scholars Association (NESA). It showed the gap between school teachers and their university counterparts.',
  },
  {
    year: 'Soon after',
    title: 'State chapters form',
    body: 'Participants agreed that English teachers at every level needed one platform. They went home to form state chapters of a new association, with the support of British Council scholar Mr. Collin Davies.',
  },
  {
    year: '2008',
    title: 'ELTAN is incorporated',
    body: 'On 28 February 2008 ELTAN was formally incorporated as a non-profit, non-governmental organisation.',
  },
  {
    year: 'Today',
    title: 'A national network',
    body: 'Members in every part of the country meet at the national conference, in Special Interest Groups and online, and publish in the JELTAN journal.',
  },
]

function initials(name) {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join('').toUpperCase()
}

function Leader({ person, past }) {
  return (
    <Card as="article" className="group flex flex-col overflow-hidden">
      <div className="relative aspect-[4/4.2] overflow-hidden bg-gradient-to-br from-brand-100 to-brand-200">
        {person.photo ? (
          <img src={person.photo} alt="" loading="lazy"
            className={`size-full object-cover transition duration-500 group-hover:scale-[1.03] ${past ? 'grayscale-[30%]' : ''}`} />
        ) : (
          <span className="grid size-full place-items-center text-5xl font-extrabold text-brand-600/70">{initials(person.name)}</span>
        )}
        {past && person.years && (
          <span className="absolute bottom-3 left-3 rounded-full bg-white/90 px-2.5 py-0.5 text-xs font-bold backdrop-blur">{person.years}</span>
        )}
      </div>
      <div className="flex flex-1 flex-col p-5">
        <h3 className="font-bold text-balance">{person.name}</h3>
        <p className="mt-0.5 text-sm font-semibold text-brand-700">{person.role}</p>
        {person.institution && (
          <p className="mt-2 flex items-start gap-1.5 text-sm text-stone-500"><Building2 className="mt-0.5 size-3.5 shrink-0" aria-hidden />{person.institution}</p>
        )}
        {(person.email || person.phone || person.linkedin) && (
          <div className="mt-auto flex gap-1.5 pt-4">
            {person.email && <a href={`mailto:${person.email}`} aria-label={`Email ${person.name}`} className="grid size-9 place-items-center rounded-full bg-stone-100 text-stone-600 transition hover:bg-brand-500 hover:text-white"><Mail className="size-4" /></a>}
            {person.phone && <a href={`tel:${person.phone}`} aria-label={`Call ${person.name}`} className="grid size-9 place-items-center rounded-full bg-stone-100 text-stone-600 transition hover:bg-brand-500 hover:text-white"><Phone className="size-4" /></a>}
            {person.linkedin && <a href={person.linkedin} target="_blank" rel="noopener noreferrer" aria-label={`${person.name} on LinkedIn`} className="grid size-9 place-items-center rounded-full bg-stone-100 text-stone-600 transition hover:bg-brand-500 hover:text-white"><Linkedin className="size-3.5" /></a>}
          </div>
        )}
      </div>
    </Card>
  )
}

export default function About({ current, past, art }) {
  return (
    <>
      <Head title="About" />
      <PageHero
        eyebrow="About ELTAN"
        title="Redefining English language education in Nigeria"
        intro="One platform for English language and literature teachers at every level of Nigeria’s education system, from primary school to university."
      />

      <section className="py-20 sm:py-24">
        <Container className="grid gap-6 md:grid-cols-2">
          <Card className="relative overflow-hidden p-8 sm:p-10">
            <span className="grid size-12 place-items-center rounded-2xl bg-brand-500 text-white"><Eye className="size-6" aria-hidden /></span>
            <h2 className="mt-6 text-2xl font-extrabold tracking-tight">Our vision</h2>
            <p className="mt-3 leading-relaxed text-stone-600">
              To become the principal forum for all English Language and Literature in English teachers at all levels of Nigeria’s
              educational system, and for the activities and development that surround these subjects and their teachers.
            </p>
          </Card>
          <div className="relative overflow-hidden rounded-[var(--radius-card)] bg-night p-8 text-white sm:p-10">
            <span className="grid size-12 place-items-center rounded-2xl bg-white/10 text-brand-300"><Target className="size-6" aria-hidden /></span>
            <h2 className="mt-6 text-2xl font-extrabold tracking-tight">Our mission</h2>
            <p className="mt-3 leading-relaxed text-stone-300">
              To promote the study and teaching of English Language and Literature in English, to build a professional network of
              ELT professionals, and to tackle problems of common interest together.
            </p>
          </div>
        </Container>
      </section>

      <section className="bg-white py-20 sm:py-28">
        <Container className="grid gap-14 lg:grid-cols-[1fr_1.15fr]">
          <div className="lg:sticky lg:top-28 lg:self-start">
            <Eyebrow className="mb-3">Our history</Eyebrow>
            <h2 className="text-3xl font-extrabold tracking-tight text-balance sm:text-4xl">From one training to a national association</h2>
            <img src={art.history} alt="ELTAN members gathered at an early meeting" loading="lazy"
              className="mt-8 aspect-[4/3] w-full rounded-[1.75rem] object-cover shadow-[var(--shadow-lift)]" />
          </div>
          <ol className="relative space-y-10 border-l-2 border-brand-100 pl-8">
            {TIMELINE.map((item) => (
              <li key={item.year} className="relative">
                <span aria-hidden className="absolute top-1 -left-[2.6rem] grid size-5 place-items-center rounded-full bg-white ring-4 ring-brand-100">
                  <span className="size-2.5 rounded-full bg-brand-500" />
                </span>
                <p className="text-sm font-bold text-brand-600">{item.year}</p>
                <h3 className="mt-1 text-xl font-bold">{item.title}</h3>
                <p className="mt-2 leading-relaxed text-stone-600">{item.body}</p>
              </li>
            ))}
          </ol>
        </Container>
      </section>

      <section className="py-20 sm:py-28">
        <Container>
          <SectionHeader eyebrow="Leadership" title="Meet our leadership team"
            intro="Experienced educators committed to advancing English language education in Nigeria." />
          {current.length ? (
            <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {current.map((person) => <Leader key={person.id} person={person} />)}
            </div>
          ) : (
            <EmptyState icon={UsersRound} title="Leadership team coming soon">The current executive will be listed here.</EmptyState>
          )}
        </Container>
      </section>

      {past.length > 0 && (
        <section className="border-t border-line bg-white py-20 sm:py-24">
          <Container>
            <SectionHeader eyebrow="With thanks" title="Past leadership" intro="Honouring those who have served ELTAN with distinction." />
            <div className="grid gap-5 sm:grid-cols-3 lg:grid-cols-5">
              {past.map((person) => <Leader key={person.id} person={person} past />)}
            </div>
          </Container>
        </section>
      )}

      <section className="py-20">
        <Container>
          <div className="flex flex-col items-start justify-between gap-6 rounded-[2rem] bg-brand-50 p-8 ring-1 ring-brand-100 sm:flex-row sm:items-center sm:p-12">
            <div className="flex items-start gap-4">
              <Flag className="mt-1 size-7 shrink-0 text-brand-600" aria-hidden />
              <div>
                <h2 className="text-2xl font-extrabold tracking-tight">Be part of the story</h2>
                <p className="mt-1 text-stone-600">Join your state chapter and the national community of English language teachers.</p>
              </div>
            </div>
            <ButtonLink href="/accounts/register/" size="lg">Join ELTAN <ArrowRight className="size-4.5" aria-hidden /></ButtonLink>
          </div>
        </Container>
      </section>
    </>
  )
}
