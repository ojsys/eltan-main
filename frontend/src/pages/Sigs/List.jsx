import { Head } from '@inertiajs/react'
import { CircleCheck, Plus, Star, Users } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { Badge, ButtonLink, Card, Container, EmptyState, PageHero } from '../../components/ui'

export function SigCover({ sig, className = 'h-40' }) {
  return (
    <div className={`relative overflow-hidden bg-gradient-to-br from-brand-300 via-brand-500 to-brand-800 ${className}`}>
      {sig.image ? <img src={sig.image} alt="" className="absolute inset-0 size-full object-cover" onError={(e) => { e.currentTarget.style.display = 'none' }} />
        : <Users aria-hidden className="absolute -right-4 -bottom-6 size-36 text-white/15" />}
    </div>
  )
}

export default function List({ sigs, canCreate, createUrl }) {
  return (
    <>
      <Head title="Special Interest Groups" />
      <PageHero eyebrow="Community" title="Special Interest Groups" intro="Smaller communities inside ELTAN, each built around one area of English language teaching. Join the ones that match your practice.">
        {canCreate && <ButtonLink href={createUrl} variant="secondary" className="mt-6"><Plus className="size-4" aria-hidden />Create a SIG</ButtonLink>}
      </PageHero>
      <Container className="py-12">
        {sigs.length ? (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {sigs.map((sig) => (
              <AppLink key={sig.id} href={sig.url} className="group">
                <Card interactive className="flex h-full flex-col overflow-hidden">
                  <SigCover sig={sig} />
                  <div className="flex flex-1 flex-col p-5">
                    <div className="flex flex-wrap gap-1.5">
                      {sig.joined && <Badge tone="live"><CircleCheck className="size-3" aria-hidden />You are a member</Badge>}
                      {sig.featured && <Badge><Star className="size-3" aria-hidden />Featured</Badge>}
                    </div>
                    <h2 className="mt-2 text-lg font-bold group-hover:text-brand-700">{sig.title}</h2>
                    {sig.moderator && <p className="text-xs text-stone-500">Moderated by {sig.moderator}</p>}
                    <p className="mt-2 line-clamp-3 flex-1 text-sm text-stone-600">{sig.excerpt}</p>
                    <p className="mt-4 flex items-center gap-1.5 text-sm font-semibold text-stone-500"><Users className="size-4" aria-hidden />{sig.members} member{sig.members === 1 ? '' : 's'}</p>
                  </div>
                </Card>
              </AppLink>
            ))}
          </div>
        ) : <EmptyState icon={Users} title="No groups yet">Special Interest Groups will be listed here once they are set up.</EmptyState>}
      </Container>
    </>
  )
}
