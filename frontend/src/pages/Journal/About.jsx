import { Head } from '@inertiajs/react'
import { Html } from '../../components/ui'
import JournalLayout, { Deflist, JCard, JH2, JTitle } from '../../components/journal/JournalLayout'

export default function About({ journal, settings }) {
  return (
    <JournalLayout journal={journal}>
      <Head title={`About — ${journal.name}`} />
      <div className="grid grid-cols-[minmax(0,1fr)] gap-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0">
          <JTitle>About the journal</JTitle>
          <section aria-labelledby="scope" className="mt-8">
            <JH2 id="scope">Aims and scope</JH2>
            {settings.aimsAndScope ? <Html bare html={settings.aimsAndScope} className="paper-prose" /> : (
              <div className="paper-prose"><p>{journal.name} publishes peer-reviewed research on the teaching and learning of English in Nigeria and beyond — classroom practice, teacher education, language policy, materials and assessment.</p></div>
            )}
          </section>
        </div>
        <aside className="space-y-5">
          <JCard>
            <h2 className="mb-2 font-semibold text-journal">Journal information</h2>
            <Deflist rows={[
              ['Title', journal.name], ['Publisher', journal.publisher],
              journal.issnOnline && ['ISSN (online)', <span className="font-mono">{journal.issnOnline}</span>],
              journal.issnPrint && ['ISSN (print)', <span className="font-mono">{journal.issnPrint}</span>],
              ['Review model', 'Double-blind'], ['Reviews per paper', `At least ${settings.reviewsRequired}`], ['Access', 'Free to read'],
              settings.contactEmail && ['Contact', <a href={`mailto:${settings.contactEmail}`} className="underline">{settings.contactEmail}</a>],
            ]} />
          </JCard>
          <JCard quiet>
            <h2 className="font-semibold text-journal">Harvesting our metadata</h2>
            <p className="mt-2 text-sm text-stone-600">{journal.shortName} exposes its metadata over OAI-PMH for indexing services.</p>
            <a href="/jeltan/oai/?verb=Identify" className="mt-4 inline-flex w-full justify-center rounded-full px-4 py-2 text-sm font-semibold text-journal ring-1 ring-line hover:bg-white">OAI-PMH endpoint</a>
          </JCard>
        </aside>
      </div>
    </JournalLayout>
  )
}
