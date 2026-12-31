import { useEffect, useId, useRef, useState } from 'react'
import { usePage } from '@inertiajs/react'
import { CornerDownRight, SendHorizontal } from 'lucide-react'
import { ago } from '../../lib/format'
import { cx } from '../ui'
import Avatar from './Avatar'
import ReactButton from './ReactButton'
import Reactors from './Reactors'
import { REACTION_STYLE } from './reactionStyle'

/* Text with links made clickable, safely (no HTML from the post is trusted). */
export function Linkify({ text }) {
  const parts = text.split(/(https?:\/\/[^\s]+)/g)
  return parts.map((part, i) => (/^https?:\/\//.test(part)
    ? <a key={i} href={part} target="_blank" rel="nofollow ugc noopener noreferrer" className="font-medium text-brand-700 underline decoration-brand-300 underline-offset-2 break-all">{part}</a>
    : <span key={i}>{part}</span>))
}

/* The small count on a comment's corner. It opens the list of who reacted. */
function Tally({ comment, reactionKinds }) {
  const [showing, setShowing] = useState(false)
  const { total, top } = comment.reactions
  if (!total) return null
  const inside = (
    <>
      <span className="flex -space-x-1">
        {top.map((kind) => {
          const { Icon, bg } = REACTION_STYLE[kind] || REACTION_STYLE.like
          return <span key={kind} className={cx('grid size-4 place-items-center rounded-full text-white ring-1 ring-white', bg)}><Icon className="size-2" strokeWidth={3} aria-hidden /></span>
        })}
      </span>
      {total}
    </>
  )
  const look = 'ml-auto inline-flex items-center gap-1 rounded-full bg-white px-1.5 py-0.5 text-xs font-semibold text-stone-600 shadow-sm ring-1 ring-line'
  return (
    <>
      {comment.reactionsUrl
        ? <button type="button" onClick={() => setShowing(true)} aria-label={`${total} ${total === 1 ? 'reaction' : 'reactions'}. See who`} className={cx(look, 'hover:bg-stone-50')}>{inside}</button>
        : <span className={look}>{inside}</span>}
      {showing && <Reactors url={comment.reactionsUrl} reactionKinds={reactionKinds} onClose={() => setShowing(false)} />}
    </>
  )
}

function Comment({ comment, state, reactionKinds, anchor, onReply }) {
  const { auth } = usePage().props
  return (
    <div id={anchor ? `comment-${comment.id}` : undefined} className="flex gap-2.5">
      <a href={comment.author?.url}><Avatar person={comment.author} size={comment.parentId ? 'xxs' : 'xs'} /></a>
      <div className="min-w-0 flex-1">
        <div className="rounded-2xl rounded-tl-md bg-stone-100 px-3.5 py-2.5">
          <div className="flex flex-wrap items-baseline gap-x-2">
            <a href={comment.author?.url} className="text-sm font-bold hover:underline">{comment.author?.name}</a>
            {comment.isPostAuthor && <span className="rounded bg-stone-200 px-1.5 text-xs font-semibold text-stone-600">Author</span>}
          </div>
          {comment.author?.headline && <p className="truncate text-xs text-stone-500">{comment.author.headline}</p>}
          <p className="mt-1 text-sm whitespace-pre-line break-words">
            {comment.replyTo && <><a href={comment.replyTo.url} className="font-semibold text-brand-700 hover:underline">{comment.replyTo.name}</a>{' '}</>}
            <Linkify text={comment.text} />
          </p>
        </div>
        <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 pl-3 text-xs font-semibold text-stone-500">
          <span className="font-normal" title={new Date(comment.createdAt).toLocaleString('en-GB')}>{ago(comment.createdAt)}</span>
          {auth.user?.isMember && (
            <>
              <ReactButton small reactions={comment.reactions} reactionKinds={reactionKinds} onReact={(kind) => state.reactToComment(comment, kind)} />
              <button type="button" onClick={() => onReply(comment)} className="py-1 hover:text-ink">Reply</button>
            </>
          )}
          {comment.canDelete && <button type="button" onClick={() => state.removeComment(comment)} className="py-1 hover:text-red-700">Delete</button>}
          {comment.reportUrl && <a href={`${comment.reportUrl}?next=${encodeURIComponent(window.location.pathname)}`} className="py-1 hover:text-ink">Report</a>}
          <Tally comment={comment} reactionKinds={reactionKinds} />
        </div>
      </div>
    </div>
  )
}

