import { useEffect, useRef, useState } from 'react'
import { Head, router, useForm, usePage } from '@inertiajs/react'
import { ArrowRight, Globe, ImagePlus, Link2, Lock, Newspaper, Search, UsersRound, X } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { getJSON, postForm } from '../../lib/http'
import { Alert, Button, ButtonLink, Card, cx } from '../../components/ui'
import Avatar from '../../components/profiles/Avatar'
import NetworkLayout from '../../components/profiles/NetworkLayout'
import PostCard from '../../components/profiles/PostCard'

const SHARE_WITH = { public: [Globe, 'Anyone can see this'], members: [UsersRound, 'ELTAN members'], private: [Lock, 'Only you'] }

function Composer({ me, visibility }) {
  const { auth } = usePage().props
  const [open, setOpen] = useState(false)
  const [withLink, setWithLink] = useState(false)
  const [preview, setPreview] = useState(null)
  const form = useForm({ text: '', image: null, link: '' })
  const file = useRef(null)
  const text = useRef(null)
  const [VisIcon, visLabel] = SHARE_WITH[visibility] || SHARE_WITH.members

  useEffect(() => { if (open) text.current?.focus() }, [open])
  useEffect(() => { if (Object.keys(form.errors).length) setOpen(true) }, [form.errors])

  const pick = (e) => {
    const f = e.target.files?.[0]
    form.setData('image', f || null)
    setPreview(f ? URL.createObjectURL(f) : null)
    setOpen(true)
  }
  const clear = () => { form.reset(); setPreview(null); setWithLink(false); setOpen(false) }
  const submit = (e) => {
    e.preventDefault()
    form.transform((d) => Object.fromEntries(Object.entries(d).filter(([, v]) => v)))
    form.post('/members/feed/', { forceFormData: true, preserveScroll: true, onSuccess: clear })
  }

  return (
    <Card className="p-4 sm:p-5">
      <form onSubmit={submit}>
        <div className="flex items-start gap-3">
          <Avatar person={me || { initials: auth.user?.initials }} />
          {open ? (
            <div className="min-w-0 flex-1">
              <label htmlFor="post-text" className="sr-only">What do you want to share?</label>
              <textarea id="post-text" ref={text} rows={4} maxLength={3000} value={form.data.text} onChange={(e) => form.setData('text', e.target.value)}
                placeholder="Share an idea, a classroom win or a useful resource…"
                className="block w-full resize-y rounded-2xl border-0 bg-stone-50 px-4 py-3 text-[0.95rem] ring-1 ring-line focus:bg-white focus:ring-2 focus:ring-brand-500 focus:outline-none" />
              {form.errors.text && <p className="mt-1 text-sm text-red-700">{form.errors.text}</p>}
            </div>
          ) : (
            <button type="button" onClick={() => setOpen(true)}
              className="h-12 flex-1 rounded-full px-5 text-left text-sm font-medium text-stone-500 ring-1 ring-stone-300 transition hover:bg-stone-50">
              Start a post, {auth.user?.firstName || 'colleague'}
            </button>
          )}
        </div>

        {preview && (
          <div className="relative mt-3 ml-15 overflow-hidden rounded-2xl">
            <img src={preview} alt="" className="max-h-72 w-full object-cover" />
            <button type="button" aria-label="Remove photo" onClick={() => { form.setData('image', null); setPreview(null); if (file.current) file.current.value = '' }}
              className="absolute top-2 right-2 grid size-8 place-items-center rounded-full bg-black/60 text-white"><X className="size-4" /></button>
          </div>
        )}
        {form.errors.image && <p className="mt-1 ml-15 text-sm text-red-700">{form.errors.image}</p>}
        {withLink && (
          <div className="mt-3 ml-15">
            <label htmlFor="post-link" className="sr-only">Link</label>
            <input id="post-link" type="url" placeholder="https://" value={form.data.link} onChange={(e) => form.setData('link', e.target.value)}
              className="block w-full rounded-xl border-0 px-3.5 py-2.5 text-sm ring-1 ring-stone-300 focus:ring-2 focus:ring-brand-500 focus:outline-none" />
            {form.errors.link && <p className="mt-1 text-sm text-red-700">{form.errors.link}</p>}
          </div>
        )}

        <div className="mt-3 flex flex-wrap items-center gap-1 sm:ml-15">
          <button type="button" onClick={() => file.current?.click()} className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-50">
            <ImagePlus className="size-5 text-sky-600" aria-hidden />Photo
          </button>
          <input ref={file} type="file" accept="image/*" className="sr-only" onChange={pick} tabIndex={-1} />
          <button type="button" onClick={() => { setWithLink((v) => !v); setOpen(true) }} className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-semibold text-stone-600 hover:bg-stone-50">
            <Link2 className="size-5 text-emerald-600" aria-hidden />Link
          </button>
          {open && (
            <>
              <span className="ml-auto flex items-center gap-1.5 text-xs text-stone-500"><VisIcon className="size-3.5" aria-hidden />{visLabel}</span>
              <Button type="button" variant="ghost" size="sm" onClick={clear}>Cancel</Button>
              <Button type="submit" size="sm" disabled={form.processing || !form.data.text.trim()}>{form.processing ? 'Posting…' : 'Post'}</Button>
            </>
          )}
        </div>
      </form>
    </Card>
  )
}

