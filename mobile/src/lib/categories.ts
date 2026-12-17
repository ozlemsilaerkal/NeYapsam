import type { Budget, Category, Energy } from './types';

export interface CategoryOption {
  value: Category;
  label: string;
  emoji: string;
}

// Onboarding'de gösterilen seçenekler (backend'deki enum değerleriyle aynı olmalı)
export const PLACE_CATEGORIES: CategoryOption[] = [
  { value: 'cafe', label: 'Kafeler', emoji: '☕' },
  { value: 'nature', label: 'Doğa', emoji: '🌲' },
  { value: 'beach', label: 'Deniz', emoji: '🏖️' },
  { value: 'history', label: 'Tarihi yerler', emoji: '🏛️' },
  { value: 'museum', label: 'Müzeler', emoji: '🖼️' },
  { value: 'viewpoint', label: 'Manzara', emoji: '🌄' },
  { value: 'park', label: 'Parklar', emoji: '🌳' },
  { value: 'sport', label: 'Spor', emoji: '🏃' },
];

export const EVENT_CATEGORIES: CategoryOption[] = [
  { value: 'quiz_night', label: 'Quiz gecesi', emoji: '🧠' },
  { value: 'painting', label: 'Boyama', emoji: '🎨' },
  { value: 'game_night', label: 'Oyun gecesi', emoji: '🎲' },
  { value: 'music', label: 'Müzik', emoji: '🎶' },
  { value: 'workshop', label: 'Atölye', emoji: '🛠️' },
];

export const ENERGY_OPTIONS: { value: Energy; label: string }[] = [
  { value: 'low', label: '😌 Düşük' },
  { value: 'medium', label: '🙂 Orta' },
  { value: 'high', label: '⚡ Yüksek' },
];

export const BUDGET_OPTIONS: { value: Budget; label: string }[] = [
  { value: 'free', label: 'Ücretsiz' },
  { value: 'cheap', label: '₺' },
  { value: 'moderate', label: '₺₺' },
  { value: 'expensive', label: '₺₺₺' },
];

export const GROUP_OPTIONS: { value: boolean; label: string }[] = [
  { value: false, label: '🙋 Yalnız' },
  { value: true, label: '👯 Arkadaşlarla' },
];

// "Diğer" onboarding'de seçilemez ama etkinliklerde görünebilir
const OTHER: CategoryOption = { value: 'other', label: 'Etkinlik', emoji: '✨' };
const ALL = [...PLACE_CATEGORIES, ...EVENT_CATEGORIES, OTHER];

export function categoryOption(value: Category): CategoryOption {
  return ALL.find((c) => c.value === value) ?? OTHER;
}

export function categoryLabel(value: Category): string {
  const option = categoryOption(value);
  return `${option.emoji} ${option.label}`;
}

/**
 * Fotoğrafı olmayan kartlarda gösterilen renk geçişleri (üstten alta).
 * Uygulamanın sıcak gün batımı paletiyle uyumlu, her kategori bir bakışta ayırt edilsin diye farklı.
 */
export const CATEGORY_GRADIENTS: Record<Category, [string, string]> = {
  cafe: ['#F6C28B', '#C9734A'],
  nature: ['#A8D5A2', '#3F8F5B'],
  beach: ['#9ED8F0', '#2F86B5'],
  history: ['#F2D3A0', '#B5793B'],
  museum: ['#E3C4F0', '#8A55B0'],
  viewpoint: ['#FFB347', '#FF4E6A'],
  park: ['#C8E6A0', '#5E9E45'],
  sport: ['#FFD27A', '#E0703A'],
  quiz_night: ['#B9A8F5', '#5B3FB5'],
  painting: ['#FFB0C8', '#D6336C'],
  game_night: ['#8FD3C8', '#2C8577'],
  music: ['#FF9DB0', '#4A1F5C'],
  workshop: ['#F5C99B', '#9A5B2E'],
  other: ['#FFE066', '#FF4E6A'],
};
