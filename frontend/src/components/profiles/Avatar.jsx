import { cx } from '../ui'

const SIZES = { xxs: 'size-6 text-[0.55rem]', xs: 'size-8 text-[0.65rem]', sm: 'size-10 text-xs', md: 'size-12 text-sm', lg: 'size-16 text-lg', xl: 'size-24 text-2xl', fill: 'size-full' }

/* A member's photo, or their initials on a warm gradient. */
export default function Avatar({ person, size = 'md', className, ring }) {
  const base = cx('shrink-0 rounded-full', SIZES[size], ring && 'ring-4 ring-white', className)
  if (person?.photo) return <img src={person.photo} alt="" loading="lazy" className={cx(base, 'object-cover')} />
  return (
    <span aria-hidden className={cx(base, 'grid place-items-center bg-gradient-to-br from-brand-300 to-brand-600 font-bold text-white')}>
      {person?.initials || '?'}
    </span>
  )
}
