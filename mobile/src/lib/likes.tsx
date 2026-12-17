import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';

import { itemKey } from './itemCache';
import type { RecommendationItem } from './types';

// Beğenilen kartların bir kopyası telefonda saklanır; uygulama kapansa da kaybolmaz.
const STORAGE_KEY = 'neyapsam:likes:v1';

export interface LikedItem {
  item: RecommendationItem;
  likedAt: string; // ISO tarih
}

interface LikesContextValue {
  liked: LikedItem[];
  isLiked: (key: string) => boolean;
  like: (item: RecommendationItem) => void;
  unlike: (key: string) => void;
}

const LikesContext = createContext<LikesContextValue | null>(null);

export function LikesProvider({ children }: { children: ReactNode }) {
  const [liked, setLiked] = useState<LikedItem[]>([]);

  useEffect(() => {
    AsyncStorage.getItem(STORAGE_KEY)
      .then((raw) => {
        if (raw) setLiked(JSON.parse(raw) as LikedItem[]);
      })
      .catch(() => {});
  }, []);

  // Her değişiklikte hem ekranı (state) hem depolamayı güncelle
  const update = useCallback((compute: (prev: LikedItem[]) => LikedItem[]) => {
    setLiked((prev) => {
      const next = compute(prev);
      AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(next)).catch(() => {});
      return next;
    });
  }, []);

  const value: LikesContextValue = {
    liked,
    isLiked: (key) => liked.some((l) => itemKey(l.item) === key),
    like: (item) =>
      update((prev) =>
        prev.some((l) => itemKey(l.item) === itemKey(item))
          ? prev
          : [{ item, likedAt: new Date().toISOString() }, ...prev], // en yenisi en üstte
      ),
    unlike: (key) => update((prev) => prev.filter((l) => itemKey(l.item) !== key)),
  };

  return <LikesContext.Provider value={value}>{children}</LikesContext.Provider>;
}

export function useLikes(): LikesContextValue {
  const ctx = useContext(LikesContext);
  if (!ctx) throw new Error('useLikes, LikesProvider içinde kullanılmalı');
  return ctx;
}
