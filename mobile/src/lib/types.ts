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
  distance_km: number;
  is_outdoor: boolean;
  price_level: Budget;
  energy_level: Energy;
  score: number;
  reason: string;
  score_breakdown: Record<string, number>;
  venue_name: string | null;
  starts_at: string | null; // ISO tarih metni
  ends_at: string | null;
  price_tl: number | null;
  description: string | null;
  image_url: string | null;
}

export interface RecommendationResponse {
  weather: WeatherSummary | null;
  items: RecommendationItem[];
}
