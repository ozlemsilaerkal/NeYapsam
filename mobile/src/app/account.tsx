import { router } from 'expo-router';
import { useState } from 'react';
import { Alert, KeyboardAvoidingView, Platform, ScrollView, StyleSheet, Text, View } from 'react-native';

import { FormField } from '@/components/FormField';
import { PrimaryButton } from '@/components/PrimaryButton';
import { colors } from '@/constants/colors';
import { ApiError } from '@/lib/api';
import { useAuth } from '@/lib/auth';

const ROLE_LABEL = { seeker: '🧭 Keşfetmek için', organizer: '🎤 Etkinlik düzenleyici' } as const;

export default function AccountScreen() {
  const { user, signOut, signOutEverywhere, deleteAccount } = useAuth();
  const [busy, setBusy] = useState<null | 'everywhere' | 'delete'>(null);
  const [deleting, setDeleting] = useState(false); // silme onay formu açık mı?
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);

  if (!user) return null; // çıkış yapılınca bu ekran zaten kapanır

  const run = async (kind: 'everywhere' | 'delete', action: () => Promise<void>) => {
    setBusy(kind);
    setError(null);
    try {
      await action();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'İşlem yapılamadı');
      setBusy(null);
    }
  };

  const confirmDelete = () =>
    Alert.alert(
      'Hesabın silinsin mi?',
      user.role === 'organizer'
        ? 'Hesabın, beğenilerin ve eklediğin tüm etkinlikler kalıcı olarak silinecek. Bu geri alınamaz.'
        : 'Hesabın ve beğenilerin kalıcı olarak silinecek. Bu geri alınamaz.',
      [
        { text: 'Vazgeç', style: 'cancel' },
        { text: 'Sil', style: 'destructive', onPress: () => run('delete', () => deleteAccount(password)) },
      ],
    );

  return (
    <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
        <View style={styles.card}>
          <Text style={styles.name}>{user.display_name}</Text>
          <Text style={styles.muted}>{user.email}</Text>
          <Text style={styles.role}>{ROLE_LABEL[user.role]}</Text>
        </View>

        {user.is_admin && (
          <PrimaryButton title="🛠️ Admin paneli" onPress={() => router.push('/admin')} />
        )}
        {user.role === 'organizer' && (
          <PrimaryButton title="🎤 Etkinliklerim" onPress={() => router.push('/organizer')} />
        )}
        <PrimaryButton title="Tercihlerimi değiştir" variant="secondary" onPress={() => router.push('/onboarding')} />
        <PrimaryButton title="Çıkış yap" variant="secondary" onPress={signOut} />
        <View style={styles.group}>
          <PrimaryButton
            title="Tüm cihazlardan çıkış yap"
            variant="secondary"
            loading={busy === 'everywhere'}
            onPress={() => run('everywhere', signOutEverywhere)}
          />
          <Text style={styles.hint}>Telefonun kaybolursa ya da başka bir yerde açık kaldıysa kullan.</Text>
        </View>

        {error && (
          <Text style={styles.error} accessibilityLiveRegion="polite">
            {error}
          </Text>
        )}

        <View style={styles.danger}>
          {deleting ? (
            <>
              <FormField
                label="Onaylamak için şifreni yaz"
                password
                value={password}
                onChangeText={setPassword}
                autoCapitalize="none"
                autoComplete="current-password"
                textContentType="password"
              />
              <PrimaryButton
                title="Hesabımı kalıcı olarak sil"
                variant="danger"
                disabled={!password}
                loading={busy === 'delete'}
                onPress={confirmDelete}
              />
              <PrimaryButton
                title="Vazgeç"
                variant="secondary"
                onPress={() => {
                  setDeleting(false);
                  setPassword('');
                  setError(null);
                }}
              />
            </>
          ) : (
            <PrimaryButton title="Hesabımı sil" variant="danger" onPress={() => setDeleting(true)} />
          )}
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  content: { padding: 20, gap: 14 },
  card: {
    backgroundColor: colors.surface,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: colors.border,
    padding: 18,
    gap: 4,
    marginBottom: 6,
  },
  name: { fontSize: 22, fontWeight: '700', color: colors.text },
  muted: { fontSize: 15, color: colors.textMuted },
  role: { fontSize: 15, color: colors.text, marginTop: 6 },
  group: { gap: 6 },
  hint: { fontSize: 13, color: colors.textMuted, textAlign: 'center' },
  error: { fontSize: 15, color: colors.danger },
  danger: { gap: 10, marginTop: 18, paddingTop: 18, borderTopWidth: 1, borderTopColor: colors.border },
});
