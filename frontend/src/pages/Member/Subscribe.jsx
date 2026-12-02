import { useState } from 'react'
import { Head, usePage } from '@inertiajs/react'
import {
  ArrowLeft, ArrowRight, Building2, Check, Copy, CreditCard, FileCheck2, Landmark, Lock, ShieldCheck, Upload,
} from 'lucide-react'
import { Alert, Button, Card, Container, Select, cx } from '../../components/ui'
import MemberHeader from '../../components/MemberHeader'

const naira = (n) => `₦${Number(n).toLocaleString('en-NG')}`

function Steps({ step }) {
  const labels = ['Membership', 'Payment method', 'Confirm']
  return (
    <ol className="mb-8 flex items-center gap-2 sm:gap-3">
      {labels.map((label, i) => {
        const n = i + 1
        const done = step > n
        const on = step === n
        return (
          <li key={label} className="flex flex-1 items-center gap-2 sm:gap-3">
            <span className={cx('grid size-8 shrink-0 place-items-center rounded-full text-sm font-bold transition',
              done ? 'bg-brand-500 text-white' : on ? 'bg-ink text-white' : 'bg-stone-200 text-stone-500')}>
              {done ? <Check className="size-4" strokeWidth={3} aria-hidden /> : n}
            </span>
            <span className={cx('hidden text-sm font-semibold sm:block', on ? 'text-ink' : 'text-stone-500')}>{label}</span>
            {n < labels.length && <span className={cx('h-0.5 flex-1 rounded-full', done ? 'bg-brand-400' : 'bg-stone-200')} />}
          </li>
        )
      })}
    </ol>
  )
}

function Choice({ checked, onChange, icon: Icon, title, body, aside, name, value }) {
  return (
    <label className={cx('relative flex cursor-pointer items-start gap-4 rounded-2xl bg-white p-5 ring-2 transition',
      checked ? 'ring-brand-500 shadow-[0_8px_24px_-12px_rgb(230_121_24/0.6)]' : 'ring-line hover:ring-stone-300')}>
      <input type="radio" name={name} value={value} checked={checked} onChange={onChange} className="sr-only" />
      {Icon && <span className={cx('grid size-11 shrink-0 place-items-center rounded-xl', checked ? 'bg-brand-500 text-white' : 'bg-stone-100 text-stone-600')}><Icon className="size-5" aria-hidden /></span>}
      <span className="min-w-0 flex-1">
        <span className="block font-bold">{title}</span>
        {body && <span className="mt-0.5 block text-sm text-stone-500">{body}</span>}
      </span>
      {aside && <span className="shrink-0 text-lg font-extrabold">{aside}</span>}
      <span aria-hidden className={cx('absolute top-4 right-4 grid size-5 place-items-center rounded-full ring-2', checked ? 'bg-brand-500 ring-brand-500' : 'ring-stone-300', aside && 'hidden')}>
        {checked && <Check className="size-3 text-white" strokeWidth={3} />}
      </span>
    </label>
  )
}

function FileField({ name, label, hint, required, error }) {
  const [fileName, setFileName] = useState('')
  return (
    <div>
      <p className="mb-1.5 text-sm font-semibold text-stone-800">{label}{required && <span className="text-brand-600"> *</span>}</p>
      <label className={cx('flex cursor-pointer items-center gap-4 rounded-2xl border-2 border-dashed p-4 transition hover:border-brand-400 hover:bg-brand-50/40',
        fileName ? 'border-emerald-300 bg-emerald-50/50' : error ? 'border-red-300' : 'border-stone-300')}>
        <span className={cx('grid size-11 shrink-0 place-items-center rounded-xl', fileName ? 'bg-emerald-100 text-emerald-700' : 'bg-stone-100 text-stone-500')}>
          {fileName ? <FileCheck2 className="size-5" aria-hidden /> : <Upload className="size-5" aria-hidden />}
        </span>
        <span className="min-w-0">
          <span className="block truncate text-sm font-semibold">{fileName || 'Choose a file'}</span>
          <span className="block text-xs text-stone-500">{hint}</span>
        </span>
        <input type="file" name={name} accept="image/*,.pdf" required={required} className="sr-only"
          onChange={(e) => setFileName(e.target.files?.[0]?.name || '')} />
      </label>
      {error && <p className="mt-1.5 text-sm text-red-700">{error}</p>}
    </div>
  )
}

