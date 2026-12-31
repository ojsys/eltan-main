import { useRef } from 'react'
import { createPortal } from 'react-dom'
import { X } from 'lucide-react'
import useDialog from '../../lib/useDialog'
import { cx } from '../ui'
import { CommentBox, PostComments } from './Comments'
import { PostActions, PostCounts, PostHeader, PostText } from './PostCard'

/*
 * A post opened over the page: its photo with the conversation beside it (under
 * it on a phone), or just the conversation when there is no photo. It works on
 * the card's own state, so a reaction here shows on the card behind.
 */
export default function PostViewer({ state, reactionKinds, onClose }) {
  const { post, error } = state
  const box = useDialog(onClose)
  const reply = useRef(null)
  const scroller = useRef(null)
  const addComment = async (text) => {
    const added = await state.addComment(text)
    if (added) setTimeout(() => scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: 'smooth' }), 50)
    return added
  }
  const outside = (e) => { if (e.target === e.currentTarget) onClose() }
  const waiting = post.comments.length < post.threadTotal

  return createPortal(
    <div ref={box} role="dialog" aria-modal="true" aria-label={`Post by ${post.author?.name || 'a member'}`} onClick={outside}
      className={cx('fixed inset-0 z-[60] flex', post.image ? 'flex-col bg-black lg:flex-row lg:bg-black/95' : 'items-end justify-center bg-black/60 sm:items-center sm:p-6')}>
      <button type="button" onClick={onClose} aria-label="Close"
        className={cx('absolute z-20 grid size-10 place-items-center rounded-full', post.image ? 'top-3 left-3 bg-black/60 text-white hover:bg-black/80' : 'top-3 right-3 bg-black/60 text-white hover:bg-black/80 sm:top-6 sm:right-6')}>
        <X className="size-6" aria-hidden />
      </button>
      {post.image && (
        <div onClick={outside} className="flex h-[42dvh] shrink-0 items-center justify-center lg:h-auto lg:min-w-0 lg:flex-1 lg:p-6">
          <img src={post.image} alt={`Shared by ${post.author?.name}`} className="max-h-full max-w-full object-contain" />
        </div>
      )}
      <div className={cx('flex min-h-0 flex-col overflow-hidden bg-white text-ink', post.image ? 'flex-1 rounded-t-2xl lg:w-[25rem] lg:flex-none lg:rounded-none' : 'max-h-[85dvh] w-full max-w-2xl animate-toast rounded-t-3xl sm:rounded-3xl')}>
        <div ref={scroller} className="min-h-0 flex-1 overflow-y-auto overscroll-contain pb-4">
          <PostHeader state={state} />
          <PostText post={post} />
          <PostCounts state={state} reactionKinds={reactionKinds} />
          <PostActions state={state} reactionKinds={reactionKinds} onComment={() => reply.current?.focus()} />
          <section aria-label="Comments" className="space-y-3 px-4 pt-3 sm:px-5">
            {waiting && !error && <p role="status" className="text-sm text-stone-500">Loading earlier comments…</p>}
            <PostComments state={state} comments={post.comments} reactionKinds={reactionKinds} expand />
            {!post.commentTotal && <p className="py-4 text-center text-sm text-stone-500">No comments yet.</p>}
          </section>
        </div>
        <div className="border-t border-line px-4 py-3 empty:hidden sm:px-5">
          {error && <p role="alert" className="mb-2 text-sm text-red-700">{error}</p>}
          <CommentBox state={{ ...state, addComment }} inputRef={reply} />
        </div>
      </div>
    </div>,
    document.body,
  )
}
