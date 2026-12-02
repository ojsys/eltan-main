import { Head } from '@inertiajs/react'
import { Download, Newspaper, Star } from 'lucide-react'
import { Badge, Card, Container, EmptyState, PageHero } from '../../components/ui'

export default function Newsletters({ years }) {
  return (
    <>
      <Head title="Newsletters" />
      <PageHero eyebrow="Newsletters" title="The ELTAN newsletter" intro="News from the association, its chapters and its members, issue by issue." />
      <Container className="py-10">
        {years.length ? years.map(({ year, items }) => (
          <section key={year} className="mb-12">
            <h2 className="mb-4 text-2xl font-extrabold tracking-tight">{year}</h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {items.map((n) => (
                <a key={n.id} href={n.url} className="group">
                  <Card interactive className="flex h-full gap-4 p-4">
                    <div className="relative grid h-28 w-20 shrink-0 place-items-center overflow-hidden rounded-lg bg-gradient-to-br from-brand-100 to-amber-50 ring-1 ring-line">
                      {n.thumbnail ? <img src={n.thumbnail} alt="" className="size-full object-cover" /> : <Newspaper className="size-8 text-brand-400" aria-hidden />}
                    </div>
                    <div className="flex min-w-0 flex-1 flex-col">
                      <p className="text-xs font-bold tracking-wide text-brand-600 uppercase">{n.month} {year}</p>
                      <p className="mt-0.5 font-bold group-hover:text-brand-700">{n.title}</p>
                      {n.description && <p className="mt-1 line-clamp-2 text-sm text-stone-600">{n.description}</p>}
                      <p className="mt-auto flex items-center gap-2 pt-2 text-sm font-semibold text-brand-700"><Download className="size-4" aria-hidden />Download PDF{n.size && <span className="font-normal text-stone-400">{n.size}</span>}{n.featured && <Badge className="ml-auto"><Star className="size-3" aria-hidden />Featured</Badge>}</p>
                    </div>
                  </Card>
                </a>
              ))}
            </div>
          </section>
        )) : <EmptyState icon={Newspaper} title="No newsletters yet">Issues will be published here.</EmptyState>}
      </Container>
    </>
  )
}
