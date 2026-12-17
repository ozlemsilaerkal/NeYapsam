import { Image } from 'expo-image';
import { useState } from 'react';
import { StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';

import { CATEGORY_GRADIENTS, categoryOption } from '@/lib/categories';
import { resolveImageUrl } from '@/lib/images';
import type { Category } from '@/lib/types';

interface Props {
  category: Category;
  imageUrl: string | null | undefined;
  style?: StyleProp<ViewStyle>;
  /** Ekran okuyucu için kısa açıklama (ör. yerin adı) */
  label: string;
  /** Küçük önizleme (liste satırı): simge küçülür, süs daireleri çizilmez */
  small?: boolean;
}

/**
 * Kartın üstündeki görsel: fotoğraf varsa fotoğraf, yoksa (ya da yüklenemezse)
 * kategoriye özel renk geçişi ve büyük bir simge.
 */
export function CardVisual({ category, imageUrl, style, label, small = false }: Props) {
  const [failed, setFailed] = useState(false);
  const source = failed ? null : resolveImageUrl(imageUrl);
  const [from, to] = CATEGORY_GRADIENTS[category] ?? CATEGORY_GRADIENTS.other;
  const { emoji } = categoryOption(category);

  return (
    // Renk geçişi her zaman arkada: fotoğraf yüklenirken de boş gri kutu görünmesin
    <View
      style={[styles.box, { backgroundImage: `linear-gradient(160deg, ${from}, ${to})` }, style]}
      accessible
      accessibilityRole="image"
      accessibilityLabel={source ? `${label} fotoğrafı` : label}>
      {source ? (
        <Image
          source={{ uri: source }}
          style={StyleSheet.absoluteFill}
          contentFit="cover"
          transition={200}
          cachePolicy="memory-disk" // bir kez indirilen fotoğraf tekrar indirilmez
          recyclingKey={source}
          onError={() => setFailed(true)}
        />
      ) : (
        <>
          {/* Arka planda yumuşak daireler: düz renkten daha canlı görünsün */}
          {!small && <View style={[styles.circle, styles.circleBig]} />}
          {!small && <View style={[styles.circle, styles.circleSmall]} />}
          <Text style={small ? styles.emojiSmall : styles.emoji} accessible={false}>
            {emoji}
          </Text>
        </>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  box: { overflow: 'hidden', alignItems: 'center', justifyContent: 'center' },
  circle: { position: 'absolute', borderRadius: 999, backgroundColor: 'rgba(255,255,255,0.18)' },
  circleBig: { width: 220, height: 220, top: -70, right: -60 },
  circleSmall: { width: 120, height: 120, bottom: -40, left: -30 },
  emoji: { fontSize: 72 },
  emojiSmall: { fontSize: 28 },
});
