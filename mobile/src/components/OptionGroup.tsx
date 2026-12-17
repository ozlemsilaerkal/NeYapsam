import { StyleSheet, Text, View } from 'react-native';

import { colors } from '@/constants/colors';

import { Chip } from './Chip';

interface Props<T> {
  title: string;
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
}

/** Başlık + tek seçimli etiket grubu. <T> "generic": aynı bileşen Energy, Budget, boolean... her tiple çalışır. */
export function OptionGroup<T>({ title, options, value, onChange }: Props<T>) {
  return (
    <View style={styles.group}>
      <Text style={styles.title}>{title}</Text>
      <View style={styles.row}>
        {options.map((option) => (
          <Chip
            key={String(option.value)}
            label={option.label}
            selected={option.value === value}
            onPress={() => onChange(option.value)}
          />
        ))}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  group: { gap: 12 },
  title: { fontSize: 18, fontWeight: '600', color: colors.text },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
});
