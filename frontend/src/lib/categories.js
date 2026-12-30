import {
  CalendarDays, GraduationCap, MonitorPlay, Presentation, Sparkles, Users, Wrench,
} from 'lucide-react'

/* How each event category looks. Names come from events/models.py
   (CATEGORY_ICONS, BADGE_COLOURS). Classes are written out in full so
   Tailwind finds them. */

const ICONS = {
  screen: MonitorPlay, tools: Wrench, sparkles: Sparkles, presentation: Presentation,
  graduation: GraduationCap, people: Users, calendar: CalendarDays,
}

const COLOURS = {
  orange: { chip: 'bg-orange-50 text-orange-900 ring-orange-200', solid: 'bg-orange-700 text-white ring-orange-700', bar: 'bg-orange-500', text: 'text-orange-700', cover: 'from-orange-400 via-orange-500 to-orange-700' },
  teal: { chip: 'bg-teal-50 text-teal-900 ring-teal-200', solid: 'bg-teal-700 text-white ring-teal-700', bar: 'bg-teal-600', text: 'text-teal-700', cover: 'from-teal-400 via-teal-600 to-teal-800' },
  indigo: { chip: 'bg-indigo-50 text-indigo-900 ring-indigo-200', solid: 'bg-indigo-700 text-white ring-indigo-700', bar: 'bg-indigo-600', text: 'text-indigo-700', cover: 'from-indigo-400 via-indigo-600 to-indigo-800' },
  rose: { chip: 'bg-rose-50 text-rose-900 ring-rose-200', solid: 'bg-rose-700 text-white ring-rose-700', bar: 'bg-rose-600', text: 'text-rose-700', cover: 'from-rose-400 via-rose-600 to-rose-800' },
  emerald: { chip: 'bg-emerald-50 text-emerald-900 ring-emerald-200', solid: 'bg-emerald-700 text-white ring-emerald-700', bar: 'bg-emerald-600', text: 'text-emerald-700', cover: 'from-emerald-400 via-emerald-600 to-emerald-800' },
  plum: { chip: 'bg-fuchsia-50 text-fuchsia-900 ring-fuchsia-200', solid: 'bg-fuchsia-800 text-white ring-fuchsia-800', bar: 'bg-fuchsia-700', text: 'text-fuchsia-800', cover: 'from-fuchsia-500 via-fuchsia-700 to-fuchsia-900' },
  slate: { chip: 'bg-slate-100 text-slate-900 ring-slate-300', solid: 'bg-slate-700 text-white ring-slate-700', bar: 'bg-slate-500', text: 'text-slate-700', cover: 'from-slate-400 via-slate-600 to-slate-800' },
}

export const categoryIcon = (name) => ICONS[name] || CalendarDays
export const categoryStyle = (colour) => COLOURS[colour] || COLOURS.orange

/** How the certificate and badge are earned, said to an attendee. */
export function howToEarn(category) {
  if (category?.surveyHours) {
    return `Note the attendance code announced during the session, then complete a short survey within ${category.surveyHours} hours of the end. After that, the certificate and badge can no longer be earned.`
  }
  if (category?.earnedBy === 'attendance') {
    return 'Take part from start to finish. The organisers record your attendance and send your certificate afterwards.'
  }
  return 'Everyone recorded as attending receives a verifiable certificate by email.'
}

/** "Friday 8 January, 17:00", in the reader's own time zone. */
export function formatMoment(value) {
  return new Date(value).toLocaleString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })
}

/** Time left until a deadline: "1 day 4 hours", "3 hours", "20 minutes". */
export function timeLeft(value) {
  const minutes = Math.floor((new Date(value).getTime() - Date.now()) / 60000)
  if (minutes < 1) return 'less than a minute'
  const unit = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`
  if (minutes < 60) return unit(minutes, 'minute')
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return unit(hours, 'hour')
  return `${unit(Math.floor(hours / 24), 'day')}${hours % 24 ? ` ${unit(hours % 24, 'hour')}` : ''}`
}
