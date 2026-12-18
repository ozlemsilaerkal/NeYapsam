import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  Linking,
  Pressable,
  RefreshControl,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import { CardVisual } from '@/components/CardVisual';
import { FormField } from '@/components/FormField';
import { PrimaryButton } from '@/components/PrimaryButton';
import { colors } from '@/constants/colors';
import { ApiError, approveEvent, fetchAdminEvents, rejectEvent } from '@/lib/api';
import { categoryLabel } from '@/lib/categories';
import { formatEventTime } from '@/lib/format';
import type { OrganizerEvent } from '@/lib/types';

/** Admin: organizatörlerin gönderdiği, onay bekleyen etkinlikler. */
export default function AdminScreen() {
  const [events, setEvents] = useState<OrganizerEvent[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      setEvents(await fetchAdminEvents('pending'));
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Yüklenemedi');
    }
  }, []);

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

  // Karar verilen etkinlik listeden çıkar
  const remove = (id: number) => setEvents((prev) => prev?.filter((e) => e.id !== id) ?? null);

  return (
    <FlatList
      data={events ?? []}
      keyExtractor={(e) => String(e.id)}
      contentContainerStyle={styles.list}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} colors={[colors.primary]} />}
      ListHeaderComponent={
        <View style={styles.header}>
          <PrimaryButton title="📷 Yer fotoğrafları" variant="secondary" onPress={() => router.push('/admin/places')} />
          <Text style={styles.sectionTitle}>Onay bekleyen etkinlikler</Text>
          {error && (
            <Pressable onPress={onRefresh} style={styles.errorBox} accessibilityRole="button">
              <Text style={styles.errorText}>{error}</Text>
              <Text style={styles.errorAction}>Tekrar dene</Text>
            </Pressable>
          )}
          {events === null && !error && <ActivityIndicator color={colors.primary} />}
        </View>
      }
      ListEmptyComponent={
        events !== null ? <Text style={styles.empty}>Bekleyen etkinlik yok 🎉</Text> : undefined
      }
      renderItem={({ item }) => <PendingEvent event={item} onDone={() => remove(item.id)} />}
    />
  );
}

function PendingEvent({ event, onDone }: { event: OrganizerEvent; onDone: () => void }) {
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState<null | 'approve' | 'reject'>(null);
  const [error, setError] = useState<string | null>(null);

  const run = async (kind: 'approve' | 'reject') => {
    setBusy(kind);
    setError(null);
    try {
      if (kind === 'approve') await approveEvent(event.id);
      else await rejectEvent(event.id, reason.trim());
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'İşlem yapılamadı');
      setBusy(null);
    }
  };

  const openMap = () =>
    Linking.openURL(`https://www.google.com/maps/search/?api=1&query=${event.latitude},${event.longitude}`);

  return (
    <View style={styles.card}>
      <CardVisual category={event.category} imageUrl={event.image_url} label={event.title} style={styles.visual} />
      <View style={styles.cardBody}>
        <Text style={styles.muted}>{categoryLabel(event.category)}</Text>
        <Text style={styles.title}>{event.title}</Text>
        <Text style={styles.text}>🗓️ {formatEventTime(event.starts_at)}</Text>
        <Pressable onPress={openMap} accessibilityRole="link" hitSlop={6}>
          <Text style={styles.text}>
            📍 {event.venue_name} <Text style={styles.link}>(haritada gör)</Text>
          </Text>
        </Pressable>
        <Text style={styles.text}>💳 {event.price_tl ? `${event.price_tl} ₺` : 'Ücretsiz'}</Text>
        {event.description ? <Text style={styles.description}>{event.description}</Text> : null}
        {event.source_url ? (
          // Bağlantı organizatörden geliyor: açmadan önce adresi görebilmen için tam haliyle yazıyoruz
          <Pressable onPress={() => Linking.openURL(event.source_url!)} accessibilityRole="link">
            <Text style={styles.link} numberOfLines={2}>
              🔗 {event.source_url}
            </Text>
          </Pressable>
        ) : null}

        {error && <Text style={styles.errorText}>{error}</Text>}

        {rejecting ? (
          <View style={styles.actions}>
            <FormField
              label="Reddetme sebebi (organizatör görecek)"
              value={reason}
              onChangeText={setReason}
              maxLength={500}
              multiline
              placeholder="ör. Tarih ya da mekan bilgisi eksik"
            />
            <PrimaryButton
              title="Reddet"
              variant="danger"
              disabled={reason.trim().length < 3}
              loading={busy === 'reject'}
              onPress={() => run('reject')}
            />
            <PrimaryButton title="Vazgeç" variant="secondary" onPress={() => setRejecting(false)} />
          </View>
        ) : (
          <View style={styles.actionsRow}>
            <View style={styles.flex}>
              <PrimaryButton title="✓ Onayla" loading={busy === 'approve'} onPress={() => run('approve')} />
            </View>
            <View style={styles.flex}>
              <PrimaryButton title="Reddet" variant="danger" onPress={() => setRejecting(true)} disabled={busy !== null} />
            </View>
          </View>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  list: { padding: 16, gap: 14, flexGrow: 1 },
  header: { gap: 14 },
  sectionTitle: { fontSize: 18, fontWeight: '700', color: colors.text, marginTop: 6 },
  empty: { fontSize: 16, color: colors.textMuted, textAlign: 'center', marginTop: 40 },
  card: {
    backgroundColor: colors.surface,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: colors.border,
    overflow: 'hidden',
  },
  visual: { height: 150 },
  cardBody: { padding: 14, gap: 6 },
  muted: { fontSize: 13, color: colors.textMuted },
  title: { fontSize: 19, fontWeight: '700', color: colors.text },
  text: { fontSize: 15, color: colors.text },
  description: { fontSize: 14, lineHeight: 20, color: colors.textMuted },
  link: { fontSize: 14, color: colors.primaryStrong, fontWeight: '600' },
  actions: { gap: 10, marginTop: 8 },
  actionsRow: { flexDirection: 'row', gap: 10, marginTop: 8 },
  flex: { flex: 1 },
  errorBox: { backgroundColor: colors.primarySoft, borderRadius: 12, padding: 12, gap: 4 },
  errorText: { fontSize: 14, color: colors.danger },
  errorAction: { fontSize: 14, fontWeight: '600', color: colors.primaryStrong },
});
