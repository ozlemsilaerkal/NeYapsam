import { useImperativeHandle, type Ref } from 'react';
import { Pressable, StyleSheet, Text, useWindowDimensions } from 'react-native';
import { GestureDetector, usePanGesture } from 'react-native-gesture-handler';
import Animated, {
  Extrapolation,
  interpolate,
  useAnimatedStyle,
  useSharedValue,
  withSpring,
  withTiming,
} from 'react-native-reanimated';
import { scheduleOnRN } from 'react-native-worklets';

import { colors } from '@/constants/colors';
import type { RecommendationItem } from '@/lib/types';

import { CardContent } from './CardContent';

export type SwipeDirection = 'left' | 'right';

export interface SwipeCardHandle {
  /** Butonla kaydırmak için (erişilebilirlik: herkes parmakla kaydıramayabilir) */
  swipe: (direction: SwipeDirection) => void;
}

interface Props {
  ref?: Ref<SwipeCardHandle>;
  item: RecommendationItem;
  onSwiped: (direction: SwipeDirection) => void;
  onPress: () => void;
}

const SWIPE_VELOCITY = 800; // px/sn: bundan hızlı fırlatılırsa mesafe kısa olsa da sayılır

/**
 * Sağa = beğen, sola = geç.
 *
 * Animasyon "shared value"larla telefonun UI thread'inde çalışır; JavaScript meşgul olsa bile
 * kart parmağı takılmadan takip eder. Parmak kalkınca karar verilir ve sonuç
 * scheduleOnRN ile normal React tarafına (onSwiped) bildirilir.
 */
export function SwipeCard({ ref, item, onSwiped, onPress }: Props) {
  const { width } = useWindowDimensions();
  const threshold = width * 0.3; // ekran genişliğinin %30'u kadar kaydırınca karar
  const translateX = useSharedValue(0);
  const translateY = useSharedValue(0);

  const flyAway = (direction: SwipeDirection) => {
    'worklet';
    const target = (direction === 'right' ? 1 : -1) * width * 1.5;
    translateX.set(
      withTiming(target, { duration: 250 }, (finished) => {
        if (finished) scheduleOnRN(onSwiped, direction);
      }),
    );
  };

  useImperativeHandle(ref, () => ({ swipe: (direction) => flyAway(direction) }));

  const pan = usePanGesture({
    // Sadece yatayda 10 px'ten fazla hareket edince başla; böylece kısa dokunuşlar kartı açar
    activeOffsetX: [-10, 10],
    onUpdate: (event) => {
      'worklet';
      translateX.set(event.translationX);
      translateY.set(event.translationY * 0.3);
    },
    onDeactivate: (event) => {
      'worklet';
      const passed =
        Math.abs(event.translationX) > threshold || Math.abs(event.velocityX) > SWIPE_VELOCITY;
      if (passed && !event.canceled) {
        flyAway(event.translationX > 0 ? 'right' : 'left');
      } else {
        // Yeterince kaydırılmadı: yaylanarak ortaya geri dön
        translateX.set(withSpring(0));
        translateY.set(withSpring(0));
      }
    },
  });

  const cardStyle = useAnimatedStyle(() => ({
    transform: [
      { translateX: translateX.get() },
      { translateY: translateY.get() },
      // Kaydırdıkça hafifçe dönsün (en fazla 12 derece)
      {
        rotate: `${interpolate(translateX.get(), [-width, 0, width], [-12, 0, 12], Extrapolation.CLAMP)}deg`,
      },
    ],
  }));

  // Kaydırma yönüne göre "BEĞEN" / "GEÇ" etiketleri belirginleşir
  const likeStyle = useAnimatedStyle(() => ({
    opacity: interpolate(translateX.get(), [0, threshold], [0, 1], Extrapolation.CLAMP),
  }));
  const nopeStyle = useAnimatedStyle(() => ({
    opacity: interpolate(translateX.get(), [-threshold, 0], [1, 0], Extrapolation.CLAMP),
  }));

  return (
    <GestureDetector gesture={pan}>
      <Animated.View style={[styles.card, cardStyle]}>
        <Pressable style={styles.fill} onPress={onPress} accessibilityHint="Detayları aç">
          <CardContent item={item} />
        </Pressable>
        <Animated.View style={[styles.stamp, styles.likeStamp, likeStyle]} pointerEvents="none">
          <Text style={[styles.stampText, { color: colors.primary }]}>BEĞEN</Text>
        </Animated.View>
        <Animated.View style={[styles.stamp, styles.nopeStamp, nopeStyle]} pointerEvents="none">
          <Text style={[styles.stampText, { color: colors.nope }]}>GEÇ</Text>
        </Animated.View>
      </Animated.View>
    </GestureDetector>
  );
}

const styles = StyleSheet.create({
  card: {
    ...StyleSheet.absoluteFill,
    backgroundColor: colors.surface,
    borderRadius: 24,
    borderWidth: 1,
    borderColor: colors.border,
    shadowColor: '#000',
    shadowOpacity: 0.08,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 4 },
    elevation: 4,
  },
  fill: { flex: 1 },
  stamp: {
    position: 'absolute',
    top: 28,
    borderWidth: 3,
    borderRadius: 10,
    backgroundColor: 'rgba(255,255,255,0.92)', // fotoğrafın üstünde de okunsun
    paddingHorizontal: 12,
    paddingVertical: 4,
  },
  likeStamp: { left: 24, borderColor: colors.primary, transform: [{ rotate: '-12deg' }] },
  nopeStamp: { right: 24, borderColor: colors.nope, transform: [{ rotate: '12deg' }] },
  stampText: { fontSize: 24, fontWeight: '800', letterSpacing: 2 },
});
