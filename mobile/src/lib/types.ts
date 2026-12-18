// Backend'deki şemaların TypeScript karşılıkları (backend/app/routers/recommendations.py)

export type Energy = 'low' | 'medium' | 'high';
export type Budget = 'free' | 'cheap' | 'moderate' | 'expensive';

export type PlaceCategory =
  | 'cafe' | 'nature' | 'beach' | 'history' | 'museum' | 'viewpoint' | 'park' | 'sport';
export type EventCategory =
  | 'quiz_night' | 'painting' | 'game_night' | 'music' | 'workshop' | 'other';
export type Category = PlaceCategory | EventCategory;

export interface Mood {
  energy: Energy;
  budget: Budget;
  group: boolean; // true = arkadaşlarla, false = yalnız
}

export interface WeatherSummary {
  condition: string;
  condition_tr: string;
  temperature_c: number;
  minutes_until_sunset: number | null;
}

export interface RecommendationItem {
  kind: 'place' | 'event';
  id: number;
  title: string;
  category: Category;
  latitude: number;
  longitude: number;
  /** Beğenilerden açılan kartlarda (sunucudan) mesafe bilinmez: null */
  distance_km: number | null;
  is_outdoor: boolean;
  price_level: Budget;
  energy_level: Energy;
  score: number;
  reason: string; // beğenilerden gelen kartlarda boş olabilir
  score_breakdown: Record<string, number>;
  venue_name: string | null;
  starts_at: string | null; // ISO tarih metni
  ends_at: string | null;
  price_tl: number | null;
  description: string | null;
  image_url: string | null;
  image_attribution?: string | null;
}

export interface RecommendationResponse {
  weather: WeatherSummary | null;
  items: RecommendationItem[];
}

// ---------- Hesap ----------

export type UserRole = 'seeker' | 'organizer';

export interface User {
  id: number;
  email: string;
  display_name: string;
  role: UserRole;
  is_admin: boolean;
  created_at: string;
}

// ---------- Sunucudaki beğeniler (backend/app/routers/likes.py) ----------

export interface ServerPlace {
  id: number;
  name: string;
  description: string | null;
  category: PlaceCategory;
  latitude: number;
  longitude: number;
  is_outdoor: boolean;
  price_level: Budget;
  energy_level: Energy;
  image_url: string | null;
  image_attribution: string | null;
}

export interface ServerEvent {
  id: number;
  title: string;
  description: string | null;
  category: EventCategory;
  venue_name: string;
  latitude: number;
  longitude: number;
  starts_at: string;
  ends_at: string | null;
  price_tl: number | null;
  is_outdoor: boolean;
  energy_level: Energy;
  image_url: string | null;
}

export interface ServerLikedItem {
  kind: 'place' | 'event';
  liked_at: string;
  place: ServerPlace | null;
  event: ServerEvent | null;
}

// ---------- Organizatör (backend/app/routers/organizer.py) ----------

export type EventStatus = 'pending' | 'approved' | 'rejected';

/** Etkinlik ekleme/güncelleme formundan sunucuya gidenler */
export interface EventInput {
  title: string;
  description: string | null;
  category: EventCategory;
  venue_name: string;
  latitude: number;
  longitude: number;
  starts_at: string; // ISO, saat dilimiyle
  ends_at: string | null;
  price_tl: number | null; // null = ücretsiz
  is_outdoor: boolean;
  energy_level: Energy;
  source_url: string | null;
}

export interface OrganizerEvent extends EventInput {
  id: number;
  image_url: string | null;
  status: EventStatus;
  rejection_reason: string | null;
  created_at: string;
}
