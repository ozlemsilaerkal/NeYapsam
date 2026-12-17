import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';

import type { Category, Mood } from './types';

// Tercihler telefonda AsyncStorage'da saklanır: uygulama kapanıp açılınca kaybolmaz.
// Anahtardaki "v1": ileride biçim değişirse eski kayıtları ayırt edebilmek için.
const STORAGE_KEY = 'neyapsam:preferences:v1';

const DEFAULT_MOOD: Mood = { energy: 'medium', budget: 'cheap', group: false };

interface Stored {
  likes: Category[];
  mood: Mood;
}

interface PreferencesContextValue extends Stored {
  loaded: boolean; // AsyncStorage'dan okuma bitti mi?
  setLikes: (likes: Category[]) => void;
  setMood: (mood: Mood) => void;
}

// Context: bir değeri tüm ekranlara "prop olarak elden ele vermeden" ulaştırmanın yolu
const PreferencesContext = createContext<PreferencesContextValue | null>(null);

export function PreferencesProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<Stored>({ likes: [], mood: DEFAULT_MOOD });
  const [loaded, setLoaded] = useState(false);

  // Uygulama açılınca bir kez: kayıtlı tercihleri oku
  useEffect(() => {
    AsyncStorage.getItem(STORAGE_KEY)
      .then((raw) => {
        if (raw) {
          const saved = JSON.parse(raw) as Partial<Stored>;
          setState({
            likes: saved.likes ?? [],
            mood: { ...DEFAULT_MOOD, ...saved.mood },
          });
        }
      })
      .catch(() => {
        // Okunamazsa varsayılanlarla devam et; uygulama açılmaya devam etsin
      })
      .finally(() => setLoaded(true));
  }, []);

  const save = useCallback((next: Stored) => {
    setState(next);
    AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(next)).catch(() => {});
  }, []);

  const value: PreferencesContextValue = {
    ...state,
    loaded,
    setLikes: (likes) => save({ ...state, likes }),
    setMood: (mood) => save({ ...state, mood }),
  };

  return <PreferencesContext.Provider value={value}>{children}</PreferencesContext.Provider>;
}

export function usePreferences(): PreferencesContextValue {
  const ctx = useContext(PreferencesContext);
  if (!ctx) throw new Error('usePreferences, PreferencesProvider içinde kullanılmalı');
  return ctx;
}