const FEW = 3

/* A comment and the replies under it. Answering a reply stays in the same thread and names who it is for. */
function Thread({ comment, state, reactionKinds, expand, anchor }) {
  const { replies } = comment
  const linked = anchor && [comment, ...replies].some((c) => window.location.hash === `#comment-${c.id}`)
  const [open, setOpen] = useState(linked || (expand && replies.length <= FEW))
  const [answering, setAnswering] = useState(null)
  const box = useRef(null)

  // A notification leads to one comment: bring it into view, even inside a long thread.
  useEffect(() => {
    if (!linked) return
    const found = document.getElementById(window.location.hash.slice(1))
    found?.scrollIntoView({ block: 'center' })
    found?.animate([{ backgroundColor: '#fdebd8', borderRadius: '1rem' }, { backgroundColor: 'transparent', borderRadius: '1rem' }], { duration: 2500 })
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const answer = (to) => { setOpen(true); setAnswering(to); box.current?.scrollIntoView({ block: 'nearest' }) }
  const each = { state, reactionKinds, anchor, onReply: answer }
  const still = answering && [comment, ...replies].find((c) => c.id === answering.id)

  return (
    <div>
      <Comment comment={comment} {...each} />
      <div ref={box} className="mt-2 ml-10 space-y-3 empty:hidden">
        {replies.length > 0 && !open && (
          <button type="button" onClick={() => setOpen(true)} aria-expanded={false} className="flex items-center gap-2 text-sm font-semibold text-stone-600 hover:text-brand-700">
            <CornerDownRight className="size-4 text-stone-400" aria-hidden />View {replies.length} {replies.length === 1 ? 'reply' : 'replies'}
          </button>
        )}
        {open && replies.map((reply) => <Comment key={reply.id} comment={reply} {...each} />)}
        {open && replies.length > FEW && <button type="button" onClick={() => setOpen(false)} aria-expanded className="text-sm font-semibold text-stone-500 hover:text-brand-700">Hide replies</button>}
        {still && <CommentBox key={still.id} state={state} answering={still} onDone={() => setAnswering(null)} />}
      </div>
    </div>
  )
}

export function PostComments({ comments, ...rest }) {
  return <>{comments.map((c) => <Thread key={c.id} comment={c} {...rest} />)}</>
}

/* Write a comment, or with `answering` a reply to that comment. */
export function CommentBox({ state, inputRef, answering, onDone }) {
  const { auth } = usePage().props
  const { addComment } = state
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const id = useId()
  const field = useRef(null)
  useEffect(() => { if (answering) field.current?.focus() }, [answering])
  if (!auth.user?.isMember) return null
  const label = answering ? `Reply to ${answering.author?.name || 'this comment'}` : 'Add a comment'
  const send = async (event) => {
    event.preventDefault()
    if (!draft.trim()) return
    setBusy(true)
    const sent = await addComment(draft, answering)
    setBusy(false)
    if (sent) { setDraft(''); if (field.current) field.current.style.height = 'auto'; onDone?.() }
  }
  return (
    <form onSubmit={send} className="flex items-start gap-2.5 pt-1">
      <Avatar person={{ initials: auth.user.initials, photo: auth.user.photo }} size="xs" />
      <div className="flex flex-1 items-end rounded-2xl bg-white ring-1 ring-stone-300 focus-within:ring-2 focus-within:ring-brand-500">
        <label htmlFor={id} className="sr-only">{label}</label>
        <textarea id={id} ref={(el) => { field.current = el; if (inputRef) inputRef.current = el }} rows={1} maxLength={1000} placeholder={`${label}…`} value={draft}
          onChange={(e) => { setDraft(e.target.value); e.target.style.height = 'auto'; e.target.style.height = `${e.target.scrollHeight}px` }}
          onKeyDown={(e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) send(e); if (e.key === 'Escape' && answering) { e.stopPropagation(); onDone?.() } }}
          className="max-h-40 min-h-10 flex-1 resize-none bg-transparent px-3.5 py-2.5 text-sm focus:outline-none" />
        <button type="submit" disabled={busy || !draft.trim()} aria-label={answering ? 'Post reply' : 'Post comment'}
          className="m-1 grid size-8 place-items-center rounded-full bg-brand-500 text-white transition disabled:bg-stone-200 disabled:text-stone-400">
          <SendHorizontal className="size-4" />
        </button>
      </div>
    </form>
  )
}
