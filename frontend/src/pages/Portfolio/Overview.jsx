import { useState } from 'react'
import { Head, router } from '@inertiajs/react'
import { BadgeCheck, Clock, FileDown, Gem, Layers, Link2, Plus, Settings2, Sparkles, Target, UserRound } from 'lucide-react'
import { Button, ButtonLink, Card, Container, Select, cx } from '../../components/ui'
import MemberHeader from '../../components/MemberHeader'
import PortfolioEntry from '../../components/PortfolioEntry'

const PERIODS = [
  { value: 'this_year', label: 'This ELTAN year' },
  { value: 'last_year', label: 'Last ELTAN year' },
  { value: 'all', label: 'All time' },
  { value: 'custom', label: 'Choose dates…' },
]

const hours = (n) => Number(n || 0).toLocaleString('en', { maximumFractionDigits: 1 })

function Stat({ icon: Icon, value, label, tone = 'brand' }) {
  const tones = { brand: 'bg-brand-50 text-brand-600', green: 'bg-emerald-50 text-emerald-600', stone: 'bg-stone-100 text-stone-600' }
  return (
    <Card className="p-5">
      <span className={cx('grid size-10 place-items-center rounded-xl', tones[tone])}><Icon className="size-5" aria-hidden /></span>
      <p className="mt-4 text-3xl leading-none font-extrabold tabular-nums">{value}</p>
      <p className="mt-1.5 text-sm text-stone-500">{label}</p>
    </Card>
  )
}

function PeriodPicker({ filters }) {
  const [period, setPeriod] = useState(filters.period)
  const [from, setFrom] = useState(filters.from)
  const [to, setTo] = useState(filters.to)
  const go = (next = {}) => {
    const query = { period, from, to, category: filters.category, ...next }
    if (query.period !== 'custom') { delete query.from; delete query.to }
    router.get('/portfolio/', Object.fromEntries(Object.entries(query).filter(([, v]) => v)), { preserveScroll: true, preserveState: true })
  }
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
      <Select label="Period" className="sm:w-56" options={PERIODS} value={period}
        onChange={(e) => { setPeriod(e.target.value); if (e.target.value !== 'custom') go({ period: e.target.value }) }} />
      {period === 'custom' && (
        <>
          {[['From', from, setFrom], ['To', to, setTo]].map(([label, value, set]) => (
            <label key={label} className="block">
              <span className="mb-1.5 block text-sm font-semibold text-stone-800">{label}</span>
              <input type="date" value={value} onChange={(e) => set(e.target.value)}
                className="block rounded-xl border-0 px-3.5 py-2.5 ring-1 ring-stone-300 ring-inset focus:ring-2 focus:ring-brand-500 focus:outline-none" />
            </label>
          ))}
          <Button variant="secondary" onClick={() => go()} className="h-[2.85rem]">Show</Button>
        </>
      )}
    </div>
  )
}

