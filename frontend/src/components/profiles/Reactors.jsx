import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Clock, UserPlus, UserRoundCheck, X } from 'lucide-react'
import { getJSON, postJSON } from '../../lib/http'
import useDialog from '../../lib/useDialog'
import { Button, cx } from '../ui'
import Avatar from './Avatar'
import { REACTION_STYLE } from './reactionStyle'

function Connect({ person, onChange, onError }) {
  const [busy, setBusy] = useState(false)
  if (person.isMe) return null
  if (person.connection === 'connected') return <span className="inline-flex shrink-0 items-center gap-1.5 text-sm font-semibold text-emerald-700"><UserRoundCheck className="size-4" aria-hidden /><span className="sr-only sm:not-sr-only">Connected</span></span>
  if (person.connection === 'sent') return <span className="inline-flex shrink-0 items-center gap-1.5 text-sm font-semibold text-stone-500"><Clock className="size-4" aria-hidden />Pending</span>
  if (!person.connectUrl) return null
  const connect = async () => {
    setBusy(true); onError('')
    try { onChange((await postJSON(person.connectUrl)).connection) } catch (e) { onError(e.message); setBusy(false) }
  }
  return <Button size="sm" variant="secondary" onClick={connect} disabled={busy} className="shrink-0"><UserPlus className="size-4" aria-hidden />{person.connection === 'received' ? 'Accept' : 'Connect'}</Button>
}

/* Who reacted to a post, with a tab for each reaction. The viewer's connections come first. */
export default function Reactors({ url, reactionKinds, onClose }) {
  const box = useDialog(onClose)
  const [kind, setKind] = useState('')
  const [data, setData] = useState(null)
  const [counts, setCounts] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const wanted = useRef('')

  const load = async (which, page = 1) => {
    wanted.current = which
    setLoading(true); setError('')
    try {
      const result = await getJSON(`${url}?page=${page}${which ? `&kind=${which}` : ''}`)
      if (wanted.current !== which) return                // another tab was chosen meanwhile
      setCounts({ total: result.total, ...result.counts })
      setData((old) => (page > 1 && old ? { ...result, people: [...old.people, ...result.people] } : result))
    } catch { setError('Could not load the reactions. Please try again.') } finally { if (wanted.current === which) setLoading(false) }
  }
  useEffect(() => { load('') }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const choose = (which) => { setKind(which); setData(null); load(which) }

  const tab = (which, label, count, Icon, color) => (
    <button key={which} type="button" role="tab" aria-selected={kind === which} aria-label={`${label}: ${count}`} onClick={() => choose(which)}
      className={cx('flex items-center gap-1.5 border-b-3 px-3 py-2.5 text-sm font-semibold whitespace-nowrap', kind === which ? 'border-brand-500 text-brand-700' : 'border-transparent text-stone-600 hover:bg-stone-50')}>
      {Icon ? <Icon className={cx('size-4.5', color)} aria-hidden /> : <span>{label}</span>}{count}
    </button>
  )

  return createPortal(
    <div ref={box} role="dialog" aria-modal="true" aria-label="Reactions" onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
      className="fixed inset-0 z-[70] flex items-end justify-center bg-black/50 sm:items-center sm:p-6">
      <div className="flex h-[70dvh] w-full max-w-lg animate-toast flex-col overflow-hidden rounded-t-3xl bg-white text-ink sm:h-[32rem] sm:rounded-3xl">
        <div className="flex items-center gap-2 border-b border-line pr-3 pl-2">
          <div role="tablist" aria-label="Reactions" className="flex min-w-0 flex-1 overflow-x-auto [scrollbar-width:none]">
            {counts && tab('', 'All', counts.total)}
            {counts && reactionKinds.filter((r) => counts[r.kind]).map((r) => tab(r.kind, r.label, counts[r.kind], REACTION_STYLE[r.kind].Icon, REACTION_STYLE[r.kind].color))}
            {!counts && <span className="px-3 py-2.5 text-sm font-semibold">Reactions</span>}
          </div>
          <button type="button" onClick={onClose} aria-label="Close" className="grid size-9 shrink-0 place-items-center rounded-full bg-stone-100 hover:bg-stone-200"><X className="size-5" aria-hidden /></button>
        </div>
        {error && <p role="alert" className="px-5 pt-3 text-sm text-red-700">{error}</p>}
        <div className="flex-1 overflow-y-auto overscroll-contain py-2">
          <ul>
            {data?.people.map((p) => {
              const { Icon, bg } = REACTION_STYLE[p.kind] || REACTION_STYLE.like
              return (
                <li key={p.username} className="flex items-center gap-3 px-5 py-2.5">
                  <a href={p.url} className="relative shrink-0" tabIndex={-1} aria-hidden>
                    <Avatar person={p} size="md" />
                    <span className={cx('absolute -right-1 -bottom-1 grid size-5 place-items-center rounded-full text-white ring-2 ring-white', bg)}><Icon className="size-2.5" strokeWidth={3} /></span>
                  </a>
                  <div className="min-w-0 flex-1">
                    <a href={p.url} className="block truncate font-bold hover:underline">{p.name}{p.isMe && <span className="font-medium text-stone-500"> (you)</span>}</a>
                    {p.headline && <p className="truncate text-sm text-stone-500">{p.headline}</p>}
                  </div>
                  <Connect person={p} onError={setError} onChange={(connection) => setData((d) => ({ ...d, people: d.people.map((x) => (x.username === p.username ? { ...x, connection } : x)) }))} />
                </li>
              )
            })}
          </ul>
          {data?.unlisted > 0 && !data.nextPage && <p className="px-5 py-3 text-sm text-stone-500">{data.people.length ? 'And ' : ''}{data.unlisted} {data.unlisted === 1 ? 'member whose profile is' : 'members whose profiles are'} not public.</p>}
          {data?.nextPage && <div className="px-5 py-3"><Button variant="secondary" size="sm" className="w-full" disabled={loading} onClick={() => load(kind, data.nextPage)}>{loading ? 'Loading…' : 'Show more'}</Button></div>}
          {!data && loading && <p role="status" className="px-5 py-8 text-center text-sm text-stone-500">Loading…</p>}
        </div>
      </div>
    </div>,
    document.body,
  )
}
