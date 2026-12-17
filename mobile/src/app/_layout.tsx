import { router, Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { GestureHandlerRootView } from 'react-native-gesture-handler';

import { colors } from '@/constants/colors';
import { AuthProvider, useAuth } from '@/lib/auth';
import { LikesProvider } from '@/lib/likes';
import { PreferencesProvider } from '@/lib/preferences';

// _layout.tsx: tüm ekranları saran çerçeve. Stack = ekranlar üst üste açılır, geri tuşu bir öncekine döner.
export default function RootLayout() {
  return (
    // Kaydırma hareketlerinin çalışması için uygulamanın en dışında olmalı
    <GestureHandlerRootView style={{ flex: 1 }}>
      <AuthProvider>
        <PreferencesProvider>
          <LikesProvider>
            <StatusBar style="dark" />
            <Screens />
          </LikesProvider>
        </PreferencesProvider>
      </AuthProvider>
    </GestureHandlerRootView>
  );
}

function AccountButton() {
  return (
    <Pressable onPress={() => router.push('/account')} hitSlop={12} accessibilityRole="button" accessibilityLabel="Hesabım">
      <Text style={styles.headerIcon}>👤</Text>
    </Pressable>
  );
}

function Screens() {
  const { state } = useAuth();

  // Kayıtlı oturum okunurken kısa bir bekleme (giriş ekranı bir an görünüp kaybolmasın)
  if (state.status === 'loading') {
    return (
      <View style={styles.center}>
        <ActivityIndicator color={colors.primary} />
      </View>
    );
  }

  const signedIn = state.status === 'signedIn';

  return (
    <Stack
      screenOptions={{
        headerStyle: { backgroundColor: colors.background },
        headerShadowVisible: false,
        headerTintColor: colors.text,
        contentStyle: { backgroundColor: colors.background },
      }}>
      {/* index herkese açık: duruma göre doğru ekrana yönlendirir */}
      <Stack.Screen name="index" options={{ headerShown: false }} />

      {/* Protected: guard false ise bu ekranlara hiçbir yoldan gidilemez (adresle bile).
          Oturum kapanınca açık olan korumalı ekranlar kapanır ve index'e dönülür. */}
      <Stack.Protected guard={!signedIn}>
        <Stack.Screen name="welcome" options={{ headerShown: false }} />
        <Stack.Screen name="login" options={{ title: 'Giriş yap' }} />
        <Stack.Screen name="register" options={{ title: 'Hesap oluştur' }} />
      </Stack.Protected>

      <Stack.Protected guard={signedIn}>
        <Stack.Screen name="onboarding" options={{ title: 'Neleri seversin?' }} />
        <Stack.Screen name="mood" options={{ title: 'Bugün nasılsın?', headerRight: AccountButton }} />
        <Stack.Screen name="recommendations" options={{ title: 'Ne yapsam?' }} />
        <Stack.Screen name="detail/[key]" options={{ title: '' }} />
        <Stack.Screen name="liked" options={{ title: 'Beğendiklerin' }} />
        <Stack.Screen name="account" options={{ title: 'Hesabım' }} />
      </Stack.Protected>
    </Stack>
  );
}

const styles = StyleSheet.create({
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.background },
  headerIcon: { fontSize: 22 },
});
