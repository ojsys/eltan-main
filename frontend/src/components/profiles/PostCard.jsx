import { useEffect, useRef, useState } from 'react'
import { usePage } from '@inertiajs/react'
import {
  ExternalLink, Flag, Globe, HandHeart, Lightbulb, Link2, Lock, LogIn, MessageCircle, MoreHorizontal, PartyPopper,
  SendHorizontal, Share2, ThumbsUp, Trash2, UsersRound,
} from 'lucide-react'
import { AppLink } from '../../lib/links'
import { ago } from '../../lib/format'
import { postJSON } from '../../lib/http'
import { cx } from '../ui'
import Avatar from './Avatar'

export const REACTION_STYLE = {
  like: { Icon: ThumbsUp, color: 'text-sky-600', bg: 'bg-sky-500' },
  celebrate: { Icon: PartyPopper, color: 'text-emerald-600', bg: 'bg-emerald-500' },
  insightful: { Icon: Lightbulb, color: 'text-amber-600', bg: 'bg-amber-500' },
  support: { Icon: HandHeart, color: 'text-rose-600', bg: 'bg-rose-500' },
}

const VISIBILITY = {
  public: [Globe, 'Anyone'],
  members: [UsersRound, 'ELTAN members'],
  private: [Lock, 'Only the author'],
}

/* Text with links made clickable, safely (no HTML from the post is trusted). */
function Linkify({ text }) {
  const parts = text.split(/(https?:\/\/[^\s]+)/g)
  return parts.map((part, i) => (/^https?:\/\//.test(part)
    ? <a key={i} href={part} target="_blank" rel="nofollow ugc noopener noreferrer" className="font-medium text-brand-700 underline decoration-brand-300 underline-offset-2 break-all">{part}</a>
    : <span key={i}>{part}</span>))
}

