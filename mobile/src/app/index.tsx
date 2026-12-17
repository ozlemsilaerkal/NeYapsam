import { Redirect } from 'expo-router';
import { ActivityIndicator, StyleSheet, View } from 'react-native';

import { colors } from '@/constants/colors';
import { useAuth } from '@/lib/auth';
import { usePreferences } from '@/lib/preferences';

/**
 * Giriş noktası:
 * - giriş yapılmamışsa karşılama ekranına,
 * - daha önce kategori seçildiyse mod ekranına, seçilmediyse onboarding'e yönlendirir.
 */
export default function Index() {
  const { state } = useAuth();
  const { loaded, likes } = usePreferences();

  if (state.status === 'signedOut') return <Redirect href="/welcome" />;

  if (!loaded) {
    return (
      <View style={styles.center}>
        <ActivityIndicator color={colors.primary} />
      </View>
    );
  }
  return <Redirect href={likes.length > 0 ? '/mood' : '/onboarding'} />;
}

const styles = StyleSheet.create({
  center: { flex: 1, alignItems: 'center', justifyContent: 'center' },
});
