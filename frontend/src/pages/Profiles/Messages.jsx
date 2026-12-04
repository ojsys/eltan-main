import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Head, router } from '@inertiajs/react'
import {
  Archive, ArchiveRestore, ArrowLeft, Ban, Bell, BellOff, Check, CheckCheck, Crown, Download, FileText, Flag, Inbox,
  Lock, LogOut, MessageSquare, MoreHorizontal, Paperclip, PenLine, Search, SendHorizontal, Settings, SquarePen,
  Trash2, Undo2, UserMinus, UserPlus, UsersRound, X,
} from 'lucide-react'
import { AppLink } from '../../lib/links'
import { ago } from '../../lib/format'
import { csrfToken } from '../../lib/csrf'
import { getJSON, postForm, postJSON } from '../../lib/http'
import { Button, ButtonLink, Container, cx } from '../../components/ui'
import Avatar from '../../components/profiles/Avatar'

/* How often to ask for changes. There is no push on the hosting, so the page
   asks often while someone is chatting and backs off when they are not. */
const FAST_MS = 1500     // typing or reading in the last half-minute
const IDLE_MS = 6000     // page open, nobody touching it
const HIDDEN_MS = 20000  // tab in the background: enough for desktop alerts
const ACTIVE_FOR_MS = 30000

/* ---- helpers ------------------------------------------------------------ */

function dayLabel(value) {
  const d = new Date(value)
  const today = new Date()
  const yesterday = new Date(); yesterday.setDate(today.getDate() - 1)
  if (d.toDateString() === today.toDateString()) return 'Today'
  if (d.toDateString() === yesterday.toDateString()) return 'Yesterday'
  return d.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', ...(d.getFullYear() !== today.getFullYear() && { year: 'numeric' }) })
}

const timeOf = (value) => new Date(value).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })

function Linkified({ text }) {
  return text.split(/(https?:\/\/[^\s]+)/g).map((part, i) => (/^https?:\/\//.test(part)
    ? <a key={i} href={part} target="_blank" rel="noopener noreferrer nofollow" className="underline underline-offset-2 break-all">{part}</a>
    : <span key={i}>{part}</span>))
}

/* Several values under one name (people=1&people=2), which Django reads with getlist. */
async function postFields(url, fields) {
  const body = new FormData()
  Object.entries(fields).forEach(([key, value]) => {
    if (Array.isArray(value)) value.forEach((v) => body.append(key, v))
    else if (value !== undefined && value !== null) body.append(key, value)
  })
  const response = await fetch(url, { method: 'POST', body, credentials: 'same-origin',
    headers: { Accept: 'application/json', 'X-CSRFToken': csrfToken(), 'X-Requested-With': 'XMLHttpRequest' } })
  const json = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(json.error || 'Something went wrong. Please try again.')
  return json
}

/* Remembers when the reader last touched the page, to choose how often to ask for news. */
function useActivity() {
  const last = useRef(Date.now())
  useEffect(() => {
    const touch = () => { last.current = Date.now() }
    const events = ['keydown', 'pointerdown', 'pointermove', 'focus', 'scroll']
    events.forEach((e) => window.addEventListener(e, touch, { passive: true, capture: true }))
    return () => events.forEach((e) => window.removeEventListener(e, touch, { capture: true }))
  }, [])
  return useCallback(() => {
    if (document.hidden) return HIDDEN_MS
    return Date.now() - last.current < ACTIVE_FOR_MS ? FAST_MS : IDLE_MS
  }, [])
}

/* A self-scheduling poll whose pace can change between calls. */
function usePoll(fn, delay, deps) {
  useEffect(() => {
    let stopped = false
    let timer
    const run = async () => {
      if (stopped) return
      try { await fn() } catch { /* try again next time */ }
      if (!stopped) timer = setTimeout(run, delay())
    }
    timer = setTimeout(run, delay())
    const wake = () => { if (!document.hidden) { clearTimeout(timer); run() } }
    document.addEventListener('visibilitychange', wake)
    return () => { stopped = true; clearTimeout(timer); document.removeEventListener('visibilitychange', wake) }
  }, deps) // eslint-disable-line react-hooks/exhaustive-deps
}

/* ---- desktop alerts ------------------------------------------------------ */

const ALERTS_KEY = 'eltan.messageAlerts'
const alertsOn = () => typeof Notification !== 'undefined' && Notification.permission === 'granted' && localStorage.getItem(ALERTS_KEY) === 'on'

function useDesktopAlerts(conversations) {
  const seen = useRef(null)
  useEffect(() => {
    const latest = Object.fromEntries(conversations.map((c) => [c.id, c.at]))
    if (seen.current && alertsOn() && document.hidden) {
      conversations.filter((c) => c.unread && c.at !== seen.current[c.id]).slice(0, 3).forEach((c) => {
        const note = new Notification(c.title, { body: c.preview, tag: `eltan-conversation-${c.id}`, icon: c.faces[0]?.photo || undefined })
        note.onclick = () => { window.focus(); router.visit(c.url); note.close() }
      })
    }
    seen.current = latest
  }, [conversations])
}

function AlertsToggle() {
  const supported = typeof Notification !== 'undefined'
  const [on, setOn] = useState(supported && alertsOn())
  if (!supported) return null
  const toggle = async () => {
    if (on) { localStorage.setItem(ALERTS_KEY, 'off'); setOn(false); return }
    const permission = Notification.permission === 'granted' ? 'granted' : await Notification.requestPermission()
    if (permission === 'granted') { localStorage.setItem(ALERTS_KEY, 'on'); setOn(true) }
  }
  const label = on ? 'Desktop alerts are on' : Notification.permission === 'denied' ? 'Desktop alerts are blocked in your browser settings' : 'Turn on desktop alerts for new messages'
  return (
    <button type="button" onClick={toggle} disabled={!on && Notification.permission === 'denied'} title={label} aria-label={label} aria-pressed={on}
      className={cx('grid size-9 place-items-center rounded-full hover:bg-stone-100', on ? 'text-brand-600' : 'text-stone-500 hover:text-ink')}>
      {on ? <Bell className="size-4.5" aria-hidden /> : <BellOff className="size-4.5" aria-hidden />}
    </button>
  )
}

