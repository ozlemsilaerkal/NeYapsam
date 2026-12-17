import { StyleSheet, Text, View } from 'react-native';

import { colors } from '@/constants/colors';
import { categoryLabel } from '@/lib/categories';
import { formatDistance, formatEventTime, formatPrice } from '@/lib/format';
import type { RecommendationItem } from '@/lib/types';

/** Kartın içeriği (sadece görünüm; kaydırma mantığı SwipeCard'da). */
export function CardContent({ item }: { item: RecommendationItem }) {
  return (
    <View style={styles.container}>
      <View style={styles.top}>
        <Text style={styles.category}>{categoryLabel(item.category)}</Text>
        {item.kind === 'event' && <Text style={styles.badge}>Etkinlik</Text>}
      </View>

      <Text style={styles.title} numberOfLines={3}>
        {item.title}
      </Text>

      {item.kind === 'event' && item.starts_at && (
        <Text style={styles.event}>
          🗓️ {formatEventTime(item.starts_at)} · {item.venue_name}
        </Text>
      )}

      {item.description ? (
        <Text style={styles.description} numberOfLines={4}>
          {item.description}
        </Text>
      ) : null}

      <View style={styles.spacer} />

      <View style={styles.reasonBox}>
        <Text style={styles.reasonLabel}>Neden bu?</Text>
        <Text style={styles.reason}>{item.reason}</Text>
      </View>

      <View style={styles.meta}>
        {item.distance_km != null && (
          <Text style={styles.metaText}>📍 {formatDistance(item.distance_km)}</Text>
        )}
        <Text style={styles.metaText}>{item.is_outdoor ? '🌤️ Açık hava' : '🏠 Kapalı mekan'}</Text>
        <Text style={styles.metaText}>{formatPrice(item)}</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 24, gap: 12 },
  top: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  category: { fontSize: 15, color: colors.textMuted },
  badge: {
    fontSize: 12,
    fontWeight: '600',
    color: colors.primaryStrong,
    backgroundColor: colors.primarySoft,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 999,
    overflow: 'hidden',
  },
  title: { fontSize: 28, fontWeight: '700', color: colors.text },
  event: { fontSize: 16, color: colors.text },
  description: { fontSize: 15, lineHeight: 21, color: colors.textMuted },
  spacer: { flex: 1 },
  reasonBox: { backgroundColor: colors.primarySoft, borderRadius: 14, padding: 14, gap: 4 },
  reasonLabel: { fontSize: 12, fontWeight: '700', color: colors.primaryStrong, textTransform: 'uppercase' },
  reason: { fontSize: 17, color: colors.text },
  meta: { flexDirection: 'row', justifyContent: 'space-between' },
  metaText: { fontSize: 14, color: colors.textMuted },
});
