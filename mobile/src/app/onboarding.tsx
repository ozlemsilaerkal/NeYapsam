import { router } from 'expo-router';
import { useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Chip } from '@/components/Chip';
import { PrimaryButton } from '@/components/PrimaryButton';
import { colors } from '@/constants/colors';
import { EVENT_CATEGORIES, PLACE_CATEGORIES, type CategoryOption } from '@/lib/categories';
import { usePreferences } from '@/lib/preferences';
import type { Category } from '@/lib/types';

const MIN_SELECTION = 2;

export default function Onboarding() {
  const { likes, setLikes } = usePreferences();
  // Seçimler önce ekranın kendi state'inde tutulur, "Devam"a basınca kaydedilir
  const [selected, setSelected] = useState<Category[]>(likes);

  const toggle = (value: Category) =>
    setSelected((prev) =>
      prev.includes(value) ? prev.filter((v) => v !== value) : [...prev, value],
    );

  const onContinue = () => {
    setLikes(selected);
    // replace: geri tuşuyla onboarding'e dönülmesin
    router.replace('/mood');
  };

  const remaining = MIN_SELECTION - selected.length;

  return (
    <SafeAreaView style={styles.safe} edges={['bottom']}>
      <ScrollView contentContainerStyle={styles.content}>
        <Text style={styles.intro}>
          Sevdiğin şeyleri seç, sana uygun yerleri ve etkinlikleri öne çıkaralım. Sonra
          istediğin zaman değiştirebilirsin.
        </Text>
        <Section title="Yerler" options={PLACE_CATEGORIES} selected={selected} onToggle={toggle} />
        <Section title="Etkinlikler" options={EVENT_CATEGORIES} selected={selected} onToggle={toggle} />
      </ScrollView>
      <View style={styles.footer}>
        <PrimaryButton
          title={remaining > 0 ? `En az ${remaining} tane daha seç` : 'Devam'}
          onPress={onContinue}
          disabled={remaining > 0}
        />
      </View>
    </SafeAreaView>
  );
}

function Section(props: {
  title: string;
  options: CategoryOption[];
  selected: Category[];
  onToggle: (value: Category) => void;
}) {
  return (
    <View style={styles.section}>
      <Text style={styles.sectionTitle}>{props.title}</Text>
      <View style={styles.chips}>
        {props.options.map((option) => (
          <Chip
            key={option.value}
            label={`${option.emoji} ${option.label}`}
            selected={props.selected.includes(option.value)}
            onPress={() => props.onToggle(option.value)}
          />
        ))}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  content: { padding: 20, gap: 28 },
  intro: { fontSize: 16, lineHeight: 22, color: colors.textMuted },
  section: { gap: 12 },
  sectionTitle: { fontSize: 18, fontWeight: '600', color: colors.text },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
  footer: { padding: 20, paddingTop: 8 },
});
