import { Image } from 'expo-image';
import { router } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { PrimaryButton } from '@/components/PrimaryButton';
import { colors } from '@/constants/colors';

/** Giriş yapılmamışken açılan ilk ekran. */
export default function WelcomeScreen() {
  return (
    <SafeAreaView style={styles.safe}>
      <View style={styles.hero}>
        <Image
          source={require('../../assets/images/icon.png')}
          style={styles.logo}
          accessibilityIgnoresInvertColors
          accessible={false}
        />
        <Text style={styles.title} accessibilityRole="header">
          NeYapsam?
        </Text>
        <Text style={styles.subtitle}>
          Havaya, moduna ve bütçene göre yakınındaki yerleri ve etkinlikleri kaydırarak keşfet.
        </Text>
      </View>

      <View style={styles.actions}>
        <PrimaryButton title="Hesap oluştur" onPress={() => router.push('/register')} />
        <PrimaryButton title="Giriş yap" variant="secondary" onPress={() => router.push('/login')} />
        <Text style={styles.note}>Etkinlik düzenliyorsan da buradan kayıt olabilirsin.</Text>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, padding: 24, justifyContent: 'space-between' },
  hero: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 14 },
  logo: { width: 120, height: 120, borderRadius: 28 },
  title: { fontSize: 34, fontWeight: '800', color: colors.text },
  subtitle: { fontSize: 17, lineHeight: 24, color: colors.textMuted, textAlign: 'center', maxWidth: 320 },
  actions: { gap: 12 },
  note: { fontSize: 14, color: colors.textMuted, textAlign: 'center' },
});
