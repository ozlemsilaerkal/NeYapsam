// GEÇİCİ EKRAN: 6. adımda backend bağlantısını doğrulamak için basit bir liste.
// 7. adımda yerini kaydırmalı kart destesi alacak.

import { useEffect, useState } from 'react';
import { ActivityIndicator, FlatList, StyleSheet, Text, View } from 'react-native';

import { PrimaryButton } from '@/components/PrimaryButton';
import { colors } from '@/constants/colors';
import { ApiError, fetchRecommendations } from '@/lib/api';
import { categoryLabel } from '@/lib/categories';
import { usePreferences } from '@/lib/preferences';
import type { RecommendationResponse } from '@/lib/types';

// Şimdilik sabit konum: Muğla merkezi. 7. adımda telefonun gerçek konumu kullanılacak.
const MUGLA_CENTER = { lat: 37.2153, lon: 28.3636 };

export default function RecommendationsScreen() {
  const { likes, mood } = usePreferences();
  const [data, setData] = useState<RecommendationResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  // "Tekrar dene" bu sayacı artırır; useEffect bağımlılığı değiştiği için istek yeniden atılır
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    // Kullanıcı cevap gelmeden ekrandan çıkarsa, gelen cevabı yok saymak için bayrak
    let cancelled = false;
    fetchRecommendations({ ...MUGLA_CENTER, mood, likes })
      .then((result) => {
        if (!cancelled) setData(result);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : 'Beklenmeyen bir hata oluştu');
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true; // temizlik fonksiyonu: ekran kapanınca ya da istek yenilenince çalışır
    };
  }, [likes, mood, attempt]);

  const retry = () => {
    setLoading(true);
    setError(null);
    setAttempt((n) => n + 1);
  };

  if (loading) {
    return (
      <View style={styles.center}>
        <ActivityIndicator size="large" color={colors.primary} />
        <Text style={styles.muted}>Senin için bakıyorum...</Text>
      </View>
    );
  }

  if (error) {
    return (
      <View style={styles.center}>
        <Text style={styles.error}>{error}</Text>
        <PrimaryButton title="Tekrar dene" onPress={retry} />
      </View>
    );
  }

  return (
    <FlatList
      data={data?.items ?? []}
      keyExtractor={(item) => `${item.kind}-${item.id}`}
      contentContainerStyle={styles.list}
      ListHeaderComponent={
        data?.weather ? (
          <Text style={styles.weather}>
            {data.weather.condition_tr}, {Math.round(data.weather.temperature_c)}°C
            {data.weather.minutes_until_sunset != null &&
              ` · gün batımına ${data.weather.minutes_until_sunset} dk`}
          </Text>
        ) : undefined
      }
      ListEmptyComponent={<Text style={styles.muted}>Yakınında uygun bir şey bulamadım.</Text>}
      renderItem={({ item }) => (
        <View style={styles.card}>
          <Text style={styles.category}>
            {categoryLabel(item.category)} · {item.distance_km.toFixed(1)} km
          </Text>
          <Text style={styles.title}>{item.title}</Text>
          <Text style={styles.reason}>{item.reason}</Text>
        </View>
      )}
    />
  );
}

const styles = StyleSheet.create({
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24, gap: 16 },
  list: { padding: 16, gap: 12 },
  weather: { fontSize: 15, color: colors.textMuted, marginBottom: 4 },
  card: {
    backgroundColor: colors.surface,
    borderRadius: 14,
    padding: 16,
    gap: 4,
    borderWidth: 1,
    borderColor: colors.border,
  },
  category: { fontSize: 13, color: colors.textMuted },
  title: { fontSize: 18, fontWeight: '600', color: colors.text },
  reason: { fontSize: 15, color: colors.primary },
  muted: { fontSize: 15, color: colors.textMuted, textAlign: 'center' },
  error: { fontSize: 16, color: colors.danger, textAlign: 'center' },
});
