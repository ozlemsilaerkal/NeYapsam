import * as ImagePicker from 'expo-image-picker';
import { Alert } from 'react-native';

const MAX_IMAGE_BYTES = 5 * 1024 * 1024; // sunucudaki sınırla aynı

/**
 * Galeriden tek fotoğraf seçtirir; vazgeçilirse ya da fotoğraf çok büyükse null döner.
 * Android 13+ ve iOS'ta izin istemeden sistemin fotoğraf seçicisi açılır:
 * uygulama sadece seçilen fotoğrafı görür, galerinin tamamına erişmez.
 */
export async function pickImage(): Promise<ImagePicker.ImagePickerAsset | null> {
  const result = await ImagePicker.launchImageLibraryAsync({
    mediaTypes: ['images'],
    allowsEditing: true,
    aspect: [4, 3],
    quality: 0.8,
  });
  if (result.canceled) return null;
  const asset = result.assets[0];
  if (asset.fileSize && asset.fileSize > MAX_IMAGE_BYTES) {
    Alert.alert('Fotoğraf çok büyük', 'En fazla 5 MB olabilir. Daha küçük bir fotoğraf seç.');
    return null;
  }
  return asset;
}
