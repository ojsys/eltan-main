import {
  Award, BookOpen, CalendarDays, CircleHelp, CreditCard, FileText, Handshake, Home, Image, Images,
  LayoutDashboard, Mail, Newspaper, Quote, Settings, Share2, UserRoundCheck, UsersRound,
} from 'lucide-react'

/* Names from staff/content.py and staff/views.py. */
const ICONS = {
  overview: LayoutDashboard, events: CalendarDays, news: Newspaper, slides: Images, features: Award, faqs: CircleHelp,
  partners: Handshake, testimonials: Quote, leaders: UserRoundCheck, sigs: UsersRound, resources: BookOpen,
  newsletters: Mail, social: Share2, home: Home, site: Settings, gallery: Image, payments: CreditCard, admin: Settings,
}

export const staffIcon = (name) => ICONS[name] || FileText
