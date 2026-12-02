import { useState } from 'react'
import { Head } from '@inertiajs/react'
import { ArrowLeft, Check, Link2 } from 'lucide-react'
import { AppLink } from '../../lib/links'
import { formatDate } from '../../lib/format'
import { Container, Html } from '../../components/ui'
import { NewsCard } from '../../components/Cards'
import { brandIcon } from '../../components/BrandIcons'

function Share({ url, title }) {
  const [copied, setCopied] = useState(false)
  const encoded = encodeURIComponent(url)
  const text = encodeURIComponent(title)
  const targets = [
    ['facebook', `https://www.facebook.com/sharer/sharer.php?u=${encoded}`, 'Facebook'],
    ['x', `https://twitter.com/intent/tweet?url=${encoded}&text=${text}`, 'X'],
    ['linkedin', `https://www.linkedin.com/shareArticle?mini=true&url=${encoded}&title=${text}`, 'LinkedIn'],
    ['telegram', `https://t.me/share/url?url=${encoded}&text=${text}`, 'Telegram'],
  ]
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch { /* clipboard blocked: nothing to do */ }
  }
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="mr-1 text-sm font-semibold text-stone-500">Share</span>
      {targets.map(([key, href, label]) => {
        const Icon = brandIcon(key)
        return (
          <a key={key} href={href} target="_blank" rel="noopener noreferrer" aria-label={`Share on ${label}`}
            className="grid size-10 place-items-center rounded-full bg-white text-stone-600 shadow-[var(--shadow-card)] transition hover:bg-brand-500 hover:text-white">
            <Icon className="size-4" />
          </a>
        )
      })}
      <button type="button" onClick={copy} aria-label="Copy link"
        className="grid size-10 place-items-center rounded-full bg-white text-stone-600 shadow-[var(--shadow-card)] transition hover:bg-brand-500 hover:text-white">
        {copied ? <Check className="size-4" /> : <Link2 className="size-4" />}
      </button>
    </div>
  )
}

export default function NewsStory({ story, more }) {
  return (
    <>
      <Head title={story.headline} />
      <article>
        <header className="border-b border-line bg-white">
          <Container size="md" className="pt-10 pb-12 sm:pt-14">
            <AppLink href="/news/" className="inline-flex items-center gap-1.5 text-sm font-semibold text-stone-500 transition hover:text-brand-700">
              <ArrowLeft className="size-4" aria-hidden /> All news
            </AppLink>
            <div className="mt-8 flex flex-wrap items-center gap-2 text-sm font-semibold text-stone-500">
              {story.category && <><span className="text-brand-600">{story.category}</span><span aria-hidden>·</span></>}
              <time dateTime={story.date}>{formatDate(story.date, { day: 'numeric', month: 'long', year: 'numeric' })}</time>
            </div>
            <h1 className="mt-3 text-4xl font-extrabold tracking-tight text-balance sm:text-5xl">{story.headline}</h1>
            {story.summary && <p className="mt-5 text-xl leading-relaxed text-stone-600 text-pretty">{story.summary}</p>}
            <p className="mt-6 text-sm text-stone-600">By <strong className="text-ink">{story.author}</strong></p>
          </Container>
        </header>
        {story.image && (
          <Container size="lg" className="-mb-4 pt-10">
            <img src={story.image} alt="" onError={(e) => { e.currentTarget.style.display = 'none' }} className="max-h-[32rem] w-full rounded-[1.75rem] object-cover shadow-[var(--shadow-lift)]" />
          </Container>
        )}
        <Container size="md" className="py-14">
          <Html html={story.html} className="text-[1.08rem]" />
          <div className="mt-14 border-t border-line pt-8">
            <Share url={story.shareUrl} title={story.headline} />
          </div>
        </Container>
      </article>

      {more.length > 0 && (
        <section className="border-t border-line bg-white py-16">
          <Container>
            <h2 className="mb-8 text-2xl font-extrabold tracking-tight">More from ELTAN</h2>
            <div className="grid gap-6 md:grid-cols-3">
              {more.map((other) => <NewsCard key={other.id} story={other} />)}
            </div>
          </Container>
        </section>
      )}
    </>
  )
}
