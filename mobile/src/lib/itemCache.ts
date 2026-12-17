import type { RecommendationItem, WeatherSummary } from './types';

/**
 * Son öneri listesini bellekte tutar; detay ekranı karta ait veriyi buradan okur.
 * (Bütün nesneyi ekran adresine koymak yerine sadece anahtarını gönderiyoruz: /detail/place-12)
 */

export function itemKey(item: Pick<RecommendationItem, 'kind' | 'id'>): string {
  return `${item.kind}-${item.id}`;
}

export interface WeatherContext {
  summary: WeatherSummary;
  sunsetAt: number | null; // ms cinsinden zaman damgası; geri sayımı canlı hesaplamak için
}

const items = new Map<string, RecommendationItem>();
let weather: WeatherContext | null = null;

export function rememberRecommendations(list: RecommendationItem[], summary: WeatherSummary | null) {
  list.forEach((item) => items.set(itemKey(item), item));
  weather = summary
    ? {
        summary,
        sunsetAt:
          summary.minutes_until_sunset != null
            ? Date.now() + summary.minutes_until_sunset * 60_000
            : null,
      }
    : null;
}

export function getCachedItem(key: string): RecommendationItem | undefined {
  return items.get(key);
}

export function getCachedWeather(): WeatherContext | null {
  return weather;
}
