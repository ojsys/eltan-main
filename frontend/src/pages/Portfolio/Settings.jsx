import { useState } from 'react'
import { Head, router, useForm } from '@inertiajs/react'
import { Check, ChevronLeft, Copy, Gem, Link2, RefreshCw, Target } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { Button, Card, Container, Input } from '../../components/ui'

export default function Settings({ goal, goalHelp, premium, shareEnabled, shareUrl, eprofileEditUrl }) {
  const form = useForm({ cpd_goal_hours: goal })
  const [copied, setCopied] = useState(false)
  const sharing = (action) => router.post('/portfolio/settings/sharing/', { action }, { preserveScroll: true, forceFormData: true })

  return (
    <>
      <Head title="Portfolio settings" />
      <section className="border-b border-line bg-white">
        <Container size="md" className="py-8 sm:py-10">
          <AppLink href="/portfolio/" className="inline-flex items-center gap-1 text-sm font-semibold text-stone-500 hover:text-brand-700">
            <ChevronLeft className="size-4" aria-hidden />Portfolio
          </AppLink>
          <h1 className="mt-3 text-3xl font-extrabold tracking-tight">Goal and sharing</h1>
        </Container>
      </section>

      <Container size="md" className="space-y-6 py-10">
        <Card className="p-6">
          <h2 className="flex items-center gap-2 font-bold"><Target className="size-4.5 text-brand-500" aria-hidden />Yearly CPD goal</h2>
          <form className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-start" noValidate
            onSubmit={(e) => { e.preventDefault(); form.post('/portfolio/settings/', { forceFormData: true }) }}>
            <Input label="Hours per ELTAN year" type="number" min="0" step="1" className="sm:w-60" hint={goalHelp}
              value={form.data.cpd_goal_hours} onChange={(e) => form.setData('cpd_goal_hours', e.target.value)} error={form.errors.cpd_goal_hours} />
            <Button type="submit" disabled={form.processing} className="sm:mt-[1.85rem]">Save</Button>
          </form>
          <p className="mt-4 text-sm text-stone-500">Your headline and “About” come from your <AppLink href={eprofileEditUrl} className="font-semibold text-brand-700 hover:underline">eProfile</AppLink>. Edit them there.</p>
        </Card>

        <Card className="p-6">
          <h2 className="flex items-center gap-2 font-bold"><Link2 className="size-4.5 text-brand-500" aria-hidden />Share your portfolio</h2>
          <p className="mt-2 text-sm leading-relaxed text-stone-600">A read-only page for an employer, a promotion panel or a referee. It lists your entries, never your evidence files, and you can hide individual entries.</p>
          {!premium ? (
            <p className="mt-4 flex items-center gap-2 rounded-xl bg-stone-50 px-4 py-3 text-sm font-medium text-stone-600"><Gem className="size-4 text-brand-500" aria-hidden />Sharing is part of Portfolio Premium.</p>
          ) : shareEnabled ? (
            <>
              <div className="mt-4 flex items-center gap-2 rounded-xl bg-stone-50 p-2 pl-4 ring-1 ring-line">
                <input readOnly value={shareUrl} onFocus={(e) => e.target.select()} aria-label="Your portfolio link" className="min-w-0 flex-1 bg-transparent text-sm focus:outline-none" />
                <Button type="button" size="sm" variant="secondary" onClick={async () => { try { await navigator.clipboard.writeText(shareUrl); setCopied(true); setTimeout(() => setCopied(false), 1800) } catch { /* ignore */ } }}>
                  {copied ? <><Check className="size-4" />Copied</> : <><Copy className="size-4" />Copy</>}
                </Button>
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                <Button type="button" size="sm" variant="secondary" onClick={() => sharing('disable')}>Turn off</Button>
                <Button type="button" size="sm" variant="ghost" onClick={() => sharing('regenerate')}><RefreshCw className="size-4" aria-hidden />Make a new link</Button>
              </div>
            </>
          ) : (
            <Button type="button" className="mt-4" onClick={() => sharing('enable')}><Link2 className="size-4" aria-hidden />Turn on my link</Button>
          )}
        </Card>
      </Container>
    </>
  )
}
