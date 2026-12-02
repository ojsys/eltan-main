import { Head } from '@inertiajs/react'
import { AppLink } from '../../lib/links'
import { Card, Container, Eyebrow } from '../../components/ui'
import DjangoForm from '../../components/DjangoForm'

export default function Create({ form, action, back }) {
  return (
    <>
      <Head title="Create a SIG" />
      <Container size="md" className="py-10">
        <AppLink href={back} className="text-sm font-semibold text-stone-500 hover:text-ink">← All groups</AppLink>
        <Eyebrow className="mt-4 mb-2">Staff</Eyebrow>
        <h1 className="text-3xl font-extrabold tracking-tight">Create a Special Interest Group</h1>
        <Card className="mt-6 p-6 sm:p-8"><DjangoForm action={action} parts={[{ form, columns: 1 }]} submit="Create group" /></Card>
      </Container>
    </>
  )
}
