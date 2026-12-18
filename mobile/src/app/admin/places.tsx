import { useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, Alert, FlatList, Pressable, StyleSheet, Text, View } from 'react-native';

import { CardVisual } from '@/components/CardVisual';
import { Chip } from '@/components/Chip';
import { FormField } from '@/components/FormField';
import { colors } from '@/constants/colors';
import { ApiError, fetchAllPlaces, removePlaceImage, uploadPlaceImage } from '@/lib/api';
import { categoryLabel } from '@/lib/categories';
import { pickImage } from '@/lib/pickImage';
import type { ServerPlace } from '@/lib/types';

type PhotoSource = 'own' | 'wikimedia' | 'none';

function photoSource(place: ServerPlace): PhotoSource {
  if (!place.image_url) return 'none';
  return place.image_url.startsWith('/uploads/') ? 'own' : 'wikimedia';
}

const SOURCE_LABEL: Record<PhotoSource, string> = {
  own: '📷 Senin fotoğrafın',
  wikimedia: '🌐 Wikimedia',
  none: 'Fotoğraf yok',
};

// Türkçe harfleri de doğru küçültüp karşılaştırmak için (İ → i, I → ı)
const normalize = (text: string) => text.toLocaleLowerCase('tr-TR');

/** Admin: yerlere kendi çektiğin fotoğrafları yükleme. */
export default function AdminPlacesScreen() {
  const [places, setPlaces] = useState<ServerPlace[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [onlyMissing, setOnlyMissing] = useState(false);
  const [busyId, setBusyId] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchAllPlaces()
      .then((list) => !cancelled && setPlaces(list))
      .catch((err) => !cancelled && setError(err instanceof ApiError ? err.message : 'Yerler yüklenemedi'));
    return () => {
      cancelled = true;
    };
  }, []);

  const visible = useMemo(() => {
    const q = normalize(query.trim());
    return (places ?? []).filter(
      (p) => (!q || normalize(p.name).includes(q)) && (!onlyMissing || photoSource(p) === 'none'),
    );
  }, [places, query, onlyMissing]);

  const replace = (updated: ServerPlace) =>
    setPlaces((prev) => prev?.map((p) => (p.id === updated.id ? updated : p)) ?? null);

  const upload = async (place: ServerPlace) => {
    const asset = await pickImage();
    if (!asset) return;
    setBusyId(place.id);
    try {
      replace(await uploadPlaceImage(place.id, asset));
    } catch (err) {
      Alert.alert('Yüklenemedi', err instanceof ApiError ? err.message : 'Tekrar dene.');
    } finally {
      setBusyId(null);
    }
  };

  const remove = async (place: ServerPlace) => {
    setBusyId(place.id);
    try {
      await removePlaceImage(place.id);
      replace({ ...place, image_url: null, image_attribution: null });
    } catch (err) {
      Alert.alert('Kaldırılamadı', err instanceof ApiError ? err.message : 'Tekrar dene.');
    } finally {
      setBusyId(null);
    }
  };

  const onPress = (place: ServerPlace) => {
    if (photoSource(place) === 'none') {
      void upload(place);
      return;
    }
    Alert.alert(place.name, 'Fotoğrafla ne yapmak istersin?', [
      { text: 'Vazgeç', style: 'cancel' },
      { text: 'Kaldır', style: 'destructive', onPress: () => void remove(place) },
      { text: 'Değiştir', onPress: () => void upload(place) },
    ]);
  };

  if (error) {
    return (
      <View style={styles.center}>
        <Text style={styles.error}>{error}</Text>
      </View>
    );
  }
  if (!places) {
    return (
      <View style={styles.center}>
        <ActivityIndicator color={colors.primary} />
      </View>
    );
  }

  const missing = places.filter((p) => photoSource(p) === 'none').length;

  return (
    <FlatList
      data={visible}
      keyExtractor={(p) => String(p.id)}
      contentContainerStyle={styles.list}
      keyboardShouldPersistTaps="handled"
      ListHeaderComponent={
        <View style={styles.header}>
          <Text style={styles.intro}>
            Bir yere dokun, galeriden kendi çektiğin fotoğrafı seç. Fotoğraftaki konum bilgisi sunucuda silinir.
          </Text>
          <FormField label="Ara" value={query} onChangeText={setQuery} placeholder="Yer adı" autoCorrect={false} />
          <View style={styles.chips}>
            <Chip label={`Hepsi (${places.length})`} selected={!onlyMissing} onPress={() => setOnlyMissing(false)} />
            <Chip label={`Fotoğrafsız (${missing})`} selected={onlyMissing} onPress={() => setOnlyMissing(true)} />
          </View>
        </View>
      }
      ListEmptyComponent={<Text style={styles.empty}>Eşleşen yer yok.</Text>}
      renderItem={({ item }) => {
        const source = photoSource(item);
        const busy = busyId === item.id;
        return (
          <Pressable
            onPress={() => onPress(item)}
            disabled={busyId !== null}
            style={({ pressed }) => [styles.row, pressed && { opacity: 0.7 }]}
            accessibilityRole="button"
            accessibilityHint={source === 'none' ? 'Fotoğraf yükle' : 'Fotoğrafı değiştir ya da kaldır'}>
            <CardVisual category={item.category} imageUrl={item.image_url} label={item.name} style={styles.thumb} small />
            <View style={styles.rowText}>
              <Text style={styles.title} numberOfLines={1}>
                {item.name}
              </Text>
              <Text style={styles.muted}>{categoryLabel(item.category)}</Text>
              <Text style={[styles.muted, source === 'own' && styles.own]}>{SOURCE_LABEL[source]}</Text>
            </View>
            {busy ? <ActivityIndicator color={colors.primary} /> : <Text style={styles.action}>{source === 'none' ? '＋' : '⋯'}</Text>}
          </Pressable>
        );
      }}
    />
  );
}

const styles = StyleSheet.create({
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 },
  list: { padding: 16, gap: 10 },
  header: { gap: 12, marginBottom: 4 },
  intro: { fontSize: 14, lineHeight: 20, color: colors.textMuted },
  chips: { flexDirection: 'row', gap: 8, flexWrap: 'wrap' },
  empty: { fontSize: 15, color: colors.textMuted, textAlign: 'center', marginTop: 24 },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: colors.border,
    padding: 10,
    gap: 12,
  },
  thumb: { width: 60, height: 60, borderRadius: 10 },
  rowText: { flex: 1, gap: 2 },
  title: { fontSize: 16, fontWeight: '600', color: colors.text },
  muted: { fontSize: 13, color: colors.textMuted },
  own: { color: colors.primaryStrong, fontWeight: '600' },
  action: { fontSize: 24, color: colors.primaryStrong, paddingHorizontal: 6 },
  error: { fontSize: 15, color: colors.danger, textAlign: 'center' },
});
