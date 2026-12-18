import type {
  Category,
  EventInput,
  Mood,
  EventStatus,
  OrganizerEvent,
  ServerPlace,
  RecommendationResponse,
  ServerLikedItem,
  User,
  UserRole,
} from './types';

// EXPO_PUBLIC_ ile başlayan ortam değişkenleri derleme sırasında koda gömülür (mobile/.env).
// Telefon "localhost" ile bilgisayarına ulaşamaz; bilgisayarın ağdaki IP adresi gerekir.
export const API_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000';

const TIMEOUT_MS = 10_000;

export class ApiError extends Error {
  /** HTTP durum kodu; sunucuya hiç ulaşılamadıysa 0 */
  status: number;
  /** Form alanına özel hata mesajları (sunucunun 422 yanıtından): { email: "..." } */
  fieldErrors: Record<string, string>;

  constructor(message: string, status = 0, fieldErrors: Record<string, string> = {}) {
    super(message);
    this.status = status;
    this.fieldErrors = fieldErrors;
  }
}

// ---------- Oturum (token) ----------
// Token'ı AuthProvider yönetir; burada sadece isteklere eklemek için tutuyoruz.
let authToken: string | null = null;
let onUnauthorized: (() => void) | null = null;

export function setAuthToken(token: string | null) {
  authToken = token;
}

/** Sunucu "oturumun geçersiz" (401) derse çağrılacak fonksiyon: kullanıcıyı çıkış yaptırır. */
export function setUnauthorizedHandler(handler: (() => void) | null) {
  onUnauthorized = handler;
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  params?: Record<string, string>;
  body?: unknown;
  /** false: token gönderme (giriş/kayıt gibi) */
  auth?: boolean;
  /** Dosya yüklemede FormData gönderilir (JSON değil) */
  form?: FormData;
  timeoutMs?: number;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', params, body, auth = true, form, timeoutMs = TIMEOUT_MS } = options;
  const query = params ? `?${new URLSearchParams(params).toString()}` : '';
  const headers: Record<string, string> = { Accept: 'application/json' };
  // FormData'da Content-Type'ı fetch kendisi koyar (içindeki "boundary" ile birlikte)
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const sentToken = auth ? authToken : null;
  if (sentToken) headers.Authorization = `Bearer ${sentToken}`;

  // fetch'in kendi zaman aşımı yok; AbortController ile 10 sn sonra isteği iptal ediyoruz
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}${query}`, {
      method,
      headers,
      body: form ?? (body !== undefined ? JSON.stringify(body) : undefined),
      signal: controller.signal,
    });
  } catch {
    throw new ApiError(
      `Sunucuya ulaşılamadı (${API_URL}). Backend açık mı, telefon ve bilgisayar aynı Wi-Fi'da mı?`,
    );
  } finally {
    clearTimeout(timer);
  }

  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);

  if (!response.ok) {
    // Token'la gittik ve reddedildiyse oturum bitmiş demektir
    if (response.status === 401 && sentToken && onUnauthorized) onUnauthorized();
    const fieldErrors: Record<string, string> = {};
    for (const e of data?.errors ?? []) {
      if (e?.field && !fieldErrors[e.field]) fieldErrors[e.field] = e.message;
    }
    const message =
      typeof data?.detail === 'string' ? data.detail : `Sunucu hatası (${response.status})`;
    throw new ApiError(message, response.status, fieldErrors);
  }
  return data as T;
}

// ---------- Öneriler ----------

export function fetchRecommendations(args: {
  lat: number;
  lon: number;
  mood: Mood;
  likes: Category[];
}): Promise<RecommendationResponse> {
  return request<RecommendationResponse>('/recommendations', {
    params: {
      lat: String(args.lat),
      lon: String(args.lon),
      energy: args.mood.energy,
      budget: args.mood.budget,
      group: String(args.mood.group),
      likes: args.likes.join(','),
    },
  });
}

