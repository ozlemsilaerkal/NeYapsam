import { StyleSheet, Text, View } from 'react-native';
import MapView, { Marker, type MapPressEvent } from 'react-native-maps';

import { colors } from '@/constants/colors';

export interface Coordinates {
  latitude: number;
  longitude: number;
}

// Konum seçilmemişse harita Muğla merkezinde açılır
const MUGLA = { latitude: 37.2153, longitude: 28.3636 };

interface Props {
  value: Coordinates | null;
  onChange: (coords: Coordinates) => void;
  error?: string | null;
}

/** Haritaya dokunarak (ya da iğneyi sürükleyerek) etkinliğin yerini seçme. */
export function LocationPicker({ value, onChange, error }: Props) {
  const center = value ?? MUGLA;
  const onPress = (e: MapPressEvent) => onChange(e.nativeEvent.coordinate);

  return (
    <View style={styles.field}>
      <Text style={styles.label}>Etkinliğin yeri</Text>
      <Text style={styles.hint}>
        {value ? 'İğneyi sürükleyerek ya da haritaya dokunarak değiştirebilirsin.' : 'Haritada etkinliğin yapılacağı yere dokun.'}
      </Text>
      <View style={[styles.mapBox, error ? styles.mapError : null]}>
        <MapView
          style={styles.map}
          initialRegion={{ ...center, latitudeDelta: 0.03, longitudeDelta: 0.03 }}
          onPress={onPress}
          showsUserLocation
          toolbarEnabled={false}>
          {value && (
            <Marker
              coordinate={value}
              draggable
              onDragEnd={(e) => onChange(e.nativeEvent.coordinate)}
              pinColor={colors.primary}
            />
          )}
        </MapView>
      </View>
      {error ? <Text style={styles.error}>{error}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  field: { gap: 6 },
  label: { fontSize: 15, fontWeight: '600', color: colors.text },
  hint: { fontSize: 13, color: colors.textMuted },
  mapBox: { borderRadius: 14, overflow: 'hidden', borderWidth: 1.5, borderColor: colors.border },
  mapError: { borderColor: colors.danger },
  map: { height: 240 },
  error: { fontSize: 14, color: colors.danger },
});
