import { router, Stack } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { PrimaryButton } from '@/components/PrimaryButton';
import { SwipeCard, type SwipeCardHandle, type SwipeDirection } from '@/components/SwipeCard';
import { colors } from '@/constants/colors';
import { ApiError, fetchRecommendations } from '@/lib/api';
import { itemKey, rememberRecommendations } from '@/lib/itemCache';
import { useLikes } from '@/lib/likes';
import { useLocation } from '@/lib/location';
import { usePreferences } from '@/lib/preferences';
import type { RecommendationItem, RecommendationResponse } from '@/lib/types';

const VISIBLE_CARDS = 3; // aynı anda çizilen kart sayısı (hepsini çizmek gereksiz yere yavaşlatır)

export default function RecommendationsScreen() {
  const { likes, mood } = usePreferences();
  const { like, liked } = useLikes();
  const location = useLocation();

  const [data, setData] = useState<RecommendationResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [index, setIndex] = useState(0); // destede en üstteki kartın sırası
  const [attempt, setAttempt] = useState(0);
  const topCard = useRef<SwipeCardHandle>(null);

  const coords = location.status === 'ready' ? location.coords : null;

  useEffect(() => {
    if (!coords) return; // konum gelene kadar bekle
    let cancelled = false;
    fetchRecommendations({ ...coords, mood, likes })
      .then((result) => {
        if (cancelled) return;
        rememberRecommendations(result.items, result.weather);
        setData(result);
        setIndex(0);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : 'Beklenmeyen bir hata oluştu');
        }
      });
    return () => {
      cancelled = true;
    };
    // coords nesnesi her render'da yeni olabileceği için sayılarına bağlıyoruz
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [coords?.lat, coords?.lon, mood, likes, attempt]);

  const reload = () => {
    setData(null);
    setError(null);
    setAttempt((n) => n + 1);
  };

  const headerRight = () => (
    <Pressable onPress={() => router.push('/liked')} hitSlop={12} accessibilityLabel="Beğenilenler">
      <Text style={styles.headerLink}>♥ {liked.length}</Text>
    </Pressable>
  );

  const screenOptions = <Stack.Screen options={{ headerRight }} />;

  if (error) {
    return (
      <View style={styles.center}>
        {screenOptions}
        <Text style={styles.error}>{error}</Text>
        <PrimaryButton title="Tekrar dene" onPress={reload} />
      </View>
    );
  }

  if (!data) {
    return (
      <View style={styles.center}>
        {screenOptions}
        <ActivityIndicator size="large" color={colors.primary} />
        <Text style={styles.muted}>
          {location.status === 'loading' ? 'Konumun alınıyor...' : 'Senin için bakıyorum...'}
        </Text>
      </View>
    );
  }

  const items = data.items;
  const current = items[index];

  const onSwiped = (item: RecommendationItem, direction: SwipeDirection) => {
    if (direction === 'right') like(item);
    setIndex((i) => i + 1);
  };

  return (
    <SafeAreaView style={styles.safe} edges={['bottom']}>
      {screenOptions}

      <View style={styles.info}>
        {data.weather && (
          <Text style={styles.muted}>
            {data.weather.condition_tr}, {Math.round(data.weather.temperature_c)}°C
          </Text>
        )}
        {location.status === 'ready' && location.issue && (
          <View style={styles.issue}>
            <Text style={styles.notice}>{location.issue.message}</Text>
            <Pressable onPress={location.issue.action} hitSlop={8}>
              <Text style={styles.issueAction}>{location.issue.actionLabel}</Text>
            </Pressable>
          </View>
        )}
      </View>

      <View style={styles.deck}>
        {current ? (
          // Ters sırada çiziyoruz: en son çizilen en üstte görünür
          items
            .slice(index, index + VISIBLE_CARDS)
            .map((item, offset) => (
              <View
                key={itemKey(item)}
                style={[styles.cardSlot, { transform: [{ scale: 1 - offset * 0.04 }, { translateY: offset * 10 }] }]}
                pointerEvents={offset === 0 ? 'auto' : 'none'}>
                <SwipeCard
                  ref={offset === 0 ? topCard : undefined}
                  item={item}
                  onSwiped={(direction) => onSwiped(item, direction)}
                  onPress={() => router.push({ pathname: '/detail/[key]', params: { key: itemKey(item) } })}
                />
              </View>
            ))
            .reverse()
        ) : (
          <View style={styles.center}>
            <Text style={styles.endTitle}>Hepsi bu kadar 🎉</Text>
            <Text style={styles.muted}>
              {items.length === 0
                ? 'Yakınında uygun bir şey bulamadım. Modunu ya da zevklerini değiştirmeyi dene.'
                : 'Beğendiklerine ♥ sekmesinden ulaşabilirsin.'}
            </Text>
            <PrimaryButton title="Yeniden yükle" onPress={reload} />
          </View>
        )}
      </View>

      {current && (
        <View style={styles.actions}>
          <RoundButton label="✕" color={colors.nope} onPress={() => topCard.current?.swipe('left')} hint="Geç" />
          <Text style={styles.counter}>
            {index + 1} / {items.length}
          </Text>
          <RoundButton label="♥" color={colors.primary} onPress={() => topCard.current?.swipe('right')} hint="Beğen" />
        </View>
      )}
    </SafeAreaView>
  );
}

function RoundButton(props: { label: string; color: string; onPress: () => void; hint: string }) {
  return (
    <Pressable
      onPress={props.onPress}
      accessibilityLabel={props.hint}
      style={({ pressed }) => [styles.round, { borderColor: props.color }, pressed && { opacity: 0.6 }]}>
      <Text style={[styles.roundLabel, { color: props.color }]}>{props.label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24, gap: 16 },
  info: { paddingHorizontal: 20, gap: 4, minHeight: 24 },
  deck: { flex: 1, margin: 16 },
  cardSlot: { ...StyleSheet.absoluteFill },
  actions: {
    flexDirection: 'row',
    justifyContent: 'space-evenly',
    alignItems: 'center',
    paddingBottom: 16,
  },
  round: {
    width: 64,
    height: 64,
    borderRadius: 32,
    borderWidth: 2,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.surface,
  },
  roundLabel: { fontSize: 28, fontWeight: '700' },
  counter: { fontSize: 15, color: colors.textMuted },
  headerLink: { fontSize: 17, color: colors.primaryStrong, fontWeight: '600' },
  muted: { fontSize: 15, color: colors.textMuted, textAlign: 'center' },
  notice: { fontSize: 13, color: colors.textMuted, flexShrink: 1 },
  issue: { flexDirection: 'row', alignItems: 'center', gap: 12, justifyContent: 'space-between' },
  issueAction: { fontSize: 14, fontWeight: '600', color: colors.primaryStrong },
  error: { fontSize: 16, color: colors.danger, textAlign: 'center' },
  endTitle: { fontSize: 24, fontWeight: '700', color: colors.text },
});
