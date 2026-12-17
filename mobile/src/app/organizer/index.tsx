import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { ActivityIndicator, FlatList, Pressable, RefreshControl, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { CardVisual } from '@/components/CardVisual';
import { PrimaryButton } from '@/components/PrimaryButton';
import { colors } from '@/constants/colors';
import { ApiError, fetchMyEvents } from '@/lib/api';
import { categoryLabel } from '@/lib/categories';
import { formatEventTime } from '@/lib/format';
import type { EventStatus, OrganizerEvent } from '@/lib/types';

// Rozet renkleri: metin/arka plan çiftleri WCAG AA kontrastını (4.5:1) geçer
const STATUS: Record<EventStatus, { label: string; color: string; background: string }> = {
  pending: { label: '⏳ Onay bekliyor', color: '#7A4B00', background: '#FFF1D6' },
  approved: { label: '✅ Yayında', color: '#1E6B3A', background: '#E3F5E8' },
  rejected: { label: '✕ Reddedildi', color: colors.danger, background: '#FDECEA' },
};

export default function OrganizerEventsScreen() {
  const [events, setEvents] = useState<OrganizerEvent[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  // "Bitti" rozeti için şimdiki zaman: liste her yüklendiğinde güncellenir
  const [now, setNow] = useState(0);

  const load = useCallback(async () => {
    try {
      setEvents(await fetchMyEvents());
      setNow(Date.now());
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Etkinlikler yüklenemedi');
    }
  }, []);

  // Ekrana her dönüldüğünde (ör. formdan kaydettikten sonra) listeyi tazele
  useFocusEffect(
    useCallback(() => {
      void load();
    }, [load]),
  );

  const onRefresh = async () => {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  };

  return (
    <SafeAreaView style={styles.safe} edges={['bottom']}>
      {events === null && !error ? (
        <View style={styles.center}>
          <ActivityIndicator color={colors.primary} />
        </View>
      ) : (
        <FlatList
          data={events ?? []}
          keyExtractor={(e) => String(e.id)}
          contentContainerStyle={styles.list}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} colors={[colors.primary]} />}
          ListHeaderComponent={
            <View style={styles.header}>
              <Text style={styles.intro}>
                Eklediğin etkinlikler, kısa bir kontrolden sonra yayına girer. Bir etkinliği
                değiştirirsen tekrar kontrol edilir.
              </Text>
              {error && (
                <Pressable onPress={onRefresh} style={styles.errorBox} accessibilityRole="button">
                  <Text style={styles.errorText}>{error}</Text>
                  <Text style={styles.errorAction}>Tekrar dene</Text>
                </Pressable>
              )}
            </View>
          }
          ListEmptyComponent={
            error ? undefined : (
              <View style={styles.empty}>
                <Text style={styles.emptyTitle}>Henüz etkinliğin yok</Text>
                <Text style={[styles.muted, { textAlign: 'center' }]}>İlk etkinliğini ekle, Muğla’da insanlar keşfetsin.</Text>
              </View>
            )
          }
          renderItem={({ item }) => {
            const status = STATUS[item.status];
            const finished = now > 0 && new Date(item.ends_at ?? item.starts_at).getTime() < now;
            return (
              <Pressable
                onPress={() => router.push({ pathname: '/organizer/[id]', params: { id: String(item.id) } })}
                style={({ pressed }) => [styles.row, pressed && { opacity: 0.7 }]}
                accessibilityRole="button"
                accessibilityHint="Düzenlemek için aç">
                <CardVisual
                  category={item.category}
                  imageUrl={item.image_url}
                  label={item.title}
                  style={styles.thumb}
                  small
                />
                <View style={styles.rowText}>
                  <Text style={styles.title} numberOfLines={2}>
                    {item.title}
                  </Text>
                  <Text style={styles.muted}>
                    {categoryLabel(item.category)} · {formatEventTime(item.starts_at)}
                  </Text>
                  <View style={styles.badges}>
                    <Text style={[styles.badge, { color: status.color, backgroundColor: status.background }]}>
                      {status.label}
                    </Text>
                    {finished && <Text style={[styles.badge, styles.finished]}>Bitti</Text>}
                  </View>
                  {item.status === 'rejected' && item.rejection_reason ? (
                    <Text style={styles.reason}>Sebep: {item.rejection_reason}</Text>
                  ) : null}
                </View>
              </Pressable>
            );
          }}
        />
      )}
      <View style={styles.footer}>
        <PrimaryButton
          title="＋ Yeni etkinlik"
          onPress={() => router.push({ pathname: '/organizer/[id]', params: { id: 'new' } })}
        />
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  list: { padding: 16, gap: 10, flexGrow: 1 },
  header: { gap: 10, marginBottom: 4 },
  intro: { fontSize: 14, lineHeight: 20, color: colors.textMuted },
  empty: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 8, padding: 24 },
  emptyTitle: { fontSize: 18, fontWeight: '600', color: colors.text },
  row: {
    flexDirection: 'row',
    backgroundColor: colors.surface,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: colors.border,
    padding: 12,
    gap: 12,
  },
  thumb: { width: 64, height: 64, borderRadius: 12 },
  rowText: { flex: 1, gap: 4 },
  title: { fontSize: 17, fontWeight: '600', color: colors.text },
  muted: { fontSize: 14, color: colors.textMuted },
  badges: { flexDirection: 'row', gap: 6, flexWrap: 'wrap' },
  badge: {
    fontSize: 13,
    fontWeight: '600',
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 999,
    overflow: 'hidden',
  },
  finished: { color: colors.textMuted, backgroundColor: colors.border },
  reason: { fontSize: 14, color: colors.danger },
  errorBox: { backgroundColor: colors.primarySoft, borderRadius: 12, padding: 12, gap: 4 },
  errorText: { fontSize: 14, color: colors.text },
  errorAction: { fontSize: 14, fontWeight: '600', color: colors.primaryStrong },
  footer: { padding: 16 },
});
