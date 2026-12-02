import { forwardRef, useId } from 'react'
import { AlertCircle, CheckCircle2, Info, TriangleAlert } from 'lucide-react'
import { AppLink } from '../lib/links'

export function cx(...parts) {
  return parts.filter(Boolean).join(' ')
}

export function Container({ className, children, size = 'xl' }) {
  const width = { md: 'max-w-3xl', lg: 'max-w-5xl', xl: 'max-w-7xl' }[size]
  return <div className={cx('mx-auto w-full px-5 sm:px-8', width, className)}>{children}</div>
}

const BUTTON = {
  base: 'inline-flex items-center justify-center gap-2 rounded-full font-semibold transition duration-150 disabled:cursor-not-allowed disabled:opacity-60 whitespace-nowrap',
  size: {
    sm: 'h-9 px-4 text-sm',
    md: 'h-11 px-5 text-[0.95rem]',
    lg: 'h-13 px-7 text-base',
  },
  variant: {
    primary: 'bg-brand-500 text-white shadow-[0_6px_16px_-6px_rgb(230_121_24/0.7)] hover:bg-brand-600 active:bg-brand-700',
    dark: 'bg-ink text-white hover:bg-stone-800',
    secondary: 'bg-white text-ink ring-1 ring-line hover:ring-stone-300 hover:bg-stone-50',
    ghost: 'text-ink hover:bg-stone-100',
    white: 'bg-white text-ink hover:bg-brand-50',
    outlineLight: 'text-white ring-1 ring-white/40 hover:bg-white/10',
  },
}

export function buttonClass({ variant = 'primary', size = 'md', className } = {}) {
  return cx(BUTTON.base, BUTTON.size[size], BUTTON.variant[variant], className)
}

export function Button({ variant, size, className, ...rest }) {
  return <button className={buttonClass({ variant, size, className })} {...rest} />
}

export function ButtonLink({ variant, size, className, ...rest }) {
  return <AppLink className={buttonClass({ variant, size, className })} {...rest} />
}

export function Eyebrow({ children, className, tone = 'brand' }) {
  const tones = {
    brand: 'text-brand-600',
    light: 'text-brand-300',
  }
  return (
    <p className={cx('text-xs font-bold uppercase tracking-[0.16em]', tones[tone], className)}>{children}</p>
  )
}

export function SectionHeader({ eyebrow, title, intro, align = 'center', action, className }) {
  const centred = align === 'center'
  return (
    <div className={cx('mb-10 flex flex-col gap-4 sm:mb-12', centred ? 'items-center text-center' : 'sm:flex-row sm:items-end sm:justify-between', className)}>
      <div className={cx(centred && 'max-w-2xl')}>
        {eyebrow && <Eyebrow className="mb-3">{eyebrow}</Eyebrow>}
        <h2 className="text-3xl font-extrabold tracking-tight text-balance sm:text-4xl">{title}</h2>
        {intro && <p className="mt-4 text-lg leading-relaxed text-stone-600 text-pretty">{intro}</p>}
      </div>
      {action}
    </div>
  )
}

export function Card({ as: Tag = 'div', className, children, interactive, ...rest }) {
  return (
    <Tag
      className={cx(
        'rounded-[var(--radius-card)] bg-white shadow-[var(--shadow-card)]',
        interactive && 'transition duration-200 hover:-translate-y-0.5 hover:shadow-[var(--shadow-lift)]',
        className,
      )}
      {...rest}
    >
      {children}
    </Tag>
  )
}

export function Badge({ children, tone = 'brand', className }) {
  const tones = {
    brand: 'bg-brand-50 text-brand-800 ring-brand-200/70',
    neutral: 'bg-stone-100 text-stone-700 ring-stone-200',
    live: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
    dark: 'bg-ink/80 text-white ring-white/10 backdrop-blur',
    danger: 'bg-red-50 text-red-800 ring-red-200',
  }
  return (
    <span className={cx('inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset', tones[tone], className)}>
      {children}
    </span>
  )
}

const ALERT = {
  success: ['bg-emerald-50 text-emerald-900 ring-emerald-200', CheckCircle2],
  error: ['bg-red-50 text-red-900 ring-red-200', AlertCircle],
  warning: ['bg-amber-50 text-amber-900 ring-amber-200', TriangleAlert],
  info: ['bg-sky-50 text-sky-900 ring-sky-200', Info],
}

export function Alert({ tone = 'info', children, className }) {
  const [style, Icon] = ALERT[tone] || ALERT.info
  return (
    <div role={tone === 'error' ? 'alert' : 'status'} className={cx('flex gap-3 rounded-2xl px-4 py-3 text-sm ring-1 ring-inset', style, className)}>
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0">{children}</div>
    </div>
  )
}

