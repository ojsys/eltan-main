import { categoryIcon, categoryStyle } from '../lib/categories'
import { cx } from './ui'

/* An event's category as a coloured chip with its icon. */
export function CategoryChip({ category, solid = false, className }) {
  const Icon = categoryIcon(category.icon)
  const style = categoryStyle(category.colour)
  return (
    <span className={cx('inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-bold ring-1 ring-inset', solid ? style.solid : style.chip, className)}>
      <Icon className="size-3.5" aria-hidden />{category.name}
    </span>
  )
}
