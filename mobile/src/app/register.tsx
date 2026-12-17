import { Link } from 'expo-router';
import { useRef, useState } from 'react';
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
  type TextInputInstance,
} from 'react-native';

import { FormField } from '@/components/FormField';
import { PrimaryButton } from '@/components/PrimaryButton';
import { colors } from '@/constants/colors';
import { ApiError } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import type { UserRole } from '@/lib/types';

const ROLES: { value: UserRole; emoji: string; title: string; text: string }[] = [
  {
    value: 'seeker',
    emoji: '🧭',
    title: 'Ne yapacağımı arıyorum',
    text: 'Yakınımdaki yerleri ve etkinlikleri keşfetmek istiyorum.',
  },
  {
    value: 'organizer',
    emoji: '🎤',
    title: 'Etkinlik düzenliyorum',
    text: 'Quiz gecesi, atölye, konser gibi etkinliklerimi paylaşmak istiyorum.',
  },
];

// Sunucudaki kurallarla aynı (backend/app/routers/auth.py); kullanıcı beklemeden hatayı görsün
function validate(values: { name: string; email: string; password: string }) {
  const errors: Record<string, string> = {};
  if (!values.name.trim()) errors.display_name = 'Adını yaz.';
  if (!/^\S+@\S+\.\S+$/.test(values.email.trim())) errors.email = 'Geçerli bir e-posta adresi yaz.';
  if (values.password.length < 8) errors.password = 'Şifre en az 8 karakter olmalı.';
  else if (!/[A-Za-zÇĞİÖŞÜçğıöşü]/.test(values.password) || !/\d/.test(values.password))
    errors.password = 'Şifrede en az bir harf ve bir rakam olmalı.';
  return errors;
}

export default function RegisterScreen() {
  const { signUp } = useAuth();
  const [role, setRole] = useState<UserRole>('seeker');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const emailRef = useRef<TextInputInstance>(null);
  const passwordRef = useRef<TextInputInstance>(null);

  const onSubmit = async () => {
    if (busy) return;
    const found = validate({ name, email, password });
    setErrors(found);
    setFormError(null);
    if (Object.keys(found).length > 0) return;

    setBusy(true);
    try {
      await signUp({ email, password, displayName: name, role });
    } catch (err) {
      if (err instanceof ApiError) {
        setErrors(err.fieldErrors);
        setFormError(Object.keys(err.fieldErrors).length ? null : err.message);
      } else {
        setFormError('Kayıt olunamadı');
      }
      setBusy(false);
    }
  };

  return (
    <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
        <View style={styles.roles} accessibilityRole="radiogroup">
          {ROLES.map((option) => {
            const selected = option.value === role;
            return (
              <Pressable
                key={option.value}
                onPress={() => setRole(option.value)}
                accessibilityRole="radio"
                accessibilityState={{ selected }}
                style={[styles.role, selected && styles.roleSelected]}>
                <Text style={styles.roleEmoji}>{option.emoji}</Text>
                <View style={styles.roleText}>
                  <Text style={styles.roleTitle}>{option.title}</Text>
                  <Text style={styles.roleDescription}>{option.text}</Text>
                </View>
              </Pressable>
            );
          })}
        </View>

        <FormField
          label={role === 'organizer' ? 'Adın ya da topluluğunun adı' : 'Adın'}
          value={name}
          onChangeText={setName}
          error={errors.display_name}
          maxLength={60}
          autoComplete="name"
          textContentType="name"
          returnKeyType="next"
          onSubmitEditing={() => emailRef.current?.focus()}
          submitBehavior="submit"
        />
        <FormField
          ref={emailRef}
          label="E-posta"
          value={email}
          onChangeText={setEmail}
          error={errors.email}
          autoCapitalize="none"
          autoComplete="email"
          keyboardType="email-address"
          textContentType="emailAddress"
          returnKeyType="next"
          onSubmitEditing={() => passwordRef.current?.focus()}
          submitBehavior="submit"
        />
        <FormField
          ref={passwordRef}
          label="Şifre"
          password
          value={password}
          onChangeText={setPassword}
          error={errors.password}
          hint="En az 8 karakter; harf ve rakam içersin."
          maxLength={128}
          autoCapitalize="none"
          autoComplete="new-password"
          textContentType="newPassword"
          returnKeyType="go"
          onSubmitEditing={onSubmit}
        />

        {formError && (
          <Text style={styles.error} accessibilityLiveRegion="polite">
            {formError}
          </Text>
        )}
        <PrimaryButton title="Hesap oluştur" onPress={onSubmit} loading={busy} />
        <Link href="/login" replace style={styles.link}>
          Zaten hesabın var mı? <Text style={styles.linkStrong}>Giriş yap</Text>
        </Link>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  content: { padding: 20, gap: 18 },
  roles: { gap: 10 },
  role: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    padding: 14,
    borderRadius: 14,
    borderWidth: 1.5,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  roleSelected: { borderColor: colors.primary, backgroundColor: colors.primarySoft },
  roleEmoji: { fontSize: 28 },
  roleText: { flex: 1, gap: 2 },
  roleTitle: { fontSize: 16, fontWeight: '700', color: colors.text },
  roleDescription: { fontSize: 14, lineHeight: 19, color: colors.textMuted },
  error: { fontSize: 15, color: colors.danger },
  link: { fontSize: 15, color: colors.textMuted, textAlign: 'center', paddingVertical: 8 },
  linkStrong: { color: colors.primaryStrong, fontWeight: '600' },
});