function CopyValue({ value }) {
  const [done, setDone] = useState(false)
  return (
    <button type="button" aria-label={`Copy ${value}`}
      onClick={async () => { try { await navigator.clipboard.writeText(value); setDone(true); setTimeout(() => setDone(false), 1800) } catch { /* ignore */ } }}
      className="inline-flex items-center gap-1 rounded-full px-2 py-1 text-xs font-semibold text-brand-700 hover:bg-brand-50">
      {done ? <><Check className="size-3.5" />Copied</> : <><Copy className="size-3.5" />Copy</>}
    </button>
  )
}

export default function Subscribe({ errors, values, method: initialMethod, types, states, years, bank, completing, urls }) {
  const { csrfToken } = usePage().props
  const hasErrors = Object.keys(errors).length > 0
  const [data, setData] = useState(values)
  const [method, setMethod] = useState(initialMethod || 'paystack')
  const [step, setStep] = useState(hasErrors ? 3 : completing ? 2 : 1)
  const [problem, setProblem] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const type = types.find((t) => t.value === data.membership_type)
  const fee = type?.fee
  const set = (key) => (e) => setData((d) => ({ ...d, [key]: e.target.value }))
  const stateLabel = states.find((s) => s.value === data.state_chapter)?.label

  const next = () => {
    if (!data.membership_type) return setProblem('Choose a membership type.')
    if (!data.state_chapter) return setProblem('Choose your state chapter.')
    if (!data.eltan_year) return setProblem('Choose an ELTAN year.')
    setProblem('')
    setStep(2)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  return (
    <>
      <Head title={completing ? 'Complete your payment' : 'Membership'} />
      <MemberHeader
        title={completing ? `Pay for ELTAN year ${completing.year}` : 'Become a member'}
        intro={completing ? 'Complete payment for this membership year.' : 'Join or renew your ELTAN membership in three short steps.'}
      />
      <Container size="lg" className="grid gap-8 py-10 lg:grid-cols-[minmax(0,1fr)_19rem]">
        <div className="min-w-0">
          <Steps step={step} />
          {hasErrors && <Alert tone="error" className="mb-6">{errors.__all__ || Object.values(errors)[0]}</Alert>}
          {problem && <Alert tone="error" className="mb-6">{problem}</Alert>}

          {step === 1 && (
            <div className="space-y-8">
              <fieldset>
                <legend className="mb-3 text-lg font-bold">Membership type</legend>
                <div className="grid gap-3 sm:grid-cols-2">
                  {types.map((t) => (
                    <Choice key={t.value} name="type-choice" value={t.value} checked={data.membership_type === t.value}
                      onChange={set('membership_type')} title={t.label} aside={naira(t.fee)}
                      body={t.value.startsWith('New') ? 'First time joining ELTAN' : 'You have been a member before'} />
                  ))}
                </div>
              </fieldset>
              <div className="grid gap-5 sm:grid-cols-2">
                <Select label="State chapter" options={states} placeholder="Choose your chapter…" value={data.state_chapter} onChange={set('state_chapter')} />
                <Select label="ELTAN year" options={years} placeholder="Choose a year…" value={data.eltan_year} onChange={set('eltan_year')} disabled={!!completing} />
              </div>
              <div className="flex justify-end">
                <Button size="lg" onClick={next}>Continue <ArrowRight className="size-4.5" aria-hidden /></Button>
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-6">
              {completing && (
                <div className="grid gap-5 sm:grid-cols-2">
                  <Select label="Membership type" options={types.map((t) => ({ value: t.value, label: `${t.label} (${naira(t.fee)})` }))} value={data.membership_type} onChange={set('membership_type')} />
                  <Select label="State chapter" options={states} placeholder="Choose your chapter…" value={data.state_chapter} onChange={set('state_chapter')} />
                </div>
              )}
              <fieldset>
                <legend className="mb-3 text-lg font-bold">How would you like to pay?</legend>
                <div className="grid gap-3">
                  <Choice name="method-choice" value="paystack" checked={method === 'paystack'} onChange={() => setMethod('paystack')}
                    icon={CreditCard} title="Pay online" body="Card, bank transfer or USSD through Paystack. Your membership is confirmed straight away." />
                  <Choice name="method-choice" value="manual" checked={method === 'manual'} onChange={() => setMethod('manual')}
                    icon={Landmark} title="Bank transfer" body="Transfer to ELTAN’s account and upload your receipt. Confirmed after our team checks it." />
                </div>
              </fieldset>
              <div className="flex justify-between gap-3">
                {completing ? <span /> : <Button variant="secondary" onClick={() => setStep(1)}><ArrowLeft className="size-4" aria-hidden />Back</Button>}
                <Button size="lg" onClick={() => {
                  if (!data.membership_type || !data.state_chapter) return setProblem('Choose a membership type and state chapter.')
                  setProblem(''); setStep(3)
                }}>Continue <ArrowRight className="size-4.5" aria-hidden /></Button>
              </div>
            </div>
          )}

          {step === 3 && (
            <form method="post" encType="multipart/form-data" action={method === 'paystack' ? urls.paystack : urls.manual}
              onSubmit={() => setSubmitting(true)} className="space-y-6">
              <input type="hidden" name="csrfmiddlewaretoken" value={csrfToken} />
              <input type="hidden" name="payment_method" value={method} />
              <input type="hidden" name="membership_type" value={data.membership_type} />
              <input type="hidden" name="state_chapter" value={data.state_chapter} />
              <input type="hidden" name="eltan_year" value={data.eltan_year} />

              {method === 'manual' && (
                <Card className="overflow-hidden">
                  <div className="flex items-center gap-3 border-b border-line bg-stone-50 px-5 py-4">
                    <Building2 className="size-5 text-brand-600" aria-hidden />
                    <p className="font-bold">Transfer {fee ? naira(fee) : 'the fee'} to</p>
                  </div>
                  <dl className="divide-y divide-line">
                    {[['Bank', bank.bank], ['Account number', bank.number], ['Account name', bank.name]].map(([k, v]) => (
                      <div key={k} className="flex items-center justify-between gap-4 px-5 py-3.5">
                        <dt className="text-sm text-stone-500">{k}</dt>
                        <dd className="flex items-center gap-2 font-semibold">
                          <span className={k === 'Account number' ? 'font-mono text-lg tracking-wider' : ''}>{v}</span>
                          {k === 'Account number' && <CopyValue value={v} />}
                        </dd>
                      </div>
                    ))}
                  </dl>
                </Card>
              )}

              <Card className="space-y-5 p-5 sm:p-6">
                <FileField name="qualification_certificate" label="Teaching qualification certificate" required
                  hint="PDF or a photo of your certificate" error={errors.qualification_certificate} />
                {method === 'manual' && (
                  <FileField name="payment_proof" label="Payment receipt" required
                    hint="A screenshot or PDF of your transfer receipt" error={errors.payment_proof} />
                )}
              </Card>

              <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-between">
                <Button type="button" variant="secondary" onClick={() => setStep(2)}><ArrowLeft className="size-4" aria-hidden />Back</Button>
                <Button type="submit" size="lg" disabled={submitting}>
                  {submitting ? 'Please wait…' : method === 'paystack'
                    ? <><Lock className="size-4" aria-hidden />Pay {fee ? naira(fee) : ''} securely</>
                    : <>Submit for review <ArrowRight className="size-4.5" aria-hidden /></>}
                </Button>
              </div>
              {method === 'paystack' && (
                <p className="flex items-center justify-center gap-1.5 text-xs text-stone-500"><ShieldCheck className="size-4 text-emerald-600" aria-hidden />You’ll finish payment on Paystack’s secure page, then come back here.</p>
              )}
            </form>
          )}
        </div>

        <aside className="lg:sticky lg:top-24 lg:self-start">
          <Card className="overflow-hidden">
            <div className="bg-night px-5 py-5 text-white">
              <p className="text-sm text-stone-400">Total</p>
              <p className="text-3xl font-extrabold">{fee ? naira(fee) : '—'}</p>
            </div>
            <dl className="space-y-3 p-5 text-sm">
              <div className="flex justify-between gap-3"><dt className="text-stone-500">Membership</dt><dd className="text-right font-semibold">{type?.label || '—'}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-stone-500">ELTAN year</dt><dd className="font-semibold">{data.eltan_year || '—'}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-stone-500">State chapter</dt><dd className="text-right font-semibold">{stateLabel || '—'}</dd></div>
              {step === 3 && <div className="flex justify-between gap-3"><dt className="text-stone-500">Paying by</dt><dd className="font-semibold">{method === 'paystack' ? 'Paystack' : 'Bank transfer'}</dd></div>}
            </dl>
          </Card>
        </aside>
      </Container>
    </>
  )
}
