import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { ArrowLeft, ExternalLink, Trash2 } from 'lucide-react'
import { FormFields, appendField, useFormState } from '../../components/DjangoForm'
import { Alert, Button, Card } from '../../components/ui'
import { DeskTitle, staffLayout } from '../../layouts/StaffLayout'
import { AppLink } from '../../lib/links'
import useUnsaved, { showFirstError } from '../../lib/useUnsaved'

function Form({ heading, about, back, sections, action, where, deleteUrl, single }) {
  const fields = sections.flatMap((s) => s.form.fields)
  const [values, setValues, files, setFiles] = useFormState(fields)
  const [busy, setBusy] = useState(false)
  const [dirty, setDirty] = useState(false)
  useUnsaved(dirty && !busy)
  const touch = (set) => (change) => { setDirty(true); set(change) }
  const state = [values, touch(setValues), files, touch(setFiles)]

  const save = (e) => {
    e.preventDefault()
    const fd = new FormData()
    fields.forEach((f) => appendField(fd, f.name, f, values[f.name], files[f.name]))
    router.post(action, fd, { forceFormData: true, onStart: () => setBusy(true), onFinish: () => { setBusy(false); showFirstError() } })
  }
  const remove = () => window.confirm(`Delete this ${single}? This cannot be undone.`) && router.post(deleteUrl, {}, { forceFormData: true })

  return (
    <div className="mx-auto max-w-3xl">
      <Head title={heading} />
      {back && <AppLink href={back.url} className="mb-3 inline-flex items-center gap-1.5 text-sm font-semibold text-stone-600 hover:text-ink"><ArrowLeft className="size-4" aria-hidden />{back.label}</AppLink>}
      <DeskTitle title={heading} intro={about}>
        {!back && <a href={where} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1.5 rounded-full px-3 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-100">See the page<ExternalLink className="size-4" aria-hidden /></a>}
      </DeskTitle>
      <form onSubmit={save} noValidate className="space-y-6">
        {sections.map((section) => (
          <Card as="section" key={section.title} className="p-5 sm:p-7">
            {section.title && <h2 className="mb-5 text-lg font-bold">{section.title}</h2>}
            {section.form.error && <Alert tone="error" className="mb-5">{section.form.error}</Alert>}
            <FormFields schema={section.form} state={state} />
          </Card>
        ))}
        <div className="sticky bottom-0 z-20 -mx-4 flex items-center gap-3 border-t border-line bg-paper/95 px-4 py-4 backdrop-blur sm:mx-0 sm:px-0">
          <Button type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save'}</Button>
          {back && <AppLink href={back.url} className="rounded-full px-4 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-100">Cancel</AppLink>}
          {deleteUrl && <button type="button" onClick={remove} className="ml-auto inline-flex items-center gap-1.5 rounded-full px-3 py-2 text-sm font-semibold text-red-700 hover:bg-red-50"><Trash2 className="size-4" aria-hidden />Delete</button>}
        </div>
      </form>
    </div>
  )
}

// A fresh form after each save, so a file already uploaded is not sent again.
export default function ContentForm(props) {
  return <Form key={`${props.action}-${props.saved}`} {...props} />
}
ContentForm.layout = staffLayout
