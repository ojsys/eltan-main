import { ChevronLeft } from 'lucide-react'
import { AppLink } from '../lib/links'
import { Container } from './ui'

/* The top of a page in the member area: a way back to the dashboard, a title, actions. */
export default function MemberHeader({ title, intro, children }) {
  return (
    <section className="border-b border-line bg-white">
      <Container className="py-8 sm:py-10">
        <AppLink href="/dash/" className="inline-flex items-center gap-1 text-sm font-semibold text-stone-500 transition hover:text-brand-700">
          <ChevronLeft className="size-4" aria-hidden />Dashboard
        </AppLink>
        <div className="mt-3 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 className="text-3xl font-extrabold tracking-tight">{title}</h1>
            {intro && <p className="mt-1.5 text-stone-600">{intro}</p>}
          </div>
          {children && <div className="flex flex-wrap gap-2">{children}</div>}
        </div>
      </Container>
    </section>
  )
}
