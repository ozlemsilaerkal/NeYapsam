import type { Category, Mood, RecommendationResponse } from './types';

// EXPO_PUBLIC_ ile başlayan ortam değişkenleri derleme sırasında koda gömülür (mobile/.env).
// Telefon "localhost" ile bilgisayarına ulaşamaz; bilgisayarın ağdaki IP adresi gerekir.
export const API_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000';

const TIMEOUT_MS = 10_000;

export class ApiError extends Error {}

async function getJson<T>(path: string, params: Record<string, string>): Promise<T> {
  const url = `${API_URL}${path}?${new URLSearchParams(params).toString()}`;

  // fetch'in kendi zaman aşımı yok; AbortController ile 10 sn sonra isteği iptal ediyoruz
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  try {
    const response = await fetch(url, { signal: controller.signal });
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new ApiError(body?.detail ?? `Sunucu hatası (${response.status})`);
    }
    return (await response.json()) as T;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    throw new ApiError(
      `Sunucuya ulaşılamadı (${API_URL}). Backend açık mı, telefon ve bilgisayar aynı Wi-Fi'da mı?`,
    );
  } finally {
    clearTimeout(timer);
  }
}

export function fetchRecommendations(args: {
  lat: number;
  lon: number;
  mood: Mood;
  likes: Category[];
}): Promise<RecommendationResponse> {
  return getJson<RecommendationResponse>('/recommendations', {
    lat: String(args.lat),
    lon: String(args.lon),
    energy: args.mood.energy,
    budget: args.mood.budget,
    group: String(args.mood.group),
    likes: args.likes.join(','),
  });
}