function Menu({ post, onDelete, onCopy }) {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  useEffect(() => {
    if (!open) return undefined
    const close = (e) => { if (!ref.current?.contains(e.target)) setOpen(false) }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [open])
  return (
    <div className="relative" ref={ref}>
      <button type="button" aria-label="More actions for this post" aria-expanded={open} onClick={() => setOpen((v) => !v)}
        className="grid size-9 place-items-center rounded-full text-stone-500 hover:bg-stone-100"><MoreHorizontal className="size-5" /></button>
      {open && (
        <div role="menu" className="absolute top-full right-0 z-20 mt-1 w-56 animate-toast rounded-2xl bg-white p-1.5 shadow-[var(--shadow-lift)]">
          <button type="button" role="menuitem" onClick={() => { onCopy(); setOpen(false) }} className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium hover:bg-stone-50"><Link2 className="size-4 text-stone-500" />Copy link to post</button>
          {post.deleteUrl && <button type="button" role="menuitem" onClick={() => { setOpen(false); onDelete() }} className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium text-red-700 hover:bg-red-50"><Trash2 className="size-4" />Delete post</button>}
          {post.reportUrl && <a role="menuitem" href={`${post.reportUrl}?next=${encodeURIComponent(window.location.pathname + window.location.search)}`} className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium hover:bg-stone-50"><Flag className="size-4 text-stone-500" />Report post</a>}
        </div>
      )}
    </div>
  )
}

function Comment({ comment, onDelete }) {
  return (
    <div id={`comment-${comment.id}`} className="group flex gap-2.5">
      <a href={comment.author?.url}><Avatar person={comment.author} size="xs" /></a>
      <div className="min-w-0 flex-1">
        <div className="rounded-2xl rounded-tl-md bg-stone-100 px-3.5 py-2.5">
          <div className="flex flex-wrap items-baseline gap-x-2">
            <a href={comment.author?.url} className="text-sm font-bold hover:underline">{comment.author?.name}</a>
            {comment.isPostAuthor && <span className="rounded bg-stone-200 px-1.5 text-[0.65rem] font-bold text-stone-600 uppercase">Author</span>}
            <span className="ml-auto text-xs text-stone-500">{ago(comment.createdAt)}</span>
          </div>
          {comment.author?.headline && <p className="truncate text-xs text-stone-500">{comment.author.headline}</p>}
          <p className="mt-1 text-sm whitespace-pre-line break-words"><Linkify text={comment.text} /></p>
        </div>
        <div className="mt-1 flex gap-3 pl-3 text-xs font-semibold text-stone-500">
          {comment.canDelete && <button type="button" onClick={() => onDelete(comment)} className="hover:text-red-700">Delete</button>}
          {comment.reportUrl && <a href={`${comment.reportUrl}?next=${encodeURIComponent(window.location.pathname)}`} className="hover:text-ink">Report</a>}
        </div>
      </div>
    </div>
  )
}

/* One post: author, text, media, reactions and comments. Reacting and commenting update in place. */
export default function PostCard({ post: initial, reactionKinds, fullThread = false, onRemoved }) {
  const { auth } = usePage().props
  const [post, setPost] = useState(initial)
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [note, setNote] = useState('')
  const [picker, setPicker] = useState(false)
  const reply = useRef(null)
  useEffect(() => setPost(initial), [initial])

  const flash = (text) => { setNote(text); setTimeout(() => setNote(''), 2000) }
  const mine = post.reactions.mine
  const style = REACTION_STYLE[mine] || REACTION_STYLE.like
  const myLabel = reactionKinds.find((r) => r.kind === mine)?.label || 'Like'
  const [VisIcon, visLabel] = VISIBILITY[post.visibility] || VISIBILITY.members

  const react = async (kind) => {
    setPicker(false)
    try {
      const result = await postJSON(post.reactUrl, { kind })
      setPost((p) => ({ ...p, reactions: { total: result.total, top: result.top, mine: result.mine } }))
    } catch (e) { setError(e.message) }
  }

  const send = async (event) => {
    event.preventDefault()
    if (!draft.trim()) return
    setBusy(true); setError('')
    try {
      const result = await postJSON(post.commentUrl, { text: draft })
      setPost((p) => ({ ...p, commentTotal: result.total, comments: [...p.comments, result.comment] }))
      setDraft('')
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  const removeComment = async (comment) => {
    if (!window.confirm('Delete this comment?')) return
    try {
      const result = await postJSON(comment.deleteUrl)
      setPost((p) => ({ ...p, commentTotal: result.total, comments: p.comments.filter((c) => c.id !== comment.id) }))
    } catch (e) { setError(e.message) }
  }

  const removePost = async () => {
    if (!window.confirm('Delete this post? This cannot be undone.')) return
    try {
      await postJSON(post.deleteUrl)
      if (onRemoved) onRemoved(post.id)
      else window.location.href = '/members/'
    } catch (e) { setError(e.message) }
  }

  const copy = async () => {
    try { await navigator.clipboard.writeText(post.shareUrl); flash('Link copied') } catch { /* ignore */ }
  }
  const share = async () => {
    if (navigator.share) {
      try { await navigator.share({ title: `${post.author?.name} on ELTAN eProfiles`, url: post.shareUrl }) } catch { /* cancelled */ }
    } else copy()
  }

  return (
    <article id={`post-${post.id}`} className="rounded-[var(--radius-card)] bg-white shadow-[var(--shadow-card)]">
      <header className="flex items-start gap-3 p-4 pb-0 sm:p-5 sm:pb-0">
        <a href={post.author?.url}><Avatar person={post.author} /></a>
        <div className="min-w-0 flex-1">
          <a href={post.author?.url} className="font-bold hover:text-brand-700 hover:underline">{post.author?.name}</a>
          {post.author?.headline && <p className="truncate text-xs text-stone-500">{post.author.headline}</p>}
          <p className="mt-0.5 flex items-center gap-1.5 text-xs text-stone-500">
            <AppLink href={post.url} className="hover:underline" title={new Date(post.createdAt).toLocaleString('en-GB')}>{ago(post.createdAt)}</AppLink>
            <span aria-hidden>·</span><VisIcon className="size-3.5" aria-label={visLabel} />
            {!post.approved && <span className="rounded-full bg-amber-50 px-2 font-semibold text-amber-800">Awaiting approval</span>}
          </p>
        </div>
        {auth.user && <Menu post={post} onDelete={removePost} onCopy={copy} />}
      </header>

      <div className="px-4 pt-3 text-[0.95rem] leading-relaxed whitespace-pre-line break-words sm:px-5"><Linkify text={post.text} /></div>
      {post.image && (
        <a href={post.image} target="_blank" rel="noopener noreferrer" className="mt-3 block bg-stone-100">
          <img src={post.image} alt={`Shared by ${post.author?.name}`} loading="lazy" className="max-h-[32rem] w-full object-cover" />
        </a>
      )}
      {post.link && (
        <a href={post.link} target="_blank" rel="nofollow ugc noopener noreferrer"
          className="mx-4 mt-3 flex items-center gap-3 rounded-2xl bg-stone-50 p-3 ring-1 ring-line transition hover:bg-stone-100 sm:mx-5">
          <span className="grid size-10 place-items-center rounded-xl bg-white text-stone-500 ring-1 ring-line"><Link2 className="size-4.5" /></span>
          <span className="min-w-0 flex-1"><span className="block text-sm font-bold">{post.linkDomain}</span><span className="block truncate text-xs text-stone-500">{post.link}</span></span>
          <ExternalLink className="size-4 text-stone-400" aria-hidden />
        </a>
      )}

      {(post.reactions.total > 0 || post.commentTotal > 0) && (
        <div className="mx-4 mt-3 flex items-center justify-between text-xs text-stone-500 sm:mx-5">
          {post.reactions.total > 0 ? (
            <span className="flex items-center gap-1.5">
              <span className="flex -space-x-1">
                {post.reactions.top.map((kind) => {
                  const { Icon, bg } = REACTION_STYLE[kind] || REACTION_STYLE.like
                  return <span key={kind} className={cx('grid size-5 place-items-center rounded-full text-white ring-2 ring-white', bg)}><Icon className="size-2.5" strokeWidth={3} /></span>
                })}
              </span>
              {post.reactions.total}
            </span>
          ) : <span />}
          {post.commentTotal > 0 && <AppLink href={`${post.url}#comments`} className="hover:text-brand-700 hover:underline">{post.commentTotal} comment{post.commentTotal === 1 ? '' : 's'}</AppLink>}
        </div>
      )}

      {auth.user?.isMember ? (
        <div className="mx-2 mt-2 grid grid-cols-3 border-t border-line pt-1 sm:mx-3">
          <div className="relative" onMouseLeave={() => setPicker(false)}>
            {picker && (
              <div role="group" aria-label="Choose a reaction" className="absolute bottom-full left-0 z-10 mb-1 flex animate-toast gap-1 rounded-full bg-white p-1.5 shadow-[var(--shadow-lift)]">
                {reactionKinds.map(({ kind, label }) => {
                  const { Icon, bg } = REACTION_STYLE[kind]
                  return (
                    <button key={kind} type="button" title={label} aria-label={label} onClick={() => react(kind)}
                      className={cx('grid size-10 place-items-center rounded-full text-white transition hover:-translate-y-1 hover:scale-110', bg)}>
                      <Icon className="size-5" />
                    </button>
                  )
                })}
              </div>
            )}
            <button type="button" aria-pressed={!!mine} onMouseEnter={() => setPicker(true)} onFocus={() => setPicker(true)}
              onClick={() => react(mine || 'like')}
              className={cx('flex w-full items-center justify-center gap-2 rounded-xl py-2.5 text-sm font-semibold transition hover:bg-stone-50', mine ? style.color : 'text-stone-600')}>
              <style.Icon className="size-4.5" fill={mine ? 'currentColor' : 'none'} fillOpacity={0.15} />{myLabel}
            </button>
          </div>
          <button type="button" onClick={() => reply.current?.focus()} className="flex items-center justify-center gap-2 rounded-xl py-2.5 text-sm font-semibold text-stone-600 hover:bg-stone-50">
            <MessageCircle className="size-4.5" />Comment
          </button>
          <button type="button" onClick={share} className="flex items-center justify-center gap-2 rounded-xl py-2.5 text-sm font-semibold text-stone-600 hover:bg-stone-50">
            <Share2 className="size-4.5" />{note || 'Share'}
          </button>
        </div>
      ) : auth.user ? (
        <a href="/subscribe/" className="mx-3 mt-2 flex items-center justify-center gap-2 border-t border-line py-3 text-sm font-semibold text-stone-600 hover:text-brand-700">
          <Lock className="size-4" aria-hidden />Reacting and commenting are for ELTAN members · Subscribe
        </a>
      ) : (
        <a href={`/accounts/login/?next=${encodeURIComponent(post.url)}`} className="mx-3 mt-2 flex items-center justify-center gap-2 border-t border-line py-3 text-sm font-semibold text-stone-600 hover:text-brand-700">
          <LogIn className="size-4" />Sign in to react and comment
        </a>
      )}

      <section id={fullThread ? 'comments' : undefined} aria-label="Comments" className="space-y-3 px-4 pt-2 pb-4 sm:px-5">
        {!fullThread && post.commentTotal > post.comments.length && (
          <AppLink href={`${post.url}#comments`} className="block text-sm font-semibold text-stone-500 hover:text-brand-700">View all {post.commentTotal} comments</AppLink>
        )}
        {post.comments.map((c) => <Comment key={c.id} comment={c} onDelete={removeComment} />)}
        {auth.user?.isMember && (
          <form onSubmit={send} className="flex items-start gap-2.5 pt-1">
            <Avatar person={{ initials: auth.user.initials, photo: auth.user.photo }} size="xs" />
            <div className="flex flex-1 items-end rounded-2xl bg-white ring-1 ring-stone-300 focus-within:ring-2 focus-within:ring-brand-500">
              <label htmlFor={`reply-${post.id}`} className="sr-only">Add a comment</label>
              <textarea id={`reply-${post.id}`} ref={reply} rows={1} maxLength={1000} placeholder="Add a comment…" value={draft}
                onChange={(e) => { setDraft(e.target.value); e.target.style.height = 'auto'; e.target.style.height = `${e.target.scrollHeight}px` }}
                onKeyDown={(e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) send(e) }}
                className="max-h-40 min-h-10 flex-1 resize-none bg-transparent px-3.5 py-2.5 text-sm focus:outline-none" />
              <button type="submit" disabled={busy || !draft.trim()} aria-label="Post comment"
                className="m-1 grid size-8 place-items-center rounded-full bg-brand-500 text-white transition disabled:bg-stone-200 disabled:text-stone-400">
                <SendHorizontal className="size-4" />
              </button>
            </div>
          </form>
        )}
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      </section>
    </article>
  )
}
