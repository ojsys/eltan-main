import { Head } from '@inertiajs/react'
import { BellOff, Heart, MessageCircle, Reply, UserCheck, UserPlus } from 'lucide-react'
import { ago } from '../../lib/format'
import { AppLink } from '../../lib/links'
import { Card, cx } from '../../components/ui'
import Avatar from '../../components/profiles/Avatar'
import NetworkLayout from '../../components/profiles/NetworkLayout'

const KIND = {
  connection_request: [UserPlus, 'bg-sky-500'],
  connection_accepted: [UserCheck, 'bg-emerald-500'],
  reaction: [Heart, 'bg-rose-500'],
  comment: [MessageCircle, 'bg-brand-500'],
  reply: [Reply, 'bg-brand-500'],
  comment_reaction: [Heart, 'bg-rose-500'],
}

export default function Notifications({ side, items }) {
  return (
    <>
      <Head title="Notifications" />
      <NetworkLayout side={side} active="notifications">
        <Card className="overflow-hidden">
          <h1 className="px-5 pt-5 pb-3 text-2xl font-extrabold tracking-tight">Notifications</h1>
          {items.length ? (
            <ul className="divide-y divide-line border-t border-line">
              {items.map((item) => {
                const [Icon, tone] = KIND[item.kind] || KIND.comment
                return (
                  <li key={item.id}>
                    <AppLink href={item.url || '#'} className={cx('flex items-center gap-4 px-5 py-4 transition hover:bg-stone-50', item.unread && 'bg-brand-50/50')}>
                      <span className="relative">
                        <Avatar person={item.actor || { initials: '•' }} size="md" />
                        <span className={cx('absolute -right-1 -bottom-1 grid size-5 place-items-center rounded-full text-white ring-2 ring-white', tone)}><Icon className="size-3" aria-hidden /></span>
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className={cx('block text-sm', item.unread ? 'font-semibold' : 'text-stone-700')}>{item.message}</span>
                        <span className="text-xs text-stone-500">{ago(item.createdAt)}</span>
                      </span>
                      {item.unread && <span className="size-2.5 shrink-0 rounded-full bg-brand-500" aria-label="New" />}
                    </AppLink>
                  </li>
                )
              })}
            </ul>
          ) : (
            <p className="flex flex-col items-center gap-2 border-t border-line px-6 py-14 text-center text-stone-500">
              <BellOff className="size-8 text-stone-300" aria-hidden />Nothing yet. Connection requests, reactions and comments will show up here.
            </p>
          )}
        </Card>
      </NetworkLayout>
    </>
  )
}
