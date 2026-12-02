import { Head } from '@inertiajs/react'
import { AppLink } from '../../lib/links'
import DjangoForm from '../../components/DjangoForm'
import JournalLayout, { JCard, JTitle } from '../../components/journal/JournalLayout'

export default function Submit({ journal, form, authors }) {
  return (
    <JournalLayout journal={journal}>
      <Head title={`Submit a paper — ${journal.name}`} />
      <div className="mx-auto max-w-3xl">
        <JTitle>Submit a paper to {journal.shortName}</JTitle>
        <p className="mt-4 font-paper text-lg leading-relaxed text-stone-600">
          Review is double-blind, so we need two files: your manuscript with every identifying detail removed, and a separate
          title page carrying the author details. Reviewers only ever see the first of these.
        </p>
        <AppLink href="/jeltan/author-guidelines/" className="mt-2 inline-block text-sm font-semibold text-journal-accent hover:underline">Read the full author guidelines →</AppLink>
        <JCard className="mt-8 sm:p-8">
          <DjangoForm action="/jeltan/submit/" submit="Submit manuscript" parts={[
            { title: '1. About your paper', form },
            { title: '2. Authors', formset: authors, itemLabel: 'Author' },
          ]} />
          <p className="mt-4 text-sm text-stone-500">List every author in the order they should be credited, and tick the corresponding author — that is the address all correspondence about this paper will go to.</p>
        </JCard>
      </div>
    </JournalLayout>
  )
}
