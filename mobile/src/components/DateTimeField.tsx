import DateTimePicker, { DateTimePickerAndroid } from '@react-native-community/datetimepicker';
import { Platform, Pressable, StyleSheet, Text, View } from 'react-native';

import { colors } from '@/constants/colors';

interface Props {
  label: string;
  value: Date | null;
  onChange: (date: Date) => void;
  minimumDate?: Date;
  placeholder?: string;
  error?: string | null;
}

function formatDateTime(date: Date): string {
  return date.toLocaleString('tr-TR', {
    weekday: 'short',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

/**
 * Tarih + saat seçimi, telefonun kendi seçicisiyle.
 * Android'de tek adımda tarih+saat seçici yok: önce takvim, ardından saat açılır.
 */
export function DateTimeField({ label, value, onChange, minimumDate, placeholder = 'Seç', error }: Props) {
  const openAndroid = () => {
    const start = value ?? minimumDate ?? new Date();
    DateTimePickerAndroid.open({
      mode: 'date',
      value: start,
      minimumDate,
      onChange: (event, date) => {
        if (event.type !== 'set' || !date) return; // vazgeçildi
        DateTimePickerAndroid.open({
          mode: 'time',
          is24Hour: true,
          value: start,
          onChange: (timeEvent, time) => {
            if (timeEvent.type !== 'set' || !time) return;
            const combined = new Date(date);
            combined.setHours(time.getHours(), time.getMinutes(), 0, 0);
            onChange(combined);
          },
        });
      },
    });
  };

  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      {Platform.OS === 'ios' ? (
        <DateTimePicker
          mode="datetime"
          display="compact"
          locale="tr-TR"
          value={value ?? minimumDate ?? new Date()}
          minimumDate={minimumDate}
          onChange={(_, date) => date && onChange(date)}
          style={styles.ios}
        />
      ) : (
        <Pressable
          onPress={openAndroid}
          accessibilityRole="button"
          accessibilityLabel={`${label}: ${value ? formatDateTime(value) : placeholder}`}
          style={[styles.box, error ? styles.boxError : null]}>
          <Text style={[styles.value, !value && styles.placeholder]}>
            {value ? `🗓️ ${formatDateTime(value)}` : placeholder}
          </Text>
        </Pressable>
      )}
      {error ? <Text style={styles.error}>{error}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  field: { gap: 6 },
  label: { fontSize: 15, fontWeight: '600', color: colors.text },
  box: {
    backgroundColor: colors.surface,
    borderWidth: 1.5,
    borderColor: colors.border,
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 14,
  },
  boxError: { borderColor: colors.danger },
  value: { fontSize: 16, color: colors.text },
  placeholder: { color: colors.textMuted },
  ios: { alignSelf: 'flex-start' },
  error: { fontSize: 14, color: colors.danger },
});
