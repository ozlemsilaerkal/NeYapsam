import { StyleSheet, Text, View } from 'react-native';

import { colors } from '@/constants/colors';
import { categoryLabel } from '@/lib/categories';
import { formatDistance, formatEventTime, formatPrice } from '@/lib/format';
import type { RecommendationItem } from '@/lib/types';

import { CardVisual } from './CardVisual';

/** Kartın içeriği (sadece görünüm; kaydırma mantığı SwipeCard'da). */
export function CardContent({ item }: { item: RecommendationItem }) {
  return (
    <View style={styles.container}>
      <View style={styles.visualWrap}>
        <CardVisual
          category={item.category}
          imageUrl={item.image_url}
          label={item.title}
          style={styles.visual}
        />
        {/* Fotoğraf ne renk olursa olsun okunsun diye beyaz rozetler */}
        <View style={styles.badges} pointerEvents="none">
          <Text style={styles.badge}>{categoryLabel(item.category)}</Text>
          {item.kind === 'event' && <Text style={[styles.badge, styles.eventBadge]}>Etkinlik</Text>}
        </View>
      </View>

      <View style={styles.body}>
        <Text style={styles.title} numberOfLines={2}>
          {item.title}
        </Text>

        {item.kind === 'event' && item.starts_at && (
          <Text style={styles.event} numberOfLines={1}>
            🗓️ {formatEventTime(item.starts_at)} · {item.venue_name}
          </Text>
        )}

        {item.description ? (
          <Text style={styles.description} numberOfLines={2}>
            {item.description}
          </Text>
        ) : null}

        <View style={styles.spacer} />

        {item.reason ? (
          <View style={styles.reasonBox}>
            <Text style={styles.reasonLabel}>Neden bu?</Text>
            <Text style={styles.reason} numberOfLines={3}>
              {item.reason}
            </Text>
          </View>
        ) : null}

        <View style={styles.meta}>
          {item.distance_km != null && (
            <Text style={styles.metaText}>📍 {formatDistance(item.distance_km)}</Text>
          )}
          <Text style={styles.metaText}>{item.is_outdoor ? '🌤️ Açık hava' : '🏠 Kapalı mekan'}</Text>
          <Text style={styles.metaText}>{formatPrice(item)}</Text>
        </View>
      </View>
    </View>
  );
}

const CARD_RADIUS = 23; // kart çerçevesinin iç yarıçapı (24 - kenarlık)

const styles = StyleSheet.create({
  container: { flex: 1 },
  visualWrap: { flex: 0.42, minHeight: 140 },
  visual: { flex: 1, borderTopLeftRadius: CARD_RADIUS, borderTopRightRadius: CARD_RADIUS },
  badges: {
    position: 'absolute',
    left: 14,
    right: 14,
    bottom: 12,
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  badge: {
    fontSize: 13,
    fontWeight: '600',
    color: colors.text,
    backgroundColor: 'rgba(255,255,255,0.94)',
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 999,
    overflow: 'hidden',
  },
  eventBadge: { color: colors.primaryStrong },
  body: { flex: 0.58, padding: 20, gap: 10 },
  title: { fontSize: 26, fontWeight: '700', color: colors.text },
  event: { fontSize: 16, color: colors.text },
  description: { fontSize: 15, lineHeight: 21, color: colors.textMuted },
  spacer: { flex: 1 },
  reasonBox: { backgroundColor: colors.primarySoft, borderRadius: 14, padding: 12, gap: 4 },
  reasonLabel: { fontSize: 12, fontWeight: '700', color: colors.primaryStrong, textTransform: 'uppercase' },
  reason: { fontSize: 16, color: colors.text },
  meta: { flexDirection: 'row', justifyContent: 'space-between', gap: 8 },
  metaText: { fontSize: 14, color: colors.textMuted },
});
