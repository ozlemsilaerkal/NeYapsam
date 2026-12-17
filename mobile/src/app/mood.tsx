import { Link, router } from 'expo-router';
import { useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { OptionGroup } from '@/components/OptionGroup';
import { PrimaryButton } from '@/components/PrimaryButton';
import { colors } from '@/constants/colors';
import { BUDGET_OPTIONS, ENERGY_OPTIONS, GROUP_OPTIONS } from '@/lib/categories';
import { usePreferences } from '@/lib/preferences';
import type { Mood } from '@/lib/types';

export default function MoodScreen() {
  const { mood: savedMood, setMood } = usePreferences();
  // Son seçilen mod hatırlanır; kullanıcı her seferinde baştan seçmek zorunda kalmaz
  const [mood, setLocalMood] = useState<Mood>(savedMood);

  const update = <K extends keyof Mood>(key: K, value: Mood[K]) =>
    setLocalMood((prev) => ({ ...prev, [key]: value }));

  const onShow = () => {
    setMood(mood);
    router.push('/recommendations');
  };

  return (
    <SafeAreaView style={styles.safe} edges={['bottom']}>
      <ScrollView contentContainerStyle={styles.content}>
        <OptionGroup
          title="Enerjin ne durumda?"
          options={ENERGY_OPTIONS}
          value={mood.energy}
          onChange={(v) => update('energy', v)}
        />
        <OptionGroup
          title="Bütçen?"
          options={BUDGET_OPTIONS}
          value={mood.budget}
          onChange={(v) => update('budget', v)}
        />
        <OptionGroup
          title="Kiminle?"
          options={GROUP_OPTIONS}
          value={mood.group}
          onChange={(v) => update('group', v)}
        />
        <Link href="/onboarding" style={styles.link}>
          Sevdiğim kategorileri değiştir
        </Link>
      </ScrollView>
      <View style={styles.footer}>
        <PrimaryButton title="Ne yapsam? 🔍" onPress={onShow} />
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  content: { padding: 20, gap: 28 },
  link: { color: colors.primaryStrong, fontSize: 15, textDecorationLine: 'underline' },
  footer: { padding: 20, paddingTop: 8 },
});