export function alertIcon(tone) {
  return (ALERT[tone] || ALERT.info)[1]
}

/* ---- form fields ------------------------------------------------------- */

const CONTROL =
  'block w-full rounded-xl border-0 bg-white px-3.5 py-2.5 text-[0.95rem] text-ink ring-1 ring-inset ring-stone-300 placeholder:text-stone-400 transition focus:ring-2 focus:ring-brand-500 focus:outline-none'

export function Field({ label, error, hint, children, className, id }) {
  return (
    <div className={className}>
      {label && (
        <label htmlFor={id} className="mb-1.5 block text-sm font-semibold text-stone-800">{label}</label>
      )}
      {children}
      {error ? (
        <p id={`${id}-error`} className="mt-1.5 flex items-start gap-1.5 text-sm text-red-700">
          <AlertCircle className="mt-0.5 size-3.5 shrink-0" aria-hidden />{error}
        </p>
      ) : hint ? (
        <p className="mt-1.5 text-sm text-stone-500">{hint}</p>
      ) : null}
    </div>
  )
}

export const Input = forwardRef(function Input({ label, error, hint, className, icon: Icon, ...rest }, ref) {
  const id = useId()
  return (
    <Field label={label} error={error} hint={hint} className={className} id={id}>
      <div className="relative">
        {Icon && <Icon className="pointer-events-none absolute top-1/2 left-3.5 size-4.5 -translate-y-1/2 text-stone-400" aria-hidden />}
        <input
          ref={ref}
          id={id}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${id}-error` : undefined}
          className={cx(CONTROL, Icon && 'pl-10', error && 'ring-red-400 focus:ring-red-500')}
          {...rest}
        />
      </div>
    </Field>
  )
})

export function Select({ label, error, hint, className, options, placeholder, ...rest }) {
  const id = useId()
  return (
    <Field label={label} error={error} hint={hint} className={className} id={id}>
      <select
        id={id}
        aria-invalid={error ? true : undefined}
        className={cx(CONTROL, 'appearance-none bg-[url("data:image/svg+xml,%3Csvg%20xmlns=%27http://www.w3.org/2000/svg%27%20viewBox=%270%200%2024%2024%27%20fill=%27none%27%20stroke=%27%2378716c%27%20stroke-width=%272%27%3E%3Cpath%20d=%27m6%209%206%206%206-6%27/%3E%3C/svg%3E")] bg-[length:1.1rem] bg-[right_0.8rem_center] bg-no-repeat pr-10', error && 'ring-red-400')}
        {...rest}
      >
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map((option) => (
          <option key={option.value} value={option.value}>{option.label}</option>
        ))}
      </select>
    </Field>
  )
}

export function EmptyState({ icon: Icon, title, children, action, className }) {
  return (
    <div className={cx('flex flex-col items-center rounded-[var(--radius-card)] border border-dashed border-stone-300 bg-white/60 px-6 py-12 text-center', className)}>
      {Icon && (
        <span className="mb-4 grid size-12 place-items-center rounded-2xl bg-brand-50 text-brand-600">
          <Icon className="size-6" aria-hidden />
        </span>
      )}
      <h3 className="text-lg font-bold">{title}</h3>
      {children && <p className="mt-1.5 max-w-md text-stone-600">{children}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

export function PageHero({ eyebrow, title, intro, children, className }) {
  return (
    <section className={cx('relative overflow-hidden border-b border-line bg-white', className)}>
      <div aria-hidden className="pointer-events-none absolute -top-32 right-[-10%] size-[34rem] rounded-full bg-brand-100/60 blur-3xl" />
      <div aria-hidden className="pointer-events-none absolute bottom-[-60%] left-[-10%] size-[30rem] rounded-full bg-amber-50 blur-3xl" />
      <Container className="relative py-14 sm:py-20">
        <div className="max-w-3xl animate-fade-up">
          {eyebrow && <Eyebrow className="mb-4">{eyebrow}</Eyebrow>}
          <h1 className="text-4xl font-extrabold tracking-tight text-balance sm:text-5xl">{title}</h1>
          {intro && <p className="mt-5 text-lg leading-relaxed text-stone-600 text-pretty sm:text-xl">{intro}</p>}
        </div>
        {children}
      </Container>
    </section>
  )
}

export function Html({ html, className, bare = false }) {
  // Copy written by staff in the admin's rich-text editor. `bare` drops the site's
  // rich-text styling for pages that bring their own (the journal's paper style).
  return <div className={cx(!bare && 'prose-eltan', className)} dangerouslySetInnerHTML={{ __html: html }} />
}
