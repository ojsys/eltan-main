const DAY = { day: 'numeric', month: 'short', year: 'numeric' }

function parse(value) {
  if (!value) return null
  // Plain dates ("2027-03-14") are calendar days, not midnight UTC.
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    const [y, m, d] = value.split('-').map(Number)
    return new Date(y, m - 1, d)
  }
  return new Date(value)
}

export function formatDate(value, options = DAY) {
  const date = parse(value)
  return date ? date.toLocaleDateString('en-GB', options) : ''
}

export function formatRange(start, end) {
  const a = parse(start)
  const b = parse(end)
  if (!a) return ''
  if (!b || a.getTime() === b.getTime()) return formatDate(start)
  if (a.getFullYear() === b.getFullYear()) {
    if (a.getMonth() === b.getMonth()) {
      return `${a.getDate()}–${b.getDate()} ${a.toLocaleDateString('en-GB', { month: 'short', year: 'numeric' })}`
    }
    return `${a.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })} – ${formatDate(end)}`
  }
  return `${formatDate(start)} – ${formatDate(end)}`
}

export function dateParts(value) {
  const date = parse(value)
  if (!date) return { day: '', month: '' }
  return {
    day: date.getDate(),
    month: date.toLocaleDateString('en-GB', { month: 'short' }),
  }
}

export function compactNumber(n) {
  return new Intl.NumberFormat('en', { notation: n >= 10000 ? 'compact' : 'standard' }).format(n)
}