// ---------- Hesap ----------

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export function login(email: string, password: string) {
  return request<TokenResponse>('/auth/login', {
    method: 'POST',
    body: { email, password },
    auth: false,
  });
}

export function register(args: {
  email: string;
  password: string;
  display_name: string;
  role: UserRole;
}) {
  return request<TokenResponse>('/auth/register', { method: 'POST', body: args, auth: false });
}

export const fetchMe = () => request<User>('/auth/me');
export const logoutAllDevices = () => request<void>('/auth/logout-all', { method: 'POST' });
export const deleteAccount = (password: string) =>
  request<void>('/auth/me', { method: 'DELETE', body: { password } });

// ---------- Beğeniler ----------

export const fetchLikes = () => request<ServerLikedItem[]>('/me/likes');
export const putLike = (kind: 'place' | 'event', id: number) =>
  request<void>(`/me/likes/${kind}/${id}`, { method: 'PUT' });
export const deleteLike = (kind: 'place' | 'event', id: number) =>
  request<void>(`/me/likes/${kind}/${id}`, { method: 'DELETE' });

// ---------- Organizatör ----------

export const fetchMyEvents = () => request<OrganizerEvent[]>('/organizer/events');
export const createMyEvent = (input: EventInput) =>
  request<OrganizerEvent>('/organizer/events', { method: 'POST', body: input });
export const updateMyEvent = (id: number, changes: Partial<EventInput>) =>
  request<OrganizerEvent>(`/organizer/events/${id}`, { method: 'PATCH', body: changes });
export const deleteMyEvent = (id: number) =>
  request<void>(`/organizer/events/${id}`, { method: 'DELETE' });

/** Afiş yükler. uri: telefondaki dosyanın adresi (galeriden seçilen). */
export function uploadEventImage(id: number, image: PickedImage) {
  return uploadImage<OrganizerEvent>(`/organizer/events/${id}/image`, image);
}

export interface PickedImage {
  uri: string; // telefondaki dosyanın adresi (galeriden seçilen)
  mimeType?: string | null;
}

function uploadImage<T>(path: string, image: PickedImage): Promise<T> {
  const form = new FormData();
  const type = image.mimeType ?? 'image/jpeg';
  const ext = type === 'image/png' ? 'png' : type === 'image/webp' ? 'webp' : 'jpg';
  // React Native'de dosya, FormData'ya { uri, name, type } nesnesi olarak eklenir
  form.append('file', { uri: image.uri, name: `foto.${ext}`, type } as unknown as Blob);
  return request<T>(path, {
    method: 'POST',
    form,
    timeoutMs: 60_000, // mobil veride büyük resim yüklemek uzun sürebilir
  });
}

// ---------- Admin (sadece is_admin hesaplar; sunucu ayrıca kontrol eder) ----------

export const fetchAdminEvents = (status: EventStatus = 'pending') =>
  request<OrganizerEvent[]>('/admin/events', { params: { status } });
export const approveEvent = (id: number) =>
  request<OrganizerEvent>(`/admin/events/${id}/approve`, { method: 'POST' });
export const rejectEvent = (id: number, reason: string) =>
  request<OrganizerEvent>(`/admin/events/${id}/reject`, { method: 'POST', body: { reason } });

/** Tüm yerler (sunucu sayfa başına en fazla 200 verir; hepsi gelene kadar sayfa sayfa ister) */
export async function fetchAllPlaces(): Promise<ServerPlace[]> {
  const all: ServerPlace[] = [];
  for (let offset = 0; ; offset += 200) {
    const page = await request<ServerPlace[]>('/places', { params: { limit: '200', offset: String(offset) } });
    all.push(...page);
    if (page.length < 200) return all;
  }
}
export const uploadPlaceImage = (id: number, image: PickedImage) =>
  uploadImage<ServerPlace>(`/admin/places/${id}/image`, image);
export const removePlaceImage = (id: number) =>
  request<void>(`/admin/places/${id}/image`, { method: 'DELETE' });
