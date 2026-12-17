import { router } from 'expo-router';
import { ActivityIndicator, FlatList, Pressable, StyleSheet, Text, View } from 'react-native';

import { CardVisual } from '@/components/CardVisual';
import { colors } from '@/constants/colors';
import { categoryLabel } from '@/lib/categories';
import { formatDistance, formatEventTime } from '@/lib/format';
import { itemKey } from '@/lib/itemCache';
import { useLikes } from '@/lib/likes';

export default function LikedScreen() {
  const { liked, unlike, loading, error, reload } = useLikes();

  if (loading && liked.length === 0) {
    return (
      <View style={styles.empty}>
        <ActivityIndicator color={colors.primary} />
      </View>
    );
  }

  return (
    <FlatList
      data={liked}
      ListHeaderComponent={
        error ? (
          <Pressable onPress={reload} style={styles.errorBox} accessibilityRole="button">
            <Text style={styles.errorText}>{error}</Text>
            <Text style={styles.errorAction}>Tekrar dene</Text>
          </Pressable>
        ) : undefined
      }
      keyExtractor={(entry) => itemKey(entry.item)}
      contentContainerStyle={styles.list}
      ListEmptyComponent={
        <View style={styles.empty}>
          <Text style={styles.emptyTitle}>Henüz beğendiğin bir şey yok</Text>
          <Text style={styles.muted}>Kartları sağa kaydırınca burada birikecekler.</Text>
        </View>
      }
      renderItem={({ item: { item } }) => {
        const key = itemKey(item);
        return (
          <Pressable
            onPress={() => router.push({ pathname: '/detail/[key]', params: { key } })}
            style={({ pressed }) => [styles.row, pressed && { opacity: 0.7 }]}>
            <CardVisual
              category={item.category}
              imageUrl={item.image_url}
              label={item.title}
              style={styles.thumb}
              small
            />
            <View style={styles.rowText}>
              <Text style={styles.category}>{categoryLabel(item.category)}</Text>
              <Text style={styles.title}>{item.title}</Text>
              <Text style={styles.muted}>
                {item.kind === 'event' && item.starts_at
                  ? formatEventTime(item.starts_at)
                  : item.distance_km != null
                    ? `${formatDistance(item.distance_km)} uzaktaydı`
                    : (item.venue_name ?? 'Haritada görmek için dokun')}
              </Text>
            </View>
            <Pressable onPress={() => unlike(key)} hitSlop={12} accessibilityLabel="Beğenilerden çıkar">
              <Text style={styles.remove}>✕</Text>
            </Pressable>
          </Pressable>
        );
      }}
    />
  );
}

const styles = StyleSheet.create({
  list: { padding: 16, gap: 10, flexGrow: 1 },
  empty: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 8, padding: 24 },
  emptyTitle: { fontSize: 18, fontWeight: '600', color: colors.text },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: colors.border,
    padding: 14,
    gap: 12,
  },
  thumb: { width: 60, height: 60, borderRadius: 12 },
  rowText: { flex: 1, gap: 2 },
  category: { fontSize: 13, color: colors.textMuted },
  title: { fontSize: 17, fontWeight: '600', color: colors.text },
  muted: { fontSize: 14, color: colors.textMuted, textAlign: 'left' },
  errorBox: { backgroundColor: colors.primarySoft, borderRadius: 12, padding: 12, gap: 4 },
  errorText: { fontSize: 14, color: colors.text },
  errorAction: { fontSize: 14, fontWeight: '600', color: colors.primaryStrong },
  remove: { fontSize: 20, color: colors.textMuted, paddingHorizontal: 4 },
});
