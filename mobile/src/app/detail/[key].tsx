import { Stack, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { Linking, ScrollView, StyleSheet, Text, View } from 'react-native';
import MapView, { Marker } from 'react-native-maps';
import { SafeAreaView } from 'react-native-safe-area-context';

import { CardVisual } from '@/components/CardVisual';
import { PrimaryButton } from '@/components/PrimaryButton';
import { colors } from '@/constants/colors';
import { categoryLabel } from '@/lib/categories';
import {
  formatDistance,
  formatDuration,
  formatEventTime,
  formatPrice,
} from '@/lib/format';
import { getCachedItem, getCachedWeather, itemKey } from '@/lib/itemCache';
import { useLikes } from '@/lib/likes';

// [key].tsx: köşeli parantez "dinamik" ekran demek; /detail/place-12 adresinde key = "place-12"
export default function DetailScreen() {
  const { key } = useLocalSearchParams<{ key: string }>();
  const { liked, isLiked, like, unlike } = useLikes();

  // Önce son öneri listesine, yoksa beğenilenlere bak (uygulama yeniden açıldıysa liste boştur)
  const item = getCachedItem(key) ?? liked.find((l) => itemKey(l.item) === key)?.item;
  const weather = getCachedWeather();
  const sunsetMinutes = useMinutesUntil(weather?.sunsetAt ?? null);

  if (!item) {
    return (
      <View style={styles.center}>
        <Text style={styles.muted}>Bu öneri artık bulunamadı.</Text>
      </View>
    );
  }

  const favourite = isLiked(key);
  const openDirections = () =>
    Linking.openURL(
      `https://www.google.com/maps/dir/?api=1&destination=${item.latitude},${item.longitude}`,
    );

  return (
    <SafeAreaView style={styles.safe} edges={['bottom']}>
      <Stack.Screen options={{ title: categoryLabel(item.category) }} />
      <ScrollView contentContainerStyle={styles.content}>
        {item.image_url ? (
          <View style={styles.photoBlock}>
            <CardVisual
              category={item.category}
              imageUrl={item.image_url}
              label={item.title}
              style={styles.photo}
            />
            {/* Lisans (ör. CC BY-SA) fotoğrafın sahibini ve lisansı göstermemizi şart koşar */}
            {item.image_attribution ? (
              <Text style={styles.attribution}>{item.image_attribution}</Text>
            ) : null}
          </View>
        ) : null}

        <MapView
          style={styles.map}
          initialRegion={{
            latitude: item.latitude,
            longitude: item.longitude,
            latitudeDelta: 0.02,
            longitudeDelta: 0.02,
          }}
          showsUserLocation>
          <Marker
            coordinate={{ latitude: item.latitude, longitude: item.longitude }}
            title={item.title}
            pinColor={colors.primary}
          />
        </MapView>

        <Text style={styles.title}>{item.title}</Text>
        {item.description ? <Text style={styles.description}>{item.description}</Text> : null}

        {item.reason ? (
          <View style={styles.reasonBox}>
            <Text style={styles.reasonLabel}>Neden bu?</Text>
            <Text style={styles.reason}>{item.reason}</Text>
          </View>
        ) : null}

        <View style={styles.facts}>
          {item.distance_km != null && (
            <Fact label="Mesafe" value={`📍 ${formatDistance(item.distance_km)}`} />
          )}
          <Fact label="Fiyat" value={formatPrice(item)} />
          <Fact label="Mekan" value={item.is_outdoor ? '🌤️ Açık hava' : '🏠 Kapalı'} />
          {item.kind === 'event' && item.starts_at && (
            <Fact label="Ne zaman" value={`🗓️ ${formatEventTime(item.starts_at)}`} />
          )}
          {item.kind === 'event' && item.venue_name && (
            <Fact label="Nerede" value={item.venue_name} />
          )}
          {weather && (
            <Fact
              label="Hava (şimdi)"
              value={`${weather.summary.condition_tr}, ${Math.round(weather.summary.temperature_c)}°C`}
            />
          )}
          {weather && (
            <Fact
              label="Gün batımı"
              value={sunsetMinutes != null ? `🌅 ${formatDuration(sunsetMinutes)} kaldı` : 'Güneş battı 🌙'}
            />
          )}
        </View>
      </ScrollView>

      <View style={styles.footer}>
        <PrimaryButton title="Yol tarifi al 🧭" onPress={openDirections} />
        <PrimaryButton
          title={favourite ? '♥ Beğenilerden çıkar' : '♡ Beğen'}
          onPress={() => (favourite ? unlike(key) : like(item))}
        />
      </View>
    </SafeAreaView>
  );
}

/** Hedef zamana kalan dakikayı her 30 sn'de bir günceller (geri sayım). */
function useMinutesUntil(targetMs: number | null): number | null {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (targetMs == null) return;
    const timer = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(timer); // ekran kapanınca sayacı durdur
  }, [targetMs]);
  if (targetMs == null) return null;
  const minutes = Math.floor((targetMs - now) / 60_000);
  return minutes > 0 ? minutes : null;
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.fact}>
      <Text style={styles.factLabel}>{label}</Text>
      <Text style={styles.factValue}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 },
  content: { padding: 16, gap: 16 },
  photoBlock: { gap: 6 },
  photo: { height: 240, borderRadius: 16 },
  attribution: { fontSize: 12, color: colors.textMuted },
  map: { height: 220, borderRadius: 16 },
  title: { fontSize: 26, fontWeight: '700', color: colors.text },
  description: { fontSize: 15, lineHeight: 21, color: colors.textMuted },
  reasonBox: { backgroundColor: colors.primarySoft, borderRadius: 14, padding: 14, gap: 4 },
  reasonLabel: { fontSize: 12, fontWeight: '700', color: colors.primaryStrong, textTransform: 'uppercase' },
  reason: { fontSize: 17, color: colors.text },
  facts: {
    backgroundColor: colors.surface,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: colors.border,
  },
  fact: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingVertical: 12,
    paddingHorizontal: 14,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: colors.border,
    gap: 12,
  },
  factLabel: { fontSize: 15, color: colors.textMuted },
  factValue: { fontSize: 15, color: colors.text, flexShrink: 1, textAlign: 'right' },
  muted: { fontSize: 15, color: colors.textMuted },
  footer: { padding: 16, gap: 10 },
});
