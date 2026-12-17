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

const ALL = [...PLACE_CATEGORIES, ...EVENT_CATEGORIES];

export function categoryLabel(value: Category): string {
  const option = ALL.find((c) => c.value === value);
  return option ? `${option.emoji} ${option.label}` : value;
}
