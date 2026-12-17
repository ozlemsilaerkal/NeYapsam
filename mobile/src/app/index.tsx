import { Redirect } from 'expo-router';
import { ActivityIndicator, StyleSheet, View } from 'react-native';

import { colors } from '@/constants/colors';
import { usePreferences } from '@/lib/preferences';

/** Giriş noktası: daha önce kategori seçildiyse mod ekranına, seçilmediyse onboarding'e yönlendirir. */
export default function Index() {
  const { loaded, likes } = usePreferences();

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
