import { API_URL } from './api';

/**
 * Sunucudaki görsel adresini telefonun yükleyebileceği tam adrese çevirir.
 * - "/uploads/events/abc.jpg" → organizatörün yüklediği afiş, bizim sunucumuzda
 * - "https://..."             → Wikimedia Commons gibi dış kaynak
 * Başka her şey (http://, javascript:, file:// ...) reddedilir: null döner, kategori görseli gösterilir.
 */
export function resolveImageUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  if (url.startsWith('/uploads/') && !url.includes('..')) return `${API_URL}${url}`;
  if (url.startsWith('https://')) return url;
  return null;
}