function Suggestions({ people, canConnect }) {
  if (!people.length) return null
  const here = typeof window !== 'undefined' ? window.location.pathname : '/members/'
  return (
    <Card className="p-5">
      <h2 className="font-bold">People you may know</h2>
      <ul className="mt-4 space-y-4">
        {people.map((p) => (
          <li key={p.username} className="flex items-start gap-3">
            <a href={p.url}><Avatar person={p} size="sm" /></a>
            <div className="min-w-0 flex-1">
              <a href={p.url} className="block truncate text-sm font-bold hover:underline">{p.name}</a>
              <p className="line-clamp-2 text-xs text-stone-500">{p.headline || 'ELTAN member'}</p>
              {canConnect && (
                <button type="button" onClick={() => postForm(`/members/${p.username}/connect/`, { next: here })}
                  className="mt-2 rounded-full px-3 py-1 text-xs font-bold text-brand-800 ring-1 ring-brand-300 hover:bg-brand-50">+ Connect</button>
              )}
            </div>
          </li>
        ))}
      </ul>
      <AppLink href="/members/directory/" className="mt-4 flex items-center gap-1 text-sm font-semibold text-brand-700 hover:underline">See more colleagues <ArrowRight className="size-4" aria-hidden /></AppLink>
    </Card>
  )
}

function Events({ events }) {
  if (!events.length) return null
  return (
    <Card className="p-5">
      <h2 className="font-bold">Upcoming at ELTAN</h2>
      <ul className="mt-4 space-y-3">
        {events.map((e) => {
          const d = new Date(`${e.date}T00:00:00`)
          return (
            <li key={e.url}>
              <a href={e.url} className="group flex items-center gap-3">
                <span className="grid w-11 shrink-0 place-items-center rounded-xl bg-brand-50 py-1 leading-none">
                  <span className="text-[0.6rem] font-bold text-brand-600 uppercase">{d.toLocaleDateString('en-GB', { month: 'short' })}</span>
                  <span className="text-base font-extrabold">{d.getDate()}</span>
                </span>
                <span className="min-w-0"><span className="line-clamp-2 text-sm font-semibold group-hover:text-brand-700">{e.title}</span><span className="text-xs text-stone-500">{e.location}</span></span>
              </a>
            </li>
          )
        })}
      </ul>
      <AppLink href="/events/" className="mt-4 flex items-center gap-1 text-sm font-semibold text-brand-700 hover:underline">All events <ArrowRight className="size-4" aria-hidden /></AppLink>
    </Card>
  )
}

