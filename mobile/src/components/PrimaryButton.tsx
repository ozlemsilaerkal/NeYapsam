import { ActivityIndicator, Pressable, StyleSheet, Text } from 'react-native';

import { colors } from '@/constants/colors';

interface Props {
  title: string;
  onPress: () => void;
  disabled?: boolean;
  /** İstek sürerken dönen simge gösterir ve tekrar basılmasını engeller */
  loading?: boolean;
  variant?: 'primary' | 'secondary' | 'danger';
}

export function PrimaryButton({ title, onPress, disabled = false, loading = false, variant = 'primary' }: Props) {
  const inactive = disabled || loading;
  const textColor = variant === 'primary' ? colors.primaryText : variant === 'danger' ? colors.danger : colors.primaryStrong;
  return (
    <Pressable
      onPress={onPress}
      disabled={inactive}
      accessibilityRole="button"
      accessibilityState={{ disabled: inactive, busy: loading }}
      style={({ pressed }) => [
        styles.button,
        variant !== 'primary' && styles.outlined,
        variant === 'danger' && { borderColor: colors.danger },
        disabled && styles.disabled,
        pressed && !inactive && styles.pressed,
      ]}>
      {loading ? (
        <ActivityIndicator color={textColor} />
      ) : (
        <Text style={[styles.title, { color: textColor }]}>{title}</Text>
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  button: {
    backgroundColor: colors.primary,
    paddingVertical: 16,
    borderRadius: 14,
    alignItems: 'center',
    minHeight: 54,
    justifyContent: 'center',
  },
  outlined: {
    backgroundColor: colors.surface,
    borderWidth: 1.5,
    borderColor: colors.primary,
  },
  disabled: { opacity: 0.4 },
  pressed: { opacity: 0.85 },
  title: { fontSize: 17, fontWeight: '600' },
});
