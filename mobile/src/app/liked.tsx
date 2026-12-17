import { router } from 'expo-router';
import { FlatList, Pressable, StyleSheet, Text, View } from 'react-native';

import { colors } from '@/constants/colors';
import { categoryLabel } from '@/lib/categories';
import { formatDistance, formatEventTime } from '@/lib/format';
import { itemKey } from '@/lib/itemCache';
import { useLikes } from '@/lib/likes';

export default function LikedScreen() {
  const { liked, unlike } = useLikes();

  return (
    <FlatList
      data={liked}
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
            <View style={styles.rowText}>
              <Text style={styles.category}>{categoryLabel(item.category)}</Text>
              <Text style={styles.title}>{item.title}</Text>
              <Text style={styles.muted}>
                {item.kind === 'event' && item.starts_at
                  ? formatEventTime(item.starts_at)
                  : `${formatDistance(item.distance_km)} uzaktaydı`}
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
  rowText: { flex: 1, gap: 2 },
  category: { fontSize: 13, color: colors.textMuted },
  title: { fontSize: 17, fontWeight: '600', color: colors.text },
  muted: { fontSize: 14, color: colors.textMuted, textAlign: 'left' },
  remove: { fontSize: 20, color: colors.textMuted, paddingHorizontal: 4 },
});
