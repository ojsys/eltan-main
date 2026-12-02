import { Head } from '@inertiajs/react'
import { ChevronLeft } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { Container } from '../../components/ui'
import PostCard from '../../components/profiles/PostCard'

/* One post with its whole conversation: the link people share. */
export default function Post({ post, reactionKinds }) {
  return (
    <>
      <Head title={`${post.author?.name || 'A member'} on ELTAN eProfiles`} />
      <div className="min-h-[60vh] bg-[#f4f2ee]">
        <Container size="md" className="py-8">
          <AppLink href="/members/" className="mb-4 inline-flex items-center gap-1 text-sm font-semibold text-stone-500 hover:text-brand-700">
            <ChevronLeft className="size-4" aria-hidden />Feed
          </AppLink>
          <PostCard post={post} reactionKinds={reactionKinds} fullThread />
        </Container>
      </div>
    </>
  )
}