export default function Feed({ side, scope, posts: firstPosts, nextPage: firstNext, canPost, mayTakePart, subscribeUrl, postVisibility, hasConnections, suggestions, events, reactionKinds }) {
  const [posts, setPosts] = useState(firstPosts)
  const [nextPage, setNextPage] = useState(firstNext)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => { setPosts(firstPosts); setNextPage(firstNext) }, [firstPosts, firstNext])

  const more = async () => {
    setLoading(true); setError('')
    try {
      const data = await getJSON(`/members/feed/?partial=1&page=${nextPage}${scope === 'network' ? '&show=network' : ''}`)
      setPosts((current) => [...current, ...data.posts.filter((p) => !current.some((c) => c.id === p.id))])
      setNextPage(data.nextPage)
    } catch (e) { setError(e.message) } finally { setLoading(false) }
  }

  const tab = (value, label) => (
    <button type="button" aria-pressed={scope === value}
      onClick={() => router.get('/members/', value === 'network' ? { show: 'network' } : {}, { preserveScroll: true })}
      className={cx('rounded-full px-4 py-1.5 text-sm font-semibold whitespace-nowrap transition', scope === value ? 'bg-ink text-white' : 'text-stone-600 hover:bg-white')}>
      {label}
    </button>
  )

  return (
    <>
      <Head title="eProfiles feed" />
      <NetworkLayout side={side} active="feed" aside={<><Suggestions people={suggestions} canConnect={mayTakePart && side.me?.published} /><Events events={events} />
        <p className="px-2 text-xs leading-relaxed text-stone-500">eProfiles is ELTAN’s professional network. Keep it collegial, and report anything that is not.</p></>}>
        {canPost ? <Composer me={side.me} visibility={postVisibility} /> : !mayTakePart ? (
          <Card className="flex flex-col items-start gap-3 p-5 ring-1 ring-brand-200 sm:flex-row sm:items-center">
            <div className="flex-1"><p className="font-bold">Take part in eProfiles</p><p className="text-sm text-stone-600">Posting, reacting, commenting and connecting are for ELTAN members. You can read everything here.</p></div>
            <ButtonLink href={subscribeUrl} size="sm">Become a member</ButtonLink>
          </Card>
        ) : side.me?.suspended ? (
          <Alert tone="warning">Your profile is suspended, so you cannot post. Please contact ELTAN.</Alert>
        ) : (
          <Card className="flex flex-col items-start gap-3 p-5 sm:flex-row sm:items-center">
            <div className="flex-1"><p className="font-bold">Join the conversation</p><p className="text-sm text-stone-600">Publish your eProfile to post, react and comment.</p></div>
            <ButtonLink href="/members/me/" size="sm">Go to my eProfile</ButtonLink>
          </Card>
        )}

        <div className="flex items-center gap-1">
          {tab('all', 'All members')}{tab('network', 'My network')}
          <span className="ml-auto hidden text-xs text-stone-500 sm:inline">Most recent first</span>
        </div>

        {posts.length ? (
          <>
            {posts.map((post) => (
              <PostCard key={post.id} post={post} reactionKinds={reactionKinds}
                onRemoved={(id) => setPosts((current) => current.filter((p) => p.id !== id))} />
            ))}
            {nextPage && (
              <Button variant="secondary" className="w-full" onClick={more} disabled={loading}>{loading ? 'Loading…' : 'Show more posts'}</Button>
            )}
            {error && <p role="alert" className="text-center text-sm text-red-700">{error}</p>}
          </>
        ) : scope === 'network' && !hasConnections ? (
          <Card className="flex flex-col items-center p-10 text-center">
            <UsersRound className="size-10 text-brand-400" aria-hidden />
            <p className="mt-3 text-lg font-bold">Your network feed is quiet</p>
            <p className="mt-1 text-stone-600">Connect with colleagues and their posts will appear here.</p>
            <ButtonLink href="/members/directory/" className="mt-5"><Search className="size-4" aria-hidden />Find colleagues</ButtonLink>
          </Card>
        ) : (
          <Card className="flex flex-col items-center p-10 text-center">
            <Newspaper className="size-10 text-brand-400" aria-hidden />
            <p className="mt-3 text-lg font-bold">No posts yet</p>
            <p className="mt-1 text-stone-600">Be the first to share an idea, a classroom win or a useful resource.</p>
          </Card>
        )}
      </NetworkLayout>
    </>
  )
}

