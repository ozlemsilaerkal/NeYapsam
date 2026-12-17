import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { GestureHandlerRootView } from 'react-native-gesture-handler';

import { colors } from '@/constants/colors';
import { LikesProvider } from '@/lib/likes';
import { PreferencesProvider } from '@/lib/preferences';

// _layout.tsx: tüm ekranları saran çerçeve. Stack = ekranlar üst üste açılır, geri tuşu bir öncekine döner.
export default function RootLayout() {
  return (
    // Kaydırma hareketlerinin çalışması için uygulamanın en dışında olmalı
    <GestureHandlerRootView style={{ flex: 1 }}>
      <PreferencesProvider>
        <LikesProvider>
          <StatusBar style="dark" />
          <Stack
            screenOptions={{
              headerStyle: { backgroundColor: colors.background },
              headerShadowVisible: false,
              headerTintColor: colors.text,
              contentStyle: { backgroundColor: colors.background },
            }}>
            <Stack.Screen name="index" options={{ headerShown: false }} />
            <Stack.Screen name="onboarding" options={{ title: 'Neleri seversin?' }} />
            <Stack.Screen name="mood" options={{ title: 'Bugün nasılsın?' }} />
            <Stack.Screen name="recommendations" options={{ title: 'Ne yapsam?' }} />
            <Stack.Screen name="detail/[key]" options={{ title: '' }} />
            <Stack.Screen name="liked" options={{ title: 'Beğendiklerin' }} />
          </Stack>
        </LikesProvider>
      </PreferencesProvider>
    </GestureHandlerRootView>
  );
}