/* ---- faces ---------------------------------------------------------------- */

function Faces({ faces, isGroup, size = 'sm' }) {
  if (!isGroup) return <Avatar person={faces[0]} size={size} />
  const box = size === 'sm' ? 'size-10' : 'size-12'
  return (
    <span className={cx('relative shrink-0', box)} aria-hidden>
      {faces[1] ? (
        <>
          <Avatar person={faces[0]} size="xs" className="absolute top-0 left-0 ring-2 ring-white" />
          <Avatar person={faces[1]} size="xs" className="absolute right-0 bottom-0 ring-2 ring-white" />
        </>
      ) : <span className={cx('grid place-items-center rounded-full bg-stone-200 text-stone-500', box)}><UsersRound className="size-5" /></span>}
    </span>
  )
}

/* ---- people picker (new message, add to group) ----------------------------- */

function PeoplePicker({ url, chosen, onChange, exclude = [], max }) {
  const [query, setQuery] = useState('')
  const [found, setFound] = useState([])
  const input = useRef(null)
  useEffect(() => {
    if (query.trim().length < 2) { setFound([]); return undefined }
    const t = setTimeout(async () => {
      try { setFound((await getJSON(`${url}?q=${encodeURIComponent(query.trim())}`)).people) } catch { setFound([]) }
    }, 200)
    return () => clearTimeout(t)
  }, [query, url])
  const ids = new Set([...chosen.map((p) => p.id), ...exclude])
  return (
    <div>
      <div className="flex flex-wrap items-center gap-1.5 rounded-xl bg-white px-2 py-1.5 ring-1 ring-stone-300 focus-within:ring-2 focus-within:ring-brand-500">
        {chosen.map((p) => (
          <span key={p.id} className="flex items-center gap-1.5 rounded-full bg-brand-50 py-0.5 pr-1 pl-0.5 text-sm font-semibold text-brand-900 ring-1 ring-brand-200">
            <Avatar person={p} size="xs" className="size-6 text-[0.55rem]" />{p.name}
            <button type="button" onClick={() => { onChange(chosen.filter((c) => c.id !== p.id)); input.current?.focus() }} aria-label={`Remove ${p.name}`} className="grid size-5 place-items-center rounded-full hover:bg-brand-100"><X className="size-3" aria-hidden /></button>
          </span>
        ))}
        <label className="sr-only" htmlFor="people-search">Type a name</label>
        <input id="people-search" ref={input} autoFocus value={query} onChange={(e) => setQuery(e.target.value)} placeholder={chosen.length ? 'Add someone else…' : 'Type a name…'}
          disabled={max && chosen.length >= max} className="min-w-32 flex-1 bg-transparent px-1.5 py-1 text-sm focus:outline-none" />
      </div>
      {found.filter((p) => !ids.has(p.id)).length > 0 && (
        <ul className="mt-1 max-h-60 overflow-y-auto rounded-xl bg-white p-1 shadow-lg ring-1 ring-line">
          {found.filter((p) => !ids.has(p.id)).map((p) => (
            <li key={p.id}>
              <button type="button" onClick={() => { onChange([...chosen, p]); setQuery(''); input.current?.focus() }} className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left hover:bg-stone-50">
                <Avatar person={p} size="xs" /><span className="min-w-0"><span className="block truncate text-sm font-semibold">{p.name}</span>{p.headline && <span className="block truncate text-xs text-stone-500">{p.headline}</span>}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {query.trim().length >= 2 && !found.length && <p className="mt-2 px-1 text-xs text-stone-500">No members found by that name.</p>}
    </div>
  )
}

/* ---- the inbox ---------------------------------------------------------- */

function ConversationList({ conversations, activeId, showingArchived, urls, hidden, canStart, onNew }) {
  const [query, setQuery] = useState('')
  const shown = conversations.filter((c) => c.title.toLowerCase().includes(query.trim().toLowerCase()))
  return (
    <section aria-label="Conversations" className={cx('flex min-h-0 min-w-0 flex-col border-line lg:border-r', hidden && 'hidden lg:flex')}>
      <div className="flex items-center gap-1 border-b border-line px-4 py-3">
        <h1 className="flex-1 text-lg font-bold">Messaging</h1>
        <AlertsToggle />
        <AppLink href={urls.settings} className="grid size-9 place-items-center rounded-full text-stone-500 hover:bg-stone-100 hover:text-ink" aria-label="Messaging settings" title="Messaging settings">
          <Settings className="size-4.5" aria-hidden />
        </AppLink>
        {canStart && (
          <button type="button" onClick={onNew} className="grid size-9 place-items-center rounded-full text-brand-700 hover:bg-brand-50" aria-label="New message" title="New message">
            <SquarePen className="size-4.5" aria-hidden />
          </button>
        )}
      </div>
      <div className="border-b border-line p-3">
        <label className="flex items-center gap-2 rounded-xl bg-stone-100 px-3 py-2 focus-within:ring-2 focus-within:ring-brand-500">
          <Search className="size-4 text-stone-400" aria-hidden />
          <span className="sr-only">Search conversations</span>
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search conversations" className="min-w-0 flex-1 bg-transparent text-sm focus:outline-none" />
        </label>
        <div className="mt-3 flex gap-1 text-sm font-semibold">
          {[[false, 'Inbox', Inbox, urls.inbox], [true, 'Archived', Archive, `${urls.inbox}?archived=1`]].map(([archived, label, Icon, href]) => (
            <AppLink key={label} href={href} aria-current={showingArchived === archived ? 'page' : undefined}
              className={cx('flex items-center gap-1.5 rounded-full px-3 py-1.5', showingArchived === archived ? 'bg-ink text-white' : 'text-stone-600 hover:bg-stone-100')}>
              <Icon className="size-3.5" aria-hidden />{label}
            </AppLink>
          ))}
        </div>
      </div>
      <ul className="min-h-0 flex-1 overflow-y-auto">
        {shown.map((c) => (
          <li key={c.id}>
            <AppLink href={`${c.url}${showingArchived ? '?archived=1' : ''}`} preserveScroll aria-current={c.id === activeId ? 'page' : undefined}
              className={cx('flex items-center gap-3 border-l-4 px-4 py-3 transition', c.id === activeId ? 'border-brand-500 bg-brand-50/60' : 'border-transparent hover:bg-stone-50')}>
              <Faces faces={c.faces} isGroup={c.isGroup} />
              <div className="min-w-0 flex-1">
                <div className="flex items-baseline justify-between gap-2">
                  <p className={cx('truncate', c.unread ? 'font-extrabold' : 'font-semibold', c.left && 'text-stone-500')}>{c.title}</p>
                  <span className={cx('shrink-0 text-xs', c.unread ? 'font-bold text-brand-700' : 'text-stone-400')}>{ago(c.at)}</span>
                </div>
                <p className={cx('truncate text-sm', c.unread ? 'font-semibold text-ink' : 'text-stone-500')}>{c.left ? 'You left this group' : c.preview}</p>
              </div>
              {c.unread && <span className="size-2.5 shrink-0 rounded-full bg-brand-600" aria-label="Unread" />}
            </AppLink>
          </li>
        ))}
        {!shown.length && (
          <li className="px-6 py-12 text-center text-sm text-stone-500">
            {query ? 'No conversations match.' : showingArchived ? 'Nothing archived.' : (
              <>
                <MessageSquare className="mx-auto mb-3 size-8 text-stone-300" aria-hidden />
                No messages yet. Start one with <strong>New message</strong>, or from a colleague’s eProfile.
                {canStart && <div className="mt-4"><Button size="sm" variant="secondary" onClick={onNew}><SquarePen className="size-4" aria-hidden />New message</Button></div>}
              </>
            )}
          </li>
        )}
      </ul>
    </section>
  )
}

/* ---- one message ------------------------------------------------------- */

function Bubble({ message, first, last, isGroup, onUnsend, onReport }) {
  const [menu, setMenu] = useState(false)
  if (message.system) {
    return <p className="py-2 text-center text-xs font-medium text-stone-500">{message.body} · {timeOf(message.at)}</p>
  }
  const mine = message.mine
  const showSender = isGroup && !mine && first
  return (
    <div className={cx('flex items-end gap-2', mine ? 'justify-end' : 'justify-start')}>
      {isGroup && !mine && (last ? <Avatar person={message.sender} size="xs" className="mb-0.5" /> : <span className="w-8 shrink-0" />)}
      <div className={cx('group flex min-w-0 items-end gap-1.5', mine ? 'flex-row-reverse' : 'flex-row')}>
        <div className="min-w-0 max-w-[min(34rem,78vw)]">
          {showSender && <p className="mb-0.5 ml-3 text-xs font-semibold text-stone-500">{message.sender?.name}</p>}
          {message.deleted ? (
            <p className="rounded-2xl px-3.5 py-2 text-sm text-stone-400 italic ring-1 ring-stone-200">This message was deleted</p>
          ) : (
            <div className={cx('text-[0.95rem] leading-relaxed rounded-2xl',
              mine ? 'bg-brand-600 text-white' : 'bg-white text-ink ring-1 ring-line',
              first && (mine ? 'rounded-tr-md' : 'rounded-tl-md'), message.pending && 'opacity-60')}>
              {message.attachment && (
                message.attachment.image ? (
                  <a href={message.attachment.url} target="_blank" rel="noreferrer" className="block p-1">
                    <img src={message.attachment.url} alt={message.attachment.name} className="max-h-72 rounded-xl object-cover" loading="lazy" />
                  </a>
                ) : (
                  <a href={message.attachment.url} className={cx('m-1 flex items-center gap-3 rounded-xl px-3 py-2.5', mine ? 'bg-white/15 hover:bg-white/25' : 'bg-stone-50 hover:bg-stone-100')}>
                    <FileText className="size-5 shrink-0" aria-hidden />
                    <span className="min-w-0 truncate text-sm font-semibold">{message.attachment.name}</span>
                    <Download className="size-4 shrink-0 opacity-70" aria-hidden />
                  </a>
                )
              )}
              {message.body && <p className="px-3.5 py-2 whitespace-pre-wrap [overflow-wrap:anywhere]"><Linkified text={message.body} /></p>}
            </div>
          )}
        </div>
        {!message.pending && !message.deleted && (
          <div className="relative opacity-0 transition group-hover:opacity-100 focus-within:opacity-100">
            {(message.canUnsend || message.reportUrl) && (
              <button type="button" onClick={() => setMenu((m) => !m)} aria-label="Message options" aria-expanded={menu}
                className="grid size-7 place-items-center rounded-full text-stone-400 hover:bg-stone-100 hover:text-ink">
                <MoreHorizontal className="size-4" aria-hidden />
              </button>
            )}
            {menu && (
              <div className={cx('absolute bottom-8 z-10 w-48 rounded-xl bg-white p-1 text-sm shadow-lg ring-1 ring-line', mine ? 'right-0' : 'left-0')}>
                {message.canUnsend && <button type="button" onClick={() => { setMenu(false); onUnsend(message) }} className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left hover:bg-stone-50"><Undo2 className="size-4" aria-hidden />Delete for everyone</button>}
                {message.reportUrl && <button type="button" onClick={() => { setMenu(false); onReport(message) }} className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-red-700 hover:bg-red-50"><Flag className="size-4" aria-hidden />Report message</button>}
              </div>
            )}
          </div>
        )}
        {last && <span className="mb-1 shrink-0 text-[0.7rem] text-stone-400 opacity-0 transition group-hover:opacity-100">{timeOf(message.at)}</span>}
      </div>
    </div>
  )
}

function ReportForm({ message, reasons, onDone }) {
  const [reason, setReason] = useState('')
  const [details, setDetails] = useState('')
  const [state, setState] = useState('')
  const submit = async (e) => {
    e.preventDefault()
    try { await postJSON(message.reportUrl, { reason, details }); setState('sent') } catch (err) { setState(err.message) }
  }
  return (
    <form onSubmit={submit} className="border-t border-line bg-red-50/60 px-4 py-3 text-sm">
      {state === 'sent' ? (
        <div className="flex items-center justify-between gap-3"><p className="font-semibold text-emerald-800"><Check className="mr-1 inline size-4" aria-hidden />Thank you. An ELTAN moderator will look at it.</p><button type="button" onClick={onDone} className="font-semibold text-stone-600 hover:text-ink">Close</button></div>
      ) : (
        <>
          <p className="font-bold">Report this message</p>
          <p className="text-stone-600">Moderators see the reported message and the few before it, nothing else from your conversation.</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <label className="sr-only" htmlFor="report-reason">Reason</label>
            <select id="report-reason" required value={reason} onChange={(e) => setReason(e.target.value)} className="rounded-lg border-0 bg-white py-2 pr-8 pl-3 ring-1 ring-stone-300">
              <option value="">Choose a reason…</option>
              {reasons.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
            </select>
            <label className="sr-only" htmlFor="report-details">Details</label>
            <input id="report-details" value={details} onChange={(e) => setDetails(e.target.value)} maxLength={1000} placeholder="Anything else (optional)" className="min-w-0 flex-1 rounded-lg border-0 bg-white px-3 py-2 ring-1 ring-stone-300" />
            <button type="submit" className="rounded-full bg-red-600 px-4 py-2 font-semibold text-white hover:bg-red-700">Report</button>
            <button type="button" onClick={onDone} className="rounded-full px-3 py-2 font-semibold text-stone-600 hover:bg-white">Cancel</button>
          </div>
          {state && <p className="mt-2 text-red-700">{state}</p>}
        </>
      )}
    </form>
  )
}

/* ---- composer ------------------------------------------------------------ */

function Composer({ onSend, onTyping, disabled, reason, placeholder }) {
  const [body, setBody] = useState('')
  const [file, setFile] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const box = useRef(null)
  const fileInput = useRef(null)
  const lastTyping = useRef(0)

  if (disabled) {
    return (
      <div className="flex items-center gap-3 border-t border-line bg-stone-50 px-4 py-4 text-sm text-stone-600">
        <Lock className="size-4 shrink-0" aria-hidden /><span>{reason}</span>
        {reason.includes('Renew') && <ButtonLink href="/subscribe/" size="sm" className="ml-auto">Renew</ButtonLink>}
      </div>
    )
  }

  const send = async (e) => {
    e?.preventDefault()
    if (busy || (!body.trim() && !file)) return
    setBusy(true); setError('')
    try {
      await onSend(body, file)
      setBody(''); setFile(null)
      if (box.current) box.current.style.height = 'auto'
      if (fileInput.current) fileInput.current.value = ''
    } catch (err) { setError(err.message) } finally { setBusy(false); box.current?.focus() }
  }

  const typed = (value) => {
    setBody(value)
    // Tell the others at most every three seconds; the server's lease runs six.
    if (onTyping && value.trim() && Date.now() - lastTyping.current > 3000) {
      lastTyping.current = Date.now()
      onTyping()
    }
  }

  return (
    <form onSubmit={send} className="border-t border-line bg-white p-3">
      {file && (
        <div className="mb-2 flex items-center gap-2 rounded-xl bg-stone-50 px-3 py-2 text-sm ring-1 ring-line">
          <FileText className="size-4 text-stone-500" aria-hidden /><span className="min-w-0 flex-1 truncate font-semibold">{file.name}</span>
          <span className="text-xs text-stone-500">{Math.ceil(file.size / 1024)} KB</span>
          <button type="button" onClick={() => { setFile(null); if (fileInput.current) fileInput.current.value = '' }} aria-label="Remove attachment" className="grid size-6 place-items-center rounded-full hover:bg-stone-200"><X className="size-3.5" aria-hidden /></button>
        </div>
      )}
      <div className="flex items-end gap-2">
        <input ref={fileInput} type="file" className="sr-only" id="message-file" accept=".pdf,.doc,.docx,.ppt,.pptx,.jpg,.jpeg,.png,.webp"
          onChange={(e) => { const f = e.target.files?.[0]; if (f && f.size > 5 * 1024 * 1024) { setError('Attachments can be up to 5 MB.'); e.target.value = '' } else setFile(f || null) }} />
        <label htmlFor="message-file" className="grid size-10 shrink-0 cursor-pointer place-items-center rounded-full text-stone-500 hover:bg-stone-100 hover:text-ink" title="Attach a file (PDF, Word, PowerPoint or a photo, up to 5 MB)">
          <Paperclip className="size-5" aria-hidden /><span className="sr-only">Attach a file</span>
        </label>
        <label htmlFor="message-body" className="sr-only">Write a message</label>
        <textarea id="message-body" ref={box} rows={1} maxLength={4000} value={body} placeholder={placeholder || 'Write a message…'}
          onChange={(e) => { typed(e.target.value); e.target.style.height = 'auto'; e.target.style.height = `${Math.min(e.target.scrollHeight, 180)}px` }}
          onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) send(e) }}
          className="max-h-[180px] min-h-10 flex-1 resize-none rounded-2xl border-0 bg-stone-100 px-4 py-2.5 text-[0.95rem] focus:bg-white focus:ring-2 focus:ring-brand-500 focus:outline-none" />
        <button type="submit" disabled={busy || (!body.trim() && !file)} aria-label="Send"
          className="grid size-10 shrink-0 place-items-center rounded-full bg-brand-600 text-white transition hover:bg-brand-700 disabled:bg-stone-200 disabled:text-stone-400">
          <SendHorizontal className="size-4.5" aria-hidden />
        </button>
      </div>
      <p className="mt-1.5 pl-12 text-[0.7rem] text-stone-400">{error ? <span className="text-red-600">{error}</span> : 'Enter to send · Shift + Enter for a new line'}</p>
    </form>
  )
}

function Typing({ names }) {
  if (!names.length) return null
  const who = names.length === 1 ? `${names[0]} is` : names.length === 2 ? `${names[0]} and ${names[1]} are` : 'Several people are'
  return (
    <p className="flex items-center gap-2 px-5 pb-1 text-xs text-stone-500" aria-live="polite">
      <span className="flex gap-0.5" aria-hidden>
        {[0, 1, 2].map((i) => <span key={i} className="size-1.5 animate-bounce rounded-full bg-stone-400" style={{ animationDelay: `${i * 150}ms` }} />)}
      </span>
      {who} typing…
    </p>
  )
}

/* ---- group details ---------------------------------------------------------- */

function GroupPanel({ thread, members, urls, onClose }) {
  const [name, setName] = useState(thread.groupName)
  const [adding, setAdding] = useState([])
  const [error, setError] = useState('')
  const add = async () => {
    setError('')
    try { await postFields(thread.urls.add, { people: adding.map((p) => p.id) }); setAdding([]); router.reload({ only: ['thread', 'conversations'] }) } catch (e) { setError(e.message) }
  }
  return (
    <aside aria-label="Group details" className="flex min-h-0 w-full flex-col border-line bg-white sm:w-80 sm:border-l">
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <p className="font-bold">Group details</p>
        <button type="button" onClick={onClose} aria-label="Close group details" className="grid size-8 place-items-center rounded-full hover:bg-stone-100"><X className="size-4" aria-hidden /></button>
      </div>
      <div className="min-h-0 flex-1 space-y-6 overflow-y-auto p-4">
        {thread.urls.rename && (
          <form onSubmit={(e) => { e.preventDefault(); postForm(thread.urls.rename, { title: name }) }}>
            <label htmlFor="group-name" className="text-xs font-bold tracking-wide text-stone-500 uppercase">Group name</label>
            <div className="mt-1.5 flex gap-2">
              <input id="group-name" value={name} onChange={(e) => setName(e.target.value)} maxLength={100} placeholder="Name this group"
                className="min-w-0 flex-1 rounded-lg border-0 px-3 py-2 text-sm ring-1 ring-stone-300 focus:ring-2 focus:ring-brand-500" />
              <Button type="submit" size="sm" variant="secondary" disabled={name === thread.groupName}><PenLine className="size-4" aria-hidden />Save</Button>
            </div>
          </form>
        )}
        <div>
          <p className="text-xs font-bold tracking-wide text-stone-500 uppercase">{members.length} people</p>
          <ul className="mt-2 space-y-1">
            {members.map((m) => (
              <li key={m.id} className="flex items-center gap-3 rounded-lg px-1 py-1.5">
                <Avatar person={m} size="xs" />
                <div className="min-w-0 flex-1">
                  {m.url ? <AppLink href={m.url} className="block truncate text-sm font-semibold hover:underline">{m.name}{m.isMe && ' (you)'}</AppLink>
                    : <p className="truncate text-sm font-semibold">{m.name}{m.isMe && ' (you)'}</p>}
                  {m.isAdmin && <p className="flex items-center gap-1 text-xs text-amber-700"><Crown className="size-3" aria-hidden />Admin</p>}
                </div>
                {m.removeUrl && (
                  <button type="button" onClick={() => window.confirm(`Remove ${m.name} from the group?`) && postForm(m.removeUrl)} aria-label={`Remove ${m.name}`} title="Remove from group"
                    className="grid size-8 place-items-center rounded-full text-stone-400 hover:bg-red-50 hover:text-red-700"><UserMinus className="size-4" aria-hidden /></button>
                )}
              </li>
            ))}
          </ul>
        </div>
        {thread.urls.add && (
          <div>
            <p className="text-xs font-bold tracking-wide text-stone-500 uppercase">Add people</p>
            <div className="mt-2"><PeoplePicker url={urls.people} chosen={adding} onChange={setAdding} exclude={members.map((m) => m.id)} /></div>
            {adding.length > 0 && <Button size="sm" className="mt-2" onClick={add}><UserPlus className="size-4" aria-hidden />Add {adding.length === 1 ? adding[0].name : `${adding.length} people`}</Button>}
            <p className="mt-2 text-xs text-stone-500">People you add see messages from now on, not what came before.</p>
            {error && <p className="mt-2 text-sm text-red-700">{error}</p>}
          </div>
        )}
        {thread.urls.leave && (
          <Button variant="ghost" className="w-full text-red-700" onClick={() => window.confirm('Leave this group? You keep what was said while you were in it.') && postForm(thread.urls.leave)}>
            <LogOut className="size-4" aria-hidden />Leave group
          </Button>
        )}
      </div>
    </aside>
  )
}

/* ---- a conversation ----------------------------------------------------- */

function ThreadHeader({ thread, title, members, onBack, onDetails }) {
  const [menu, setMenu] = useState(false)
  const act = (url, data, question) => { setMenu(false); if (!question || window.confirm(question)) postForm(url, data) }
  const other = thread?.other
  return (
    <header className="flex items-center gap-3 border-b border-line px-3 py-2.5 sm:px-4">
      <button type="button" onClick={onBack} className="grid size-9 place-items-center rounded-full hover:bg-stone-100 lg:hidden" aria-label="Back to conversations"><ArrowLeft className="size-5" aria-hidden /></button>
      {thread?.isGroup ? (
        <button type="button" onClick={onDetails} className="flex min-w-0 flex-1 items-center gap-3 rounded-xl text-left hover:bg-stone-50">
          <Faces faces={members.filter((m) => !m.isMe).slice(0, 2)} isGroup />
          <span className="min-w-0">
            <span className="block truncate font-bold">{title}</span>
            <span className="block truncate text-xs text-stone-500">{thread.left ? 'You left this group' : `${members.length} people · group details`}</span>
          </span>
        </button>
      ) : (
        <>
          <Avatar person={other} size="sm" />
          <div className="min-w-0 flex-1">
            {other?.url ? <AppLink href={other.url} className="block truncate font-bold hover:underline">{other.name}</AppLink> : <p className="truncate font-bold">{other?.name}</p>}
            {other?.headline && <p className="truncate text-xs text-stone-500">{other.headline}</p>}
          </div>
        </>
      )}
      {thread?.id && (
        <div className="relative">
          <button type="button" onClick={() => setMenu((m) => !m)} aria-expanded={menu} aria-label="Conversation options" className="grid size-9 place-items-center rounded-full text-stone-500 hover:bg-stone-100 hover:text-ink"><MoreHorizontal className="size-5" aria-hidden /></button>
          {menu && (
            <div className="absolute right-0 z-20 mt-1 w-60 rounded-xl bg-white p-1 text-sm shadow-lg ring-1 ring-line">
              {thread.isGroup && <button type="button" onClick={() => { setMenu(false); onDetails() }} className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left hover:bg-stone-50"><UsersRound className="size-4" aria-hidden />Group details</button>}
              <button type="button" onClick={() => act(thread.urls.archive, { archived: thread.archived ? '0' : '1' })} className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left hover:bg-stone-50">
                {thread.archived ? <><ArchiveRestore className="size-4" aria-hidden />Move to inbox</> : <><Archive className="size-4" aria-hidden />Archive</>}
              </button>
              <button type="button" onClick={() => act(thread.urls.clear, {}, 'Delete this conversation for you? Everyone else keeps their copy.')} className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left hover:bg-stone-50"><Trash2 className="size-4" aria-hidden />Delete conversation</button>
              {thread.urls.leave && <button type="button" onClick={() => act(thread.urls.leave, {}, 'Leave this group? You keep what was said while you were in it.')} className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-red-700 hover:bg-red-50"><LogOut className="size-4" aria-hidden />Leave group</button>}
              {thread.urls.block && (
                <button type="button" onClick={() => act(thread.urls.block, { unblock: thread.blockedByMe ? '1' : '0', next: window.location.pathname },
                  thread.blockedByMe ? null : `Block ${other.name}? Neither of you will be able to message the other. They are not told.`)}
                  className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-red-700 hover:bg-red-50">
                  <Ban className="size-4" aria-hidden />{thread.blockedByMe ? `Unblock ${other.name}` : `Block ${other.name}`}
                </button>
              )}
            </div>
          )}
        </div>
      )}
    </header>
  )
}

function Thread({ thread: initial, reasons, urls, onBack, pace }) {
  const [messages, setMessages] = useState(initial.messages)
  const [readers, setReaders] = useState(initial.readers)
  const [typing, setTyping] = useState(initial.typing)
  const [title, setTitle] = useState(initial.title)
  const [members, setMembers] = useState(initial.members || [])
  const [can, setCan] = useState({ canSend: initial.canSend, reason: initial.cannotSendReason })
  const [reporting, setReporting] = useState(null)
  const [details, setDetails] = useState(false)
  const scroller = useRef(null)
  const lastId = useRef(0)
  lastId.current = messages.reduce((max, m) => (typeof m.id === 'number' && m.id > max ? m.id : max), 0)

  useEffect(() => { setTitle(initial.title); setMembers(initial.members || []) }, [initial.title, initial.members])

  // Keep to the bottom when something new arrives, unless the reader has scrolled up.
  const nearBottom = useRef(true)
  useEffect(() => {
    const el = scroller.current
    if (el && nearBottom.current) el.scrollTop = el.scrollHeight
  }, [messages.length, typing.length])

  usePoll(async () => {
    const data = await getJSON(`${urls.updates}?conversation=${initial.id}&after=${lastId.current}&visible=${document.hidden ? 0 : 1}`)
    if (!data.thread) return
    const deleted = new Set(data.thread.deletedIds)
    setMessages((current) => {
      const known = new Set(current.map((m) => m.id))
      return [...current.map((m) => (deleted.has(m.id) && !m.deleted ? { ...m, deleted: true, body: '', attachment: null } : m)),
        ...data.thread.messages.filter((m) => !known.has(m.id))]
    })
    setReaders(data.thread.readers)
    setTyping(data.thread.typing)
    setTitle(data.thread.title)
    if (data.thread.members) setMembers(data.thread.members)
    setCan({ canSend: data.thread.canSend, reason: data.thread.cannotSendReason })
    window.dispatchEvent(new CustomEvent('eltan:inbox', { detail: data }))
  }, pace, [initial.id, urls.updates])

  const send = async (body, file) => {
    const temp = { id: `tmp-${Date.now()}`, mine: true, body, at: new Date().toISOString(), pending: true,
      attachment: file ? { name: file.name, url: '#', image: false } : null }
    nearBottom.current = true
    setMessages((m) => [...m, temp])
    try {
      const result = await postJSON(initial.urls.send, { body, attachment: file })
      setMessages((m) => {
        const without = m.filter((x) => x.id !== temp.id)
        return without.some((x) => x.id === result.message.id) ? without : [...without, result.message]
      })
    } catch (err) {
      setMessages((m) => m.filter((x) => x.id !== temp.id))
      throw err
    }
  }

  const unsend = async (message) => {
    try {
      await postJSON(message.unsendUrl)
      setMessages((m) => m.map((x) => (x.id === message.id ? { ...x, deleted: true, body: '', attachment: null } : x)))
    } catch (err) { window.alert(err.message) }
  }

  // The receipt belongs under my own latest message, so only when I wrote last.
  const lastMessage = [...messages].reverse().find((m) => !m.system)
  const lastMine = lastMessage?.mine && !lastMessage.pending && !lastMessage.deleted ? lastMessage : null
  const seenBy = lastMine ? readers.filter((r) => r.readAt && new Date(r.readAt) >= new Date(lastMine.at)).map((r) => r.name) : []
  const receipt = !lastMine ? null : initial.isGroup
    ? (seenBy.length ? `Seen by ${seenBy.length > 3 ? `${seenBy.slice(0, 3).join(', ')} and ${seenBy.length - 3} more` : seenBy.join(', ')}` : 'Sent')
    : (seenBy.length ? 'Seen' : 'Sent')

  let lastDay = ''
  return (
    <div className="flex min-h-0 flex-1">
      <div className={cx('flex min-h-0 min-w-0 flex-1 flex-col', details && 'hidden sm:flex')}>
        <ThreadHeader thread={initial} title={title} members={members} onBack={onBack} onDetails={() => setDetails(true)} />
        <div ref={scroller} onScroll={(e) => { const el = e.currentTarget; nearBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 120 }}
          className="min-h-0 flex-1 space-y-1 overflow-y-auto bg-[#faf9f7] px-3 py-4 sm:px-5" aria-live="polite">
          {!messages.length && !initial.isGroup && (
            <div className="py-12 text-center text-sm text-stone-500">
              <Avatar person={initial.other} size="lg" className="mx-auto" />
              <p className="mt-3 font-bold text-ink">{initial.other?.name}</p>
              <p className="mt-4">Say hello. Keep it collegial: messages are for professional conversation between members.</p>
            </div>
          )}
          {messages.map((m, i) => {
            const day = dayLabel(m.at)
            const showDay = day !== lastDay
            lastDay = day
            const same = (a, b) => a && b && !a.system && !b.system && a.mine === b.mine && a.sender?.username === b.sender?.username
              && Math.abs(new Date(a.at) - new Date(b.at)) < 5 * 60 * 1000 && dayLabel(a.at) === dayLabel(b.at)
            const first = !same(messages[i - 1], m)
            const last = !same(m, messages[i + 1])
            return (
              <div key={m.id} className={cx(first && !showDay && 'pt-2')}>
                {showDay && <p className="py-3 text-center text-xs font-semibold text-stone-400">{day}</p>}
                <Bubble message={m} first={first} last={last} isGroup={initial.isGroup} onUnsend={unsend} onReport={setReporting} />
              </div>
            )
          })}
          {receipt && (
            <p className="flex items-center justify-end gap-1 pt-1 text-[0.7rem] text-stone-400">
              {receipt === 'Sent' ? <Check className="size-3.5" aria-hidden /> : <CheckCheck className="size-3.5 text-brand-600" aria-hidden />}{receipt}
            </p>
          )}
        </div>
        <Typing names={typing} />
        {reporting && <ReportForm message={reporting} reasons={reasons} onDone={() => setReporting(null)} />}
        <Composer onSend={send} onTyping={() => postJSON(initial.urls.typing).catch(() => {})} disabled={!can.canSend} reason={can.reason} />
      </div>
      {details && initial.isGroup && <GroupPanel thread={initial} members={members} urls={urls} onClose={() => setDetails(false)} />}
    </div>
  )
}

/* ---- starting something new ------------------------------------------------ */

function NewMessage({ urls, maxGroupSize, onBack }) {
  const [chosen, setChosen] = useState([])
  const [title, setTitle] = useState('')
  const group = chosen.length > 1
  const start = async (body, file) => {
    const result = await postFields(urls.newGroup, { people: chosen.map((p) => p.id), title, body, attachment: file })
    router.visit(result.conversationUrl)
  }
  return (
    <div className="flex min-h-0 min-w-0 flex-1 flex-col">
      <header className="flex items-center gap-3 border-b border-line px-3 py-3 sm:px-4">
        <button type="button" onClick={onBack} className="grid size-9 place-items-center rounded-full hover:bg-stone-100" aria-label="Cancel"><ArrowLeft className="size-5" aria-hidden /></button>
        <p className="font-bold">New message</p>
      </header>
      <div className="space-y-3 border-b border-line bg-white p-4">
        <PeoplePicker url={urls.people} chosen={chosen} onChange={setChosen} max={maxGroupSize - 1} />
        {group && (
          <div>
            <label htmlFor="new-group-name" className="sr-only">Group name</label>
            <input id="new-group-name" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={100} placeholder="Group name (optional)"
              className="w-full rounded-xl border-0 px-3 py-2 text-sm ring-1 ring-stone-300 focus:ring-2 focus:ring-brand-500" />
          </div>
        )}
      </div>
      <div className="flex min-h-0 flex-1 flex-col items-center justify-center bg-[#faf9f7] px-6 text-center text-sm text-stone-500">
        {chosen.length === 0 && <p>Choose one person to message them directly, or several to start a group (up to {maxGroupSize} people).</p>}
        {chosen.length === 1 && (
          <>
            <p>Message {chosen[0].name} directly.</p>
            <Button className="mt-3" onClick={() => router.visit(`/members/messages/to/${chosen[0].username}/`)}>Continue</Button>
          </>
        )}
        {group && <p>A group with {chosen.map((p) => p.name.split(' ')[0]).join(', ')} and you. Write the first message below.</p>}
      </div>
      {group && <Composer onSend={start} placeholder="Write the first message…" />}
    </div>
  )
}

function Draft({ draft, onBack }) {
  const send = async (body, file) => {
    const result = await postJSON(draft.sendUrl, { body, attachment: file })
    router.visit(result.conversationUrl)
  }
  return (
    <div className="flex min-h-0 min-w-0 flex-1 flex-col">
      <ThreadHeader thread={{ other: draft.to }} members={[]} onBack={onBack} />
      <div className="flex min-h-0 flex-1 flex-col items-center justify-center bg-[#faf9f7] px-6 text-center text-sm text-stone-500">
        <Avatar person={draft.to} size="lg" />
        <p className="mt-3 text-base font-bold text-ink">New message to {draft.to.name}</p>
        {draft.to.headline && <p>{draft.to.headline}</p>}
        <p className="mt-4 max-w-sm">Introduce yourself and say why you are getting in touch. Keep it collegial: messages are for professional conversation between members.</p>
      </div>
      <Composer onSend={send} disabled={!draft.canSend} reason={draft.cannotSendReason} placeholder={`Write to ${draft.to.name.split(' ')[0]}…`} />
    </div>
  )
}

/* ---- page --------------------------------------------------------------- */

export default function Messages({ conversations: initialConversations, showingArchived, thread, draft, canStart, maxGroupSize, reportReasons, urls }) {
  const [conversations, setConversations] = useState(initialConversations)
  const [composing, setComposing] = useState(false)
  const pace = useActivity()
  useEffect(() => setConversations(initialConversations), [initialConversations])
  useEffect(() => setComposing(false), [thread?.id, draft])
  useDesktopAlerts(conversations)

  // An open conversation keeps the inbox fresh through its own polling; otherwise poll the inbox here.
  useEffect(() => {
    const onInbox = (e) => setConversations(e.detail.conversations)
    window.addEventListener('eltan:inbox', onInbox)
    return () => window.removeEventListener('eltan:inbox', onInbox)
  }, [])
  usePoll(async () => {
    if (thread) return
    setConversations((await getJSON(`${urls.updates}${showingArchived ? '?archived=1' : ''}`)).conversations)
  }, () => pace() * 2, [thread?.id, urls.updates, showingArchived])

  const open = composing || thread || draft
  const back = () => (composing ? setComposing(false) : router.visit(showingArchived ? `${urls.inbox}?archived=1` : urls.inbox))
  const unread = useMemo(() => conversations.filter((c) => c.unread).length, [conversations])

  return (
    <>
      <Head title={unread ? `(${unread}) Messages` : 'Messages'} />
      <div className="bg-[#f4f2ee]">
        <Container className="py-4 sm:py-6">
          <div className="grid h-[calc(100dvh-7.5rem)] min-h-[30rem] grid-cols-[minmax(0,1fr)] overflow-hidden rounded-[var(--radius-card)] bg-white shadow-[var(--shadow-card)] lg:h-[calc(100dvh-9rem)] lg:grid-cols-[22rem_minmax(0,1fr)]">
            <ConversationList conversations={conversations} activeId={thread?.id} showingArchived={showingArchived} urls={urls}
              hidden={!!open} canStart={canStart} onNew={() => setComposing(true)} />
            <section aria-label="Conversation" className={cx('min-h-0 min-w-0 flex-col', open ? 'flex' : 'hidden lg:flex')}>
              {composing ? <NewMessage urls={urls} maxGroupSize={maxGroupSize} onBack={back} />
                : thread ? <Thread key={thread.id} thread={thread} reasons={reportReasons} urls={urls} onBack={back} pace={pace} />
                  : draft ? <Draft draft={draft} onBack={back} />
                    : (
                      <div className="flex flex-1 flex-col items-center justify-center px-6 text-center text-stone-500">
                        <span className="grid size-16 place-items-center rounded-full bg-brand-50 text-brand-600"><MessageSquare className="size-7" aria-hidden /></span>
                        <p className="mt-4 font-bold text-ink">Your messages</p>
                        <p className="mt-1 max-w-xs text-sm">Choose a conversation, or start a new one, with one colleague or a group.</p>
                        {canStart && <Button className="mt-4" onClick={() => setComposing(true)}><SquarePen className="size-4" aria-hidden />New message</Button>}
                      </div>
                    )}
            </section>
          </div>
        </Container>
      </div>
    </>
  )
}
