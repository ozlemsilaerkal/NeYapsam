import * as Location from 'expo-location';
import { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Linking } from 'react-native';

export interface Coords {
  lat: number;
  lon: number;
}

// Konum alınamazsa Muğla merkezini kullanıyoruz
export const MUGLA_CENTER: Coords = { lat: 37.2153, lon: 28.3636 };

/** Kullanıcıya gösterilecek uyarı ve (varsa) çözüm butonu */
export interface LocationIssue {
  message: string;
  actionLabel: string;
  action: () => void;
}

export type LocationState =
  | { status: 'loading' }
  | { status: 'ready'; coords: Coords; isFallback: boolean; issue?: LocationIssue };

/**
 * Konum izni akışı:
 *  - izin verildiyse: telefonun konumu
 *  - reddedildi ama tekrar sorulabilir: "Konum izni ver" butonu (izin penceresini yeniden açar)
 *  - "bir daha sorma" seçildi: Android artık pencere göstermez -> "Ayarları aç" butonu
 *  - telefonun konum servisi kapalı: kullanıcıya söylenir
 * Her durumda öneriler Muğla merkezine göre çalışmaya devam eder.
 * Kullanıcı ayarlardan geri dönünce (uygulama tekrar öne gelince) izin yeniden kontrol edilir.
 * Sadece "uygulamayı kullanırken" izni istenir; arka planda konum ALINMAZ.
 */
export function useLocation(): LocationState {
  const [state, setState] = useState<LocationState>({ status: 'loading' });
  // Artınca konum yeniden okunur (butona basınca ya da uygulama öne gelince)
  const [check, setCheck] = useState(0);
  const recheck = useCallback(() => setCheck((n) => n + 1), []);

  useEffect(() => {
    let cancelled = false;
    const finish = (next: LocationState) => {
      if (!cancelled) setState(next);
    };
    const fallback = (issue: LocationIssue) =>
      finish({ status: 'ready', coords: MUGLA_CENTER, isFallback: true, issue });

    (async () => {
      try {
        // İlk açılışta izin penceresini göster; sonraki kontrollerde sadece durumu oku
        let permission = await Location.getForegroundPermissionsAsync();
        if (permission.status === 'undetermined') {
          permission = await Location.requestForegroundPermissionsAsync();
        }

        if (permission.status !== 'granted') {
          if (permission.canAskAgain) {
            fallback({
              message: 'Konum izni olmadan Muğla merkezine göre öneriyorum.',
              actionLabel: 'Konum izni ver',
              action: async () => {
                await Location.requestForegroundPermissionsAsync();
                recheck();
              },
            });
          } else {
            fallback({
              message: 'Konum izni kapalı. Ayarlardan "Uygulamayı kullanırken" seçeneğini açabilirsin.',
              actionLabel: 'Ayarları aç',
              action: () => Linking.openSettings(),
            });
          }
          return;
        }

        if (!(await Location.hasServicesEnabledAsync())) {
          fallback({
            message: 'Telefonunun konum servisi kapalı, Muğla merkezine göre öneriyorum.',
            actionLabel: 'Tekrar dene',
            action: recheck,
          });
          return;
        }

        // Önce telefonun hatırladığı son konum (anında gelir), yoksa yeni ölçüm
        const position =
          (await Location.getLastKnownPositionAsync({ maxAge: 5 * 60_000 })) ??
          (await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }));
        finish({
          status: 'ready',
          coords: { lat: position.coords.latitude, lon: position.coords.longitude },
          isFallback: false,
        });
      } catch {
        fallback({
          message: 'Konum alınamadı, Muğla merkezine göre öneriyorum.',
          actionLabel: 'Tekrar dene',
          action: recheck,
        });
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [check, recheck]);

  // Kullanıcı ayarlardan uygulamaya dönünce izni yeniden kontrol et.
  // Sadece konum alınamamışken: aksi halde her geri dönüşte kart destesi baştan yüklenirdi.
  const isFallback = useRef(false);
  useEffect(() => {
    isFallback.current = state.status === 'ready' && state.isFallback;
  }, [state]);
  useEffect(() => {
    const subscription = AppState.addEventListener('change', (next) => {
      if (next === 'active' && isFallback.current) recheck();
    });
    return () => subscription.remove();
  }, [recheck]);

  return state;
}
