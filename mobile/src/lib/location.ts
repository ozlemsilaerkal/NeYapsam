import * as Location from 'expo-location';
import { useEffect, useState } from 'react';

export interface Coords {
  lat: number;
  lon: number;
}

// Konum izni verilmezse ya da alınamazsa Muğla merkezini kullanıyoruz
export const MUGLA_CENTER: Coords = { lat: 37.2153, lon: 28.3636 };

export type LocationState =
  | { status: 'loading' }
  | { status: 'ready'; coords: Coords; isFallback: boolean; message?: string };

/** Telefonun konumunu bir kez alır. İzin yoksa Muğla merkezine düşer ve bunu belirtir. */
export function useLocation(): LocationState {
  const [state, setState] = useState<LocationState>({ status: 'loading' });

  useEffect(() => {
    let cancelled = false;
    const finish = (next: LocationState) => {
      if (!cancelled) setState(next);
    };

    (async () => {
      try {
        const permission = await Location.requestForegroundPermissionsAsync();
        if (permission.status !== 'granted') {
          finish({
            status: 'ready',
            coords: MUGLA_CENTER,
            isFallback: true,
            message: 'Konum izni verilmedi, Muğla merkezine göre öneriyorum.',
          });
          return;
        }
        // Önce telefonun hatırladığı son konum (anında gelir), yoksa yeni ölçüm (birkaç saniye sürebilir)
        const position =
          (await Location.getLastKnownPositionAsync({ maxAge: 5 * 60_000 })) ??
          (await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }));
        finish({
          status: 'ready',
          coords: { lat: position.coords.latitude, lon: position.coords.longitude },
          isFallback: false,
        });
      } catch {
        finish({
          status: 'ready',
          coords: MUGLA_CENTER,
          isFallback: true,
          message: 'Konum alınamadı, Muğla merkezine göre öneriyorum.',
        });
      }
    })();

    return () => {
      cancelled = true;
    };
  }, []);

  return state;
}
