import {
  Award, BadgeCheck, BookOpen, Briefcase, CalendarCheck, CalendarDays, Download, GraduationCap,
  HandHeart, Library, Map, MapPin, Megaphone, MessagesSquare, Search, Sparkles, Star, Users,
  UsersRound, Lightbulb, Globe, Presentation, Trophy,
} from 'lucide-react'

/* The admin stores Material icon names for features and statistics. */
const MATERIAL = {
  people: Users, groups: UsersRound, diversity_3: UsersRound, group: Users, person: Users,
  event: CalendarDays, event_available: CalendarCheck, calendar_today: CalendarDays,
  school: GraduationCap, menu_book: BookOpen, library_books: Library, auto_stories: BookOpen,
  work: Briefcase, volunteer_activism: HandHeart, search: Search, download: Download,
  workspace_premium: Award, verified: BadgeCheck, location_city: Map, location_on: MapPin, place: MapPin,
  campaign: Megaphone, forum: MessagesSquare, star: Star, emoji_events: Trophy, lightbulb: Lightbulb,
  public: Globe, co_present: Presentation,
  // names used by the home page statistics
  users: Users, map: Map, badge: Award,
}

export function iconFor(name) {
  return MATERIAL[name] || Sparkles
}
