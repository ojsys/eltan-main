import { Award, BookOpen, GraduationCap, IdCard, Presentation, Sparkles, Trophy, UsersRound, BadgeCheck, UserRound, ExternalLink, Paperclip, Pencil, EyeOff } from 'lucide-react'
import { AppLink } from '../lib/links'
import { formatDate } from '../lib/format'
import { cx } from './ui'

const ICONS = {
  publication: BookOpen, conference: UsersRound, membership: IdCard, qualification: GraduationCap,
  award: Trophy, presentation: Presentation, course: Sparkles, workshop: Award,
}

/* One line of a CPD record. Edit and evidence links appear only when the entry carries them (the owner's view). */
export default function PortfolioEntry({ entry }) {
  const Icon = ICONS[entry.category] || Award
  return (
    <li className="flex gap-4 py-5">
      <span className={cx('grid size-11 shrink-0 place-items-center rounded-2xl',
        entry.verified ? 'bg-emerald-50 text-emerald-600' : 'bg-brand-50 text-brand-600')}>
        <Icon className="size-5" aria-hidden />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
          <p className="font-bold text-balance">{entry.title}</p>
          {entry.hours ? <span className="shrink-0 rounded-full bg-stone-100 px-2.5 py-0.5 text-xs font-bold">{entry.hours} CPD h</span> : null}
        </div>
        <p className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-stone-500">
          {entry.verified
            ? <span className="inline-flex items-center gap-1 font-semibold text-emerald-700"><BadgeCheck className="size-3.5" aria-hidden />Verified by ELTAN</span>
            : <span className="inline-flex items-center gap-1 font-semibold text-brand-700"><UserRound className="size-3.5" aria-hidden />Self-reported</span>}
          <span aria-hidden>·</span><span>{entry.categoryLabel}</span>
          <span aria-hidden>·</span><span>{formatDate(entry.when)}</span>
          {entry.provider && <><span aria-hidden>·</span><span>{entry.provider}</span></>}
        </p>
        {entry.description && <p className="mt-2 line-clamp-3 text-sm leading-relaxed text-stone-600">{entry.description}</p>}
        {(entry.link || entry.evidenceUrl || entry.editUrl || (entry.editUrl && !entry.isPublic)) && (
          <div className="mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm font-semibold">
            {entry.link && (
              <a href={entry.link} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-brand-700 hover:underline">
                {entry.verified ? 'Verify' : 'Credential'}<ExternalLink className="size-3.5" aria-hidden />
              </a>
            )}
            {entry.evidenceUrl && <a href={entry.evidenceUrl} className="inline-flex items-center gap-1 text-stone-600 hover:text-ink"><Paperclip className="size-3.5" aria-hidden />Evidence</a>}
            {entry.editUrl && <AppLink href={entry.editUrl} className="inline-flex items-center gap-1 text-stone-600 hover:text-ink"><Pencil className="size-3.5" aria-hidden />Edit</AppLink>}
            {entry.editUrl && !entry.isPublic && <span className="inline-flex items-center gap-1 font-medium text-stone-400"><EyeOff className="size-3.5" aria-hidden />Hidden when shared</span>}
          </div>
        )}
      </div>
    </li>
  )
}
