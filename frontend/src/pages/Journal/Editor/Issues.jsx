import { Head } from '@inertiajs/react'
import { Plus } from 'lucide-react'
import { AppLink } from '../../../lib/links'
import JournalLayout, { JCard, JTitle } from '../../../components/journal/JournalLayout'
import { StatusPill } from '../MySubmissions'

export default function Issues({ journal, issues }) {
  return (
    <JournalLayout journal={journal}>
      <Head title="Issues" />
      <div className="flex flex-wrap items-end justify-between gap-4">
        <JTitle>Issues</JTitle>
        <AppLink href="/jeltan/editor/issues/new/" className="inline-flex items-center gap-1.5 rounded-full bg-journal px-4 py-2 text-sm font-semibold text-white"><Plus className="size-4" />New issue</AppLink>
      </div>
      <JCard className="mt-6 overflow-x-auto p-0">
        <table className="w-full min-w-[36rem] text-sm">
          <thead><tr className="border-b border-line text-left text-xs tracking-wide text-stone-500 uppercase">{['Issue', 'Theme', 'Articles', 'Status', ''].map((h) => <th key={h} className="px-4 py-3 font-semibold">{h}</th>)}</tr></thead>
          <tbody className="divide-y divide-line">
            {issues.length ? issues.map((i) => (
              <tr key={i.url}>
                <td className="px-4 py-3 font-semibold text-journal">{i.label}</td>
                <td className="px-4 py-3 text-stone-600">{i.title || '—'}</td>
                <td className="px-4 py-3">{i.articles}</td>
                <td className="px-4 py-3"><StatusPill tone={i.published ? 'good' : 'closed'}>{i.published ? 'Published' : 'Draft'}</StatusPill></td>
                <td className="px-4 py-3 text-right"><AppLink href={i.url} className="font-semibold text-journal-accent hover:underline">Edit</AppLink></td>
              </tr>
            )) : <tr><td colSpan={5} className="px-4 py-10 text-center text-stone-500">No issues yet.</td></tr>}
          </tbody>
        </table>
      </JCard>
    </JournalLayout>
  )
}
