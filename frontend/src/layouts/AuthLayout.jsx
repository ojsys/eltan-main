import { usePage } from '@inertiajs/react'
import { ArrowLeft, Award, CalendarCheck, Library, UsersRound } from 'lucide-react'
import { AppLink } from '../lib/links'
import Toasts from '../components/Toasts'

const PERKS = [
  [CalendarCheck, 'Conferences and workshops', 'Member rates at the national conference and trainings.'],
  [Library, 'Free teaching resources', 'PRELIM lesson plans and teaching aids for Grades 7 to 9.'],
  [UsersRound, 'Special Interest Groups', 'Colleagues who share your focus, all year round.'],
  [Award, 'CPD certificates', 'Recognition for every training you complete.'],
]

/* Sign in, join and password pages: the form beside a panel about ELTAN. */
export default function AuthLayout({ children }) {
  const { site } = usePage().props
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1fr_minmax(0,34rem)] xl:grid-cols-[1fr_minmax(0,38rem)]">
      <Toasts />
      <div className="flex flex-col px-5 py-6 sm:px-10">
        <div className="flex items-center justify-between">
          <AppLink href="/" className="flex items-center gap-2.5" aria-label="ELTAN home">
            <img src={site.logo || '/static/images/logo-eltan.jpeg'} alt="" className="size-10 rounded-xl object-cover ring-1 ring-black/5" />
            <span className="text-lg font-extrabold tracking-tight">{site.name}</span>
          </AppLink>
          <AppLink href="/" className="inline-flex items-center gap-1.5 text-sm font-semibold text-stone-500 transition hover:text-ink">
            <ArrowLeft className="size-4" aria-hidden /> Back to site
          </AppLink>
        </div>
        <main id="main" className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center py-12">
          {children}
        </main>
        <p className="text-center text-xs text-stone-400">© {new Date().getFullYear()} {site.longName}</p>
      </div>

      <aside className="relative hidden overflow-hidden bg-night p-12 text-white lg:flex lg:flex-col xl:p-16">
        <div aria-hidden className="absolute -top-40 -right-40 size-[32rem] rounded-full bg-brand-500/30 blur-3xl" />
        <div aria-hidden className="absolute -bottom-48 -left-24 size-[28rem] rounded-full bg-brand-700/25 blur-3xl" />
        <div className="relative mt-auto">
          <p className="text-xs font-bold tracking-[0.16em] text-brand-300 uppercase">ELTAN membership</p>
          <h2 className="mt-4 text-4xl font-extrabold tracking-tight text-balance">The home of English language teachers in Nigeria</h2>
          <p className="mt-4 text-lg leading-relaxed text-stone-300">Join colleagues from primary school to university who are raising the standard of English teaching together.</p>
          <ul className="mt-10 space-y-5">
            {PERKS.map(([Icon, title, body]) => (
              <li key={title} className="flex gap-4">
                <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-white/10 text-brand-300 ring-1 ring-white/10"><Icon className="size-5" aria-hidden /></span>
                <span>
                  <span className="block font-bold">{title}</span>
                  <span className="block text-sm text-stone-400">{body}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </aside>
    </div>
  )
}

export const withAuthLayout = (page) => <AuthLayout>{page}</AuthLayout>
