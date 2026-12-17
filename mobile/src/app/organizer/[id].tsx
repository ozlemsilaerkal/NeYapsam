import { Image } from 'expo-image';
import * as ImagePicker from 'expo-image-picker';
import { router, Stack, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import { CardVisual } from '@/components/CardVisual';
import { DateTimeField } from '@/components/DateTimeField';
import { FormField } from '@/components/FormField';
import { LocationPicker, type Coordinates } from '@/components/LocationPicker';
import { OptionGroup } from '@/components/OptionGroup';
import { PrimaryButton } from '@/components/PrimaryButton';
import { colors } from '@/constants/colors';
import {
  ApiError,
  createMyEvent,
  deleteMyEvent,
  fetchMyEvents,
  updateMyEvent,
  uploadEventImage,
} from '@/lib/api';
import { ENERGY_OPTIONS, EVENT_CATEGORIES } from '@/lib/categories';
import type { Energy, EventCategory, EventInput, OrganizerEvent } from '@/lib/types';

const MAX_IMAGE_BYTES = 5 * 1024 * 1024; // sunucudaki sınırla aynı

const CATEGORY_OPTIONS: { value: EventCategory; label: string }[] = [
  ...EVENT_CATEGORIES.map((c) => ({ value: c.value as EventCategory, label: `${c.emoji} ${c.label}` })),
  { value: 'other', label: '✨ Diğer' },
];

const PLACE_OPTIONS = [
  { value: false, label: '🏠 Kapalı mekan' },
  { value: true, label: '🌤️ Açık hava' },
];

interface FormState {
  title: string;
  description: string;
  category: EventCategory;
  venueName: string;
  location: Coordinates | null;
  startsAt: Date | null;
  endsAt: Date | null;
  price: string; // metin kutusundan geldiği için yazı; boş = ücretsiz
  isOutdoor: boolean;
  energy: Energy;
  sourceUrl: string;
}

const EMPTY: FormState = {
  title: '',
  description: '',
  category: 'quiz_night',
  venueName: '',
  location: null,
  startsAt: null,
  endsAt: null,
  price: '',
  isOutdoor: false,
  energy: 'low',
  sourceUrl: '',
};

function fromEvent(e: OrganizerEvent): FormState {
  return {
    title: e.title,
    description: e.description ?? '',
    category: e.category,
    venueName: e.venue_name,
    location: { latitude: e.latitude, longitude: e.longitude },
    startsAt: new Date(e.starts_at),
    endsAt: e.ends_at ? new Date(e.ends_at) : null,
    price: e.price_tl ? String(e.price_tl) : '',
    isOutdoor: e.is_outdoor,
    energy: e.energy_level,
    sourceUrl: e.source_url ?? '',
  };
}

/** Formu kontrol eder; sorun yoksa sunucuya gidecek veriyi, varsa alan hatalarını döndürür. */
function validate(f: FormState): { input?: EventInput; errors: Record<string, string> } {
  const errors: Record<string, string> = {};
  if (!f.title.trim()) errors.title = 'Etkinliğe bir ad ver.';
  if (!f.venueName.trim()) errors.venue_name = 'Mekanın adını yaz.';
  if (!f.location) errors.location = 'Haritada yeri seç.';
  if (!f.startsAt) errors.starts_at = 'Başlangıç zamanını seç.';
  else if (f.startsAt.getTime() <= Date.now()) errors.starts_at = 'Başlangıç ileride olmalı.';
  if (f.startsAt && f.endsAt && f.endsAt <= f.startsAt) errors.ends_at = 'Bitiş, başlangıçtan sonra olmalı.';
  const price = f.price.trim();
  if (price && !/^\d{1,6}$/.test(price)) errors.price_tl = 'Fiyatı sadece rakamla yaz (ör. 150).';
  const url = f.sourceUrl.trim();
  if (url && !/^https?:\/\/\S+$/i.test(url)) errors.source_url = 'Bağlantı https:// ile başlamalı.';
  if (Object.keys(errors).length > 0 || !f.location || !f.startsAt) return { errors };

  return {
    errors,
    input: {
      title: f.title.trim(),
      description: f.description.trim() || null,
      category: f.category,
      venue_name: f.venueName.trim(),
      latitude: f.location.latitude,
      longitude: f.location.longitude,
      starts_at: f.startsAt.toISOString(), // UTC olarak gider; sunucu UTC saklar
      ends_at: f.endsAt ? f.endsAt.toISOString() : null,
      price_tl: price ? Number(price) : null,
      is_outdoor: f.isOutdoor,
      energy_level: f.energy,
      source_url: url || null,
    },
  };
}

/** Sadece değişen alanlar: değişmeyen kayıt boşuna onaya düşmesin. */
function changedFields(original: OrganizerEvent, input: EventInput): Partial<EventInput> {
  const changes: Partial<EventInput> = {};
  for (const key of Object.keys(input) as (keyof EventInput)[]) {
    const before = original[key];
    const after = input[key];
    const same =
      (key === 'starts_at' || key === 'ends_at') && before && after
        ? new Date(before as string).getTime() === new Date(after as string).getTime()
        : before === after;
    if (!same) (changes as Record<string, unknown>)[key] = after;
  }
  return changes;
}

export default function EventFormScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const isNew = id === 'new';
  const eventId = isNew ? null : Number(id);

  const [original, setOriginal] = useState<OrganizerEvent | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [form, setForm] = useState<FormState>(EMPTY);
  const [picked, setPicked] = useState<ImagePicker.ImagePickerAsset | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState<null | 'save' | 'delete'>(null);

  // Düzenleme: etkinliği sunucudan al (sadece kendi etkinliklerimiz arasından)
  useEffect(() => {
    if (eventId == null) return;
    let cancelled = false;
    fetchMyEvents()
      .then((list) => {
        if (cancelled) return;
        const found = list.find((e) => e.id === eventId);
        if (!found) {
          setLoadError('Etkinlik bulunamadı.');
          return;
        }
        setOriginal(found);
        setForm(fromEvent(found));
      })
      .catch((err) => {
        if (!cancelled) setLoadError(err instanceof ApiError ? err.message : 'Etkinlik yüklenemedi');
      });
    return () => {
      cancelled = true;
    };
  }, [eventId]);

  const set = <K extends keyof FormState>(key: K, value: FormState[K]) =>
    setForm((prev) => ({ ...prev, [key]: value }));

  const pickImage = async () => {
    // Galeri seçicisi: Android 13+ ve iOS'ta izin istemeden sistemin fotoğraf seçicisi açılır;
    // uygulama sadece seçilen fotoğrafı görür, galerinin tamamına erişmez.
    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ['images'],
      allowsEditing: true,
      aspect: [4, 3],
      quality: 0.8,
    });
    if (result.canceled) return;
    const asset = result.assets[0];
    if (asset.fileSize && asset.fileSize > MAX_IMAGE_BYTES) {
      Alert.alert('Fotoğraf çok büyük', 'En fazla 5 MB olabilir. Daha küçük bir fotoğraf seç.');
      return;
    }
    setPicked(asset);
  };

  const onSave = async () => {
    if (busy) return;
    const { input, errors: found } = validate(form);
    setErrors(found);
    setFormError(null);
    if (!input) {
      setFormError('Formda düzeltilmesi gereken alanlar var.');
      return;
    }

    setBusy('save');
    try {
      let saved: OrganizerEvent;
      if (isNew) {
        saved = await createMyEvent(input);
      } else {
        const changes = changedFields(original!, input);
        saved = Object.keys(changes).length ? await updateMyEvent(original!.id, changes) : original!;
      }
      if (picked) {
        try {
          await uploadEventImage(saved.id, picked);
        } catch (err) {
          // Etkinlik kaydedildi; sadece afiş olmadı. Kullanıcı sonra tekrar deneyebilir.
          Alert.alert(
            'Etkinlik kaydedildi, afiş yüklenemedi',
            err instanceof ApiError ? err.message : 'Afişi daha sonra tekrar eklemeyi dene.',
          );
        }
      }
      router.back();
    } catch (err) {
      if (err instanceof ApiError) {
        setErrors(err.fieldErrors);
        setFormError(err.message);
      } else {
        setFormError('Kaydedilemedi');
      }
      setBusy(null);
    }
  };

  const onDelete = () =>
    Alert.alert('Etkinlik silinsin mi?', 'Bu geri alınamaz.', [
      { text: 'Vazgeç', style: 'cancel' },
      {
        text: 'Sil',
        style: 'destructive',
        onPress: async () => {
          setBusy('delete');
          try {
            await deleteMyEvent(original!.id);
            router.back();
          } catch (err) {
            setFormError(err instanceof ApiError ? err.message : 'Silinemedi');
            setBusy(null);
          }
        },
      },
    ]);

  if (loadError) {
    return (
      <View style={styles.center}>
        <Text style={styles.error}>{loadError}</Text>
      </View>
    );
  }
  if (!isNew && !original) {
    return (
      <View style={styles.center}>
        <ActivityIndicator color={colors.primary} />
      </View>
    );
  }

  return (
    <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <Stack.Screen options={{ title: isNew ? 'Yeni etkinlik' : 'Etkinliği düzenle' }} />
      <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
        {original && original.status !== 'pending' && (
          <Text style={styles.notice}>
            Kaydettiğin değişiklikler kontrol edilene kadar etkinlik yayından kalkar.
          </Text>
        )}

        {/* Afiş */}
        <View style={styles.photoBlock}>
          <Text style={styles.label}>Afiş ya da fotoğraf (isteğe bağlı)</Text>
          <Pressable onPress={pickImage} accessibilityRole="button" accessibilityLabel="Afiş seç">
            {picked ? (
              <Image source={{ uri: picked.uri }} style={styles.photo} contentFit="cover" />
            ) : (
              <CardVisual
                category={form.category}
                imageUrl={original?.image_url}
                label={form.title || 'Etkinlik'}
                style={styles.photo}
              />
            )}
            <Text style={styles.photoAction}>
              {picked || original?.image_url ? '🖼️ Fotoğrafı değiştir' : '🖼️ Galeriden fotoğraf seç'}
            </Text>
          </Pressable>
          <Text style={styles.hint}>JPEG, PNG ya da WebP; en fazla 5 MB. Konum bilgisi sunucuda silinir.</Text>
        </View>

        <FormField
          label="Etkinliğin adı"
          value={form.title}
          onChangeText={(v) => set('title', v)}
          error={errors.title}
          maxLength={200}
          placeholder="ör. Perşembe Quiz Gecesi"
        />
        <OptionGroup
          title="Tür"
          options={CATEGORY_OPTIONS}
          value={form.category}
          onChange={(v) => set('category', v)}
        />
        <FormField
          label="Mekan"
          value={form.venueName}
          onChangeText={(v) => set('venueName', v)}
          error={errors.venue_name}
          maxLength={200}
          placeholder="ör. Kahve Durağı"
        />
        <LocationPicker
          value={form.location}
          onChange={(v) => set('location', v)}
          error={errors.location ?? errors.latitude ?? errors.longitude}
        />
        <DateTimeField
          label="Başlangıç"
          value={form.startsAt}
          onChange={(v) => set('startsAt', v)}
          minimumDate={new Date()}
          error={errors.starts_at}
        />
        <DateTimeField
          label="Bitiş (isteğe bağlı)"
          value={form.endsAt}
          onChange={(v) => set('endsAt', v)}
          minimumDate={form.startsAt ?? new Date()}
          placeholder="Belirtme"
          error={errors.ends_at}
        />
        {form.endsAt && (
          <Pressable onPress={() => set('endsAt', null)} accessibilityRole="button" hitSlop={8}>
            <Text style={styles.link}>Bitiş zamanını kaldır</Text>
          </Pressable>
        )}
        <FormField
          label="Giriş ücreti (₺)"
          value={form.price}
          onChangeText={(v) => set('price', v.replace(/[^\d]/g, ''))}
          error={errors.price_tl}
          keyboardType="number-pad"
          maxLength={6}
          placeholder="Boş bırakırsan ücretsiz"
        />
        <OptionGroup title="Nerede?" options={PLACE_OPTIONS} value={form.isOutdoor} onChange={(v) => set('isOutdoor', v)} />
        <OptionGroup title="Enerji" options={ENERGY_OPTIONS} value={form.energy} onChange={(v) => set('energy', v)} />
        <FormField
          label="Açıklama (isteğe bağlı)"
          value={form.description}
          onChangeText={(v) => set('description', v)}
          error={errors.description}
          maxLength={2000}
          multiline
          placeholder="Neler olacak, kimler gelmeli?"
        />
        <FormField
          label="Bağlantı (isteğe bağlı)"
          value={form.sourceUrl}
          onChangeText={(v) => set('sourceUrl', v)}
          error={errors.source_url}
          autoCapitalize="none"
          keyboardType="url"
          maxLength={500}
          hint="ör. etkinliğin Instagram paylaşımı ya da bilet sayfası"
          placeholder="https://"
        />

        {formError && (
          <Text style={styles.error} accessibilityLiveRegion="polite">
            {formError}
          </Text>
        )}
        <PrimaryButton
          title={isNew ? 'Onaya gönder' : 'Kaydet'}
          onPress={onSave}
          loading={busy === 'save'}
          disabled={busy === 'delete'}
        />
        {!isNew && (
          <PrimaryButton
            title="Etkinliği sil"
            variant="danger"
            onPress={onDelete}
            loading={busy === 'delete'}
            disabled={busy === 'save'}
          />
        )}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 },
  content: { padding: 20, gap: 20, paddingBottom: 40 },
  notice: {
    fontSize: 14,
    color: '#7A4B00',
    backgroundColor: '#FFF1D6',
    borderRadius: 12,
    padding: 12,
    overflow: 'hidden',
  },
  photoBlock: { gap: 8 },
  label: { fontSize: 15, fontWeight: '600', color: colors.text },
  photo: { height: 190, borderRadius: 14 },
  photoAction: { fontSize: 15, fontWeight: '600', color: colors.primaryStrong, marginTop: 8 },
  hint: { fontSize: 13, color: colors.textMuted },
  link: { fontSize: 14, fontWeight: '600', color: colors.primaryStrong, marginTop: -10 },
  error: { fontSize: 15, color: colors.danger },
});
