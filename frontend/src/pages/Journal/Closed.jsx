import { Head } from '@inertiajs/react'
import { AppLink } from '../../lib/links'
import JournalLayout, { JCard } from '../../components/journal/JournalLayout'

export default function Closed({ journal, message }) {
  return (
    <JournalLayout journal={journal}>
      <Head title={`Submissions closed — ${journal.name}`} />
      <JCard className="mx-auto max-w-xl py-12 text-center">
        <h1 className="font-paper text-3xl font-semibold text-journal">Submissions are closed</h1>
        {message && <p className="mt-3 text-stone-600">{message}</p>}
        <div className="mt-6 flex justify-center gap-3 text-sm font-semibold">
          <AppLink href="/jeltan/" className="rounded-full bg-journal px-4 py-2 text-white">Back to the journal</AppLink>
          <AppLink href="/jeltan/author-guidelines/" className="rounded-full px-4 py-2 text-journal ring-1 ring-line">Author guidelines</AppLink>
        </div>
      </JCard>
    </JournalLayout>
  )
}
