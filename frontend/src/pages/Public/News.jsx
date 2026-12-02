import { Head } from '@inertiajs/react'
import { ArrowRight, Newspaper } from 'lucide-react'
import { ButtonLink, Container, EmptyState, PageHero } from '../../components/ui'
import { NewsCard } from '../../components/Cards'

export default function News({ stories, newslettersUrl }) {
  const [lead, ...rest] = stories
  return (
    <>
      <Head title="News" />
      <PageHero eyebrow="News" title="News and announcements"
        intro="What’s happening across ELTAN: conferences, chapters, members and the profession.">
        <ButtonLink href={newslettersUrl} variant="secondary" className="mt-8">
          Read our newsletters <ArrowRight className="size-4" aria-hidden />
        </ButtonLink>
      </PageHero>
      <section className="py-14 sm:py-20">
        <Container>
          {lead ? (
            <>
              <NewsCard story={lead} featured />
              {rest.length > 0 && (
                <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
                  {rest.map((story) => <NewsCard key={story.id} story={story} />)}
                </div>
              )}
            </>
          ) : (
            <EmptyState icon={Newspaper} title="No news yet">Stories and announcements will appear here.</EmptyState>
          )}
        </Container>
      </section>
    </>
  )
}
