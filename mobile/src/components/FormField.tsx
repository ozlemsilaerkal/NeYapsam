import { useState, type Ref } from 'react';
import { Pressable, StyleSheet, Text, TextInput, View, type TextInputInstance, type TextInputProps } from 'react-native';

import { colors } from '@/constants/colors';

interface Props extends Omit<TextInputProps, 'style'> {
  label: string;
  error?: string | null;
  hint?: string;
  /** Şifre alanı: yazılanı gizler, "Göster" düğmesi ekler */
  password?: boolean;
  ref?: Ref<TextInputInstance>;
}

/** Etiketli metin kutusu; altında hata ya da ipucu gösterir. */
export function FormField({ label, error, hint, password = false, ref, ...inputProps }: Props) {
  const [visible, setVisible] = useState(false);
  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      <View style={[styles.box, error ? styles.boxError : null]}>
        <TextInput
          {...inputProps}
          ref={ref}
          style={styles.input}
          placeholderTextColor={colors.textMuted}
          secureTextEntry={password && !visible}
          autoCorrect={password ? false : inputProps.autoCorrect}
          accessibilityLabel={label}
          accessibilityHint={error ?? hint}
        />
        {password && (
          <Pressable
            onPress={() => setVisible((v) => !v)}
            hitSlop={10}
            accessibilityRole="button"
            accessibilityLabel={visible ? 'Şifreyi gizle' : 'Şifreyi göster'}>
            <Text style={styles.toggle}>{visible ? 'Gizle' : 'Göster'}</Text>
          </Pressable>
        )}
      </View>
      {error ? (
        <Text style={styles.error}>{error}</Text>
      ) : hint ? (
        <Text style={styles.hint}>{hint}</Text>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  field: { gap: 6 },
  label: { fontSize: 15, fontWeight: '600', color: colors.text },
  box: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.surface,
    borderWidth: 1.5,
    borderColor: colors.border,
    borderRadius: 12,
    paddingHorizontal: 14,
    gap: 8,
  },
  boxError: { borderColor: colors.danger },
  input: { flex: 1, fontSize: 16, paddingVertical: 14, color: colors.text },
  toggle: { fontSize: 14, fontWeight: '600', color: colors.primaryStrong },
  error: { fontSize: 14, color: colors.danger },
  hint: { fontSize: 13, color: colors.textMuted },
});
