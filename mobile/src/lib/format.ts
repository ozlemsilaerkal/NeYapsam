import type { Budget, RecommendationItem } from './types';

export function formatDistance(km: number): string {
  if (km < 1) return `${Math.round((km * 1000) / 50) * 50} m`;
  return `${km.toFixed(1).replace('.', ',')} km`;
}

const PRICE_LABEL: Record<Budget, string> = {
  free: 'Ücretsiz',
  cheap: '₺',
  moderate: '₺₺',
  expensive: '₺₺₺',
};

export function formatPrice(item: RecommendationItem): string {
  if (item.kind === 'event') {
    return item.price_tl ? `${item.price_tl} ₺` : 'Ücretsiz';
  }
  return PRICE_LABEL[item.price_level];
}

/** "Bugün 20:00", "Yarın 19:30" ya da "Cmt 21 Ara 20:00" */
export function formatEventTime(iso: string): string {
  const date = new Date(iso);
  const time = date.toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' });
  const today = new Date();
  const tomorrow = new Date();
  tomorrow.setDate(today.getDate() + 1);
  if (date.toDateString() === today.toDateString()) return `Bugün ${time}`;
  if (date.toDateString() === tomorrow.toDateString()) return `Yarın ${time}`;
  const day = date.toLocaleDateString('tr-TR', { weekday: 'short', day: 'numeric', month: 'short' });
  return `${day} ${time}`;
}

/** 95 dakika -> "1 sa 35 dk" */
export function formatDuration(minutes: number): string {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (h === 0) return `${m} dk`;
  return m === 0 ? `${h} sa` : `${h} sa ${m} dk`;
}