export default function Overview({
  premium, headline, premiumDescription, summary, entries, categories, filters, periodLabel, uploadAllowance, shareEnabled, reportUrl,
}) {
  const canAdd = uploadAllowance !== 0
  const chip = (value, label) => {
    const on = (filters.category || '') === value
    return (
      <button key={value || 'all'} type="button" aria-pressed={on}
        onClick={() => router.get('/portfolio/', Object.fromEntries(Object.entries({ ...filters, category: value }).filter(([, v]) => v)), { preserveScroll: true, preserveState: true })}
        className={cx('rounded-full px-3.5 py-1.5 text-sm font-semibold transition', on ? 'bg-ink text-white' : 'bg-white text-stone-600 ring-1 ring-line hover:ring-stone-300')}>
        {label}
      </button>
    )
  }

  return (
    <>
      <Head title="My portfolio" />
      <MemberHeader title="CPD portfolio" intro={headline || 'Your professional development, in one place.'}>
        {premium && <ButtonLink href={reportUrl} variant="secondary"><FileDown className="size-4" aria-hidden />Download report</ButtonLink>}
        {canAdd && <ButtonLink href="/portfolio/add/"><Plus className="size-4" aria-hidden />Add achievement</ButtonLink>}
      </MemberHeader>

      <Container className="py-8 sm:py-10">
        {premium && <div className="mb-8"><PeriodPicker filters={filters} /></div>}

        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <Stat icon={Clock} value={hours(summary.totalHours)} label={`CPD hours · ${periodLabel}`} />
          <Stat icon={Layers} value={summary.count} label="Achievements" tone="stone" />
          <Stat icon={BadgeCheck} value={hours(summary.verifiedHours)} label="Hours verified by ELTAN" tone="green" />
          <Stat icon={UserRound} value={hours(summary.selfReportedHours)} label="Hours self-reported" tone="stone" />
        </div>

        <div className="mt-8 grid gap-8 lg:grid-cols-[minmax(0,1fr)_20rem]">
          <Card className="p-5 sm:p-7">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-lg font-bold">Record</h2>
              {!canAdd && <span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800">Entry limit reached</span>}
            </div>
            {categories.length > 1 && (
              <div className="mt-4 flex flex-wrap gap-2">{chip('', 'All')}{categories.map((c) => chip(c.value, c.label))}</div>
            )}
            {entries.length ? (
              <ul className="mt-2 divide-y divide-line">{entries.map((entry, i) => <PortfolioEntry key={`${entry.title}-${entry.when}-${i}`} entry={entry} />)}</ul>
            ) : (
              <div className="mt-6 flex flex-col items-center rounded-2xl bg-stone-50 px-6 py-12 text-center">
                <Sparkles className="size-8 text-brand-400" aria-hidden />
                <p className="mt-3 max-w-sm text-stone-600">Nothing recorded for this period yet. ELTAN certificates appear here automatically; add anything else with <strong>Add achievement</strong>.</p>
              </div>
            )}
          </Card>

          <aside className="space-y-5">
            {summary.goalHours && (
              <Card className="p-5">
                <p className="flex items-center gap-2 text-sm font-semibold text-stone-500"><Target className="size-4 text-brand-500" aria-hidden />CPD goal this ELTAN year</p>
                <p className="mt-2 text-lg font-bold">{hours(summary.totalHours)} of {hours(summary.goalHours)} hours</p>
                <div className="mt-3 h-2.5 overflow-hidden rounded-full bg-stone-100">
                  <div className="h-full rounded-full bg-gradient-to-r from-brand-400 to-brand-600 transition-[width] duration-700" style={{ width: `${summary.goalPercent}%` }} />
                </div>
              </Card>
            )}
            {summary.byCategory.length > 0 && (
              <Card className="p-5">
                <p className="mb-3 text-sm font-semibold text-stone-500">By type</p>
                <ul className="space-y-2.5">
                  {summary.byCategory.map((c) => (
                    <li key={c.label} className="flex items-center justify-between gap-3 text-sm"><span>{c.label}</span><span className="font-bold">{c.count}</span></li>
                  ))}
                </ul>
              </Card>
            )}
            <Card className="p-5">
              <ButtonLink href="/portfolio/settings/" variant="secondary" className="w-full"><Settings2 className="size-4" aria-hidden />Goal and sharing</ButtonLink>
              {shareEnabled && <p className="mt-3 flex items-center justify-center gap-1.5 text-sm font-medium text-emerald-700"><Link2 className="size-4" aria-hidden />Your portfolio link is on</p>}
            </Card>
            {!premium && (
              <div className="rounded-[var(--radius-card)] bg-gradient-to-br from-night to-[#3a210c] p-6 text-white">
                <Gem className="size-6 text-brand-300" aria-hidden />
                <p className="mt-3 font-bold">Portfolio Premium</p>
                <p className="mt-1.5 text-sm leading-relaxed text-stone-300">Summaries for any period, a yearly CPD goal, a downloadable report, a shareable link and unlimited entries.</p>
                {uploadAllowance !== null && <p className="mt-3 text-sm font-semibold text-brand-200">{uploadAllowance} entr{uploadAllowance === 1 ? 'y' : 'ies'} left on the free plan.</p>}
                {premiumDescription && <p className="mt-3 text-sm whitespace-pre-line text-stone-300">{premiumDescription}</p>}
              </div>
            )}
          </aside>
        </div>
      </Container>
    </>
  )
}
