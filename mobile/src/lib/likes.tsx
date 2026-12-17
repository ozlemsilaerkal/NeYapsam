import AsyncStorage from '@react-native-async-storage/async-storage';
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react';

import * as api from './api';
import { useAuth } from './auth';
import { itemKey } from './itemCache';
import type { RecommendationItem, ServerLikedItem } from './types';

/**
 * Beğeniler sunucuda, hesaba bağlı saklanır (telefon değişse de kaybolmaz).
 * "İyimser güncelleme": kalp hemen dolar, istek arkada gider; başarısız olursa geri alınır.
 */

// Eski sürümde beğeniler sadece telefonda tutuluyordu; ilk girişte hesaba aktarıp siliyoruz
const LEGACY_KEY = 'neyapsam:likes:v1';

export interface LikedItem {
  item: RecommendationItem;
  likedAt: string; // ISO tarih
}

interface LikesContextValue {
  liked: LikedItem[];
  loading: boolean;
  error: string | null;
  isLiked: (key: string) => boolean;
  like: (item: RecommendationItem) => void;
  unlike: (key: string) => void;
  reload: () => void;
}

const LikesContext = createContext<LikesContextValue | null>(null);

/** Sunucudaki yer/etkinlik kaydını kartların kullandığı biçime çevirir. */
function toItem(entry: ServerLikedItem): RecommendationItem | null {
  const base = { score: 0, reason: '', score_breakdown: {}, distance_km: null };
  if (entry.kind === 'place' && entry.place) {
    const p = entry.place;
    return {
      ...base,
      kind: 'place',
      id: p.id,
      title: p.name,
      category: p.category,
      latitude: p.latitude,
      longitude: p.longitude,
      is_outdoor: p.is_outdoor,
      price_level: p.price_level,
      energy_level: p.energy_level,
      venue_name: null,
      starts_at: null,
      ends_at: null,
      price_tl: null,
      description: p.description,
      image_url: p.image_url,
      image_attribution: p.image_attribution,
    };
  }
  if (entry.kind === 'event' && entry.event) {
    const e = entry.event;
    return {
      ...base,
      kind: 'event',
      id: e.id,
      title: e.title,
      category: e.category,
      latitude: e.latitude,
      longitude: e.longitude,
      is_outdoor: e.is_outdoor,
      price_level: e.price_tl ? 'cheap' : 'free', // etkinlikte gösterilen fiyat price_tl'dir
      energy_level: e.energy_level,
      venue_name: e.venue_name,
      starts_at: e.starts_at,
      ends_at: e.ends_at,
      price_tl: e.price_tl,
      description: e.description,
      image_url: e.image_url,
      image_attribution: null,
    };
  }
  return null;
}

async function migrateLegacyLikes() {
  const raw = await AsyncStorage.getItem(LEGACY_KEY).catch(() => null);
  if (!raw) return;
  try {
    const old = JSON.parse(raw) as LikedItem[];
    // Eskiden yeniye sırayla gönder ki sunucudaki sıralama korunsun
    for (const entry of [...old].reverse()) {
      // Bu arada silinmiş bir yer 404 verir; onu atlayıp devam ediyoruz
      await api.putLike(entry.item.kind, entry.item.id).catch((err) => {
        if (!(err instanceof api.ApiError && err.status === 404)) throw err;
      });
    }
    await AsyncStorage.removeItem(LEGACY_KEY);
  } catch {
    // İnternet yoksa bir sonraki açılışta tekrar denenir
  }
}

export function LikesProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const userId = user?.id ?? null;
  // key: hesap değişince (çıkış/başka hesapla giriş) içerisi sıfırdan kurulur;
  // böylece önceki hesabın beğenileri bir an bile ekranda kalmaz
  return (
    <LikesStore key={userId ?? 'misafir'} userId={userId}>
      {children}
    </LikesStore>
  );
}

function LikesStore({ userId, children }: { userId: number | null; children: ReactNode }) {
  const [liked, setLiked] = useState<LikedItem[]>([]);
  const [loading, setLoading] = useState(userId != null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  // Kartı kaydırırken daha zengin bilgi (mesafe, "neden bu?") elimizde; sunucudan gelenle ezilmesin
  const details = useRef(new Map<string, RecommendationItem>());

  useEffect(() => {
    if (userId == null) return; // giriş yapılmamış
    let cancelled = false;
    migrateLegacyLikes()
      .then(() => api.fetchLikes())
      .then((entries) => {
        if (cancelled) return;
        const list: LikedItem[] = [];
        for (const entry of entries) {
          const item = toItem(entry);
          if (!item) continue;
          list.push({ item: details.current.get(itemKey(item)) ?? item, likedAt: entry.liked_at });
        }
        setLiked(list);
        setError(null);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof api.ApiError ? err.message : 'Beğeniler yüklenemedi');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [userId, attempt]);

  const like = useCallback((item: RecommendationItem) => {
    const key = itemKey(item);
    details.current.set(key, item);
    setLiked((prev) =>
      prev.some((l) => itemKey(l.item) === key)
        ? prev
        : [{ item, likedAt: new Date().toISOString() }, ...prev], // en yenisi en üstte
    );
    api.putLike(item.kind, item.id).catch(() => {
      // Kaydedilemedi: kalbi geri boşalt
      setLiked((prev) => prev.filter((l) => itemKey(l.item) !== key));
      setError('Beğeni kaydedilemedi, internet bağlantını kontrol et.');
    });
  }, []);

  const unlike = useCallback(
    (key: string) => {
      const removed = liked.find((l) => itemKey(l.item) === key);
      if (!removed) return;
      setLiked((prev) => prev.filter((l) => itemKey(l.item) !== key));
      api.deleteLike(removed.item.kind, removed.item.id).catch(() => {
        // Silinemedi: eski yerine geri koy
        setLiked((prev) =>
          prev.some((l) => itemKey(l.item) === key)
            ? prev
            : [...prev, removed].sort((a, b) => b.likedAt.localeCompare(a.likedAt)),
        );
        setError('Beğeni kaldırılamadı, internet bağlantını kontrol et.');
      });
    },
    [liked],
  );

  const value: LikesContextValue = {
    liked,
    loading,
    error,
    isLiked: (key) => liked.some((l) => itemKey(l.item) === key),
    like,
    unlike,
    reload: () => {
      setLoading(true);
      setError(null);
      setAttempt((n) => n + 1);
    },
  };

  return <LikesContext.Provider value={value}>{children}</LikesContext.Provider>;
}

export function useLikes(): LikesContextValue {
  const ctx = useContext(LikesContext);
  if (!ctx) throw new Error('useLikes, LikesProvider içinde kullanılmalı');
  return ctx;
}
