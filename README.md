# NeYapsam

**Bulunduğun yere, havaya ve o anki moduna göre "bugün ne yapsam?" sorusuna öneri veren mobil uygulama.**

Kafeler, doğa yürüyüşleri, tarihi yerler, seyir noktaları ve quiz night gibi etkinlikler kaydırılabilir kartlar olarak gelir. Sağa kaydırırsan beğenirsin, sola kaydırırsan geçersin. Her kartta önerinin nedeni yazar, örneğin *"Doğayı seviyorsun ve bugün hava güneşli ☀️"*. Başlangıç şehri Muğla.

<!--
EKRAN GÖRÜNTÜLERİ ve DEMO GIF
Dosyaları docs/ klasörüne koyduktan sonra bu yorumu kaldır:

<p align="center">
  <img src="docs/demo.gif" width="260" alt="Kart destesi demo">
  <img src="docs/onboarding.png" width="260" alt="Onboarding">
  <img src="docs/detail.png" width="260" alt="Detay ekranı">
</p>
-->

## Özellikler

- **Kişiye özel öneriler:** Sevdiğin kategoriler, enerjin, bütçen ve yalnız ya da arkadaşlarla olman, konum ve hava durumuyla birlikte tek bir skorda birleşir.
- **"Neden bu?" açıklaması:** Skora en çok katkı veren iki etkenden kural tabanlı olarak kısa bir cümle üretilir. Bunun için LLM kullanılmaz.
- **Havaya duyarlı:**
  - Yağmurda açık hava mekanları geri düşer, kapalı mekanlar öne çıkar.
  - Gün batımına 2 saatten az kaldıysa seyir noktaları bonus alır.
  - Etkinliklerde, etkinliğin başlayacağı saatteki hava tahmini kullanılır.
- **Kart destesi:** Akıcı kaydırma animasyonu. Butonlarla da kullanılabilir.
- **Detay ekranı:** Harita, mesafe, fiyat, anlık hava, gün batımına canlı geri sayım ve Google Maps yol tarifi.
- **Hesaplar:** E-posta ve şifreyle kayıt. İki tür kullanıcı var: keşfetmek isteyenler ve etkinlik düzenleyenler. Beğeniler hesapta saklanır, telefon değişse de kaybolmaz.
- **Organizatör etkinlikleri:** Organizatörler etkinlik ve afiş ekler; admin onaylayınca yayına girer.
- **Güvenlik:**
  - Şifreler Argon2id ile özetlenir. Giriş anahtarı (JWT) telefonda şifreli depoda (SecureStore) tutulur.
  - Giriş denemeleri sınırlıdır. "Tüm cihazlardan çıkış" yapılabilir.
  - Yüklenen resimler yeniden kodlanır ve konum bilgisi (EXIF) silinir.
- **Admin API'si:** Etkinlikleri ve küratörlü yerleri eklemek, güncellemek, silmek ve organizatör etkinliklerini onaylamak için gizli anahtarla korunan uç noktalar.

## Mimari

```mermaid
flowchart LR
    subgraph Phone["📱 Mobil uygulama (Expo, React Native, TypeScript)"]
        UI["Giriş · Onboarding · Mod seçimi<br/>Kart destesi · Detay · Beğenilenler"]
        Store[("AsyncStorage: tercihler<br/>SecureStore: oturum")]
        GPS["expo-location"]
    end

    subgraph Server["🐍 Backend (FastAPI, SQLModel)"]
        Rec["GET /recommendations"]
        Score["Skor modülü<br/>scoring.py"]
        Weather["Hava servisi<br/>15 dk önbellek"]
        Admin["/places · /events · /admin<br/>X-Admin-Key"]
        Auth["/auth · /me/likes · /organizer<br/>JWT"]
        DB[("SQLite")]
        Scripts["İçe aktarma betikleri<br/>seed_curated · import_osm · fetch_photos"]
    end

    OpenMeteo["Open-Meteo<br/>hava, gün batımı"]
    Overpass["OpenStreetMap<br/>Overpass API"]

    GPS --> UI
    UI <--> Store
    UI -- "konum + mod + zevkler" --> Rec
    Rec --> Score
    Rec --> Weather
    Rec --> DB
    Weather --> OpenMeteo
    Admin --> DB
    UI -- "giriş, beğeniler" --> Auth
    Auth --> DB
    Scripts --> DB
    Scripts --> Overpass
```

Bir öneri isteği şöyle işler:
1. Telefon konumu, modu ve sevilen kategorileri `GET /recommendations` uç noktasına gönderir.
2. Backend, veritabanından kaba bir kare alan (bounding box) içindeki yerleri ve önümüzdeki 7 gün içinde başlayan etkinlikleri çeker.
3. Her adayın kesin mesafesi Haversine formülüyle hesaplanır.
4. Hava durumu Open-Meteo'dan alınır (15 dakikalık önbellekle).
5. Her aday skorlanır ve en yüksek skordan başlayarak sıralı olarak döndürülür.
6. Hava servisi kapalı olsa bile öneriler gelir. Bu durumda sadece hava bileşeni devre dışı kalır.

## Skor formülü

```
skor = zevk uyumu + hava bonusu/cezası + mod uyumu − λ · mesafe(km)
```

| Bileşen | Kural | Puan |
|---|---|---|
| Zevk | Kategori, onboarding'de seçilenler arasında | +2,0 |
| Hava | Güneşli ve gündüz, mekan açık havada | +1,0 |
| | Yağmur, kar veya fırtına, mekan açık havada | −2,5 |
| | Kötü hava, mekan kapalı | +0,5 |
| | Hava karanlık, mekan açık havada | −1,0 |
| Gün batımı | Seyir noktası ve gün batımına ≤ 2 saat var | +1,5 |
| Enerji | Mekanın enerji seviyesi seninkiyle aynı | +1,0 |
| | Tam ters (düşük ↔ yüksek) | −1,0 |
| Bütçe | Bütçe içinde | +0,5 |
| | Bütçeyi aşan her fiyat basamağı için | −1,0 |
| Yalnız / grup | Kategori duruma uygun (ör. quiz gecesi + arkadaşlarla) | +0,5 |
| Mesafe | λ = 0,1 | −0,1 / km |

Bütün ağırlıklar [`backend/app/recommendation/scoring.py`](backend/app/recommendation/scoring.py) dosyasının başında, tek bir yerde durur. Skor modülü veritabanına ya da internete dokunmayan saf fonksiyonlardan oluşur, bu yüzden birim testleri kolayca yazılır.

**Örnek:** Doğa seven, enerjisi yüksek, bütçesi sıfır ve yalnız bir kullanıcı için, güneşli bir günde 25,8 km uzaktaki Yılanlı Dağı:

| zevk | hava | enerji | bütçe | yalnız | mesafe | **toplam** |
|---|---|---|---|---|---|---|
| +2,0 | +1,0 | +1,0 | +0,5 | +0,5 | −2,58 | **2,42** |

En büyük iki olumlu katkı zevk ve hava olduğu için kartta şu metin yazar: *"Doğayı seviyorsun ve bugün hava güneşli ☀️"*. API yanıtındaki `score_breakdown` alanında her kartın bileşenleri ayrı ayrı görünür.

## Teknolojiler

| Katman | Kullanılanlar |
|---|---|
| Backend | Python, FastAPI, SQLModel (SQLAlchemy + Pydantic), SQLite, httpx, pytest |
| Mobil | Expo SDK 58, React Native, TypeScript, expo-router, Reanimated, Gesture Handler, react-native-maps, expo-location, AsyncStorage |
| Veri | OpenStreetMap (Overpass API), Open-Meteo |

## Kurulum ve çalıştırma

Gereksinimler: Python 3.12+, Node.js (LTS sürümü) ve Android telefonda [Expo Go](https://expo.dev/go).

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

copy .env.example .env               # ADMIN_KEY ve JWT_SECRET değerlerini doldur
python -m scripts.seed_curated       # küratörlü Muğla yerleri
python -m scripts.import_osm         # OpenStreetMap'ten kafe, park, müze...
python -m scripts.fetch_photos       # Wikimedia Commons'tan yer fotoğrafları

uvicorn app.main:app --reload --host 0.0.0.0
```

- API belgeleri: http://127.0.0.1:8000/docs
- Telefondan admin olarak çalışmak için önce uygulamadan kayıt ol, sonra hesabına yetki ver: `python -m scripts.make_admin <e-posta>`. Uygulamada tekrar giriş yapınca 🛠️ admin paneli görünür: etkinlik onayı ve yerlere kendi fotoğrafını yükleme. Bu yetki API'den verilemez.
- Admin işlemleri için sağ üstteki **Authorize** butonuna `ADMIN_KEY` değerini gir.
- [`backend/requests.http`](backend/requests.http) dosyasında, VS Code REST Client eklentisiyle gönderilebilecek hazır istekler var.

Testleri çalıştırmak için:

```powershell
cd backend
pytest
```

Testler geçici bir veritabanı ve sahte hava durumuyla çalışır, internet bağlantısı gerektirmez.

### Mobil

```powershell
cd mobile
npm install
copy .env.example .env               # EXPO_PUBLIC_API_URL = bilgisayarının ağdaki IP adresi
npx expo start
```

Terminalde çıkan QR kodu telefondaki Expo Go uygulamasıyla okut. Telefonla bilgisayar aynı Wi-Fi ağında olmalı. Telefon `localhost` adresiyle bilgisayara ulaşamaz, bu yüzden IP adresini PowerShell'de `ipconfig` komutuyla öğrenebilirsin.

## API

| Yöntem | Yol | Açıklama |
|---|---|---|
| GET | `/recommendations?lat&lon&energy&budget&group&likes` | Skorlanmış, sıralı öneriler ve "neden bu?" metni |
| GET | `/weather?lat&lon` | Anlık hava, 24 saatlik tahmin, gün doğumu ve gün batımı |
| GET | `/places`, `/places/{id}` | Yerler (kategori filtresi, sayfalama) |
| GET | `/events`, `/events/{id}` | Bitmemiş etkinlikler |
| POST / PATCH / DELETE | `/places`, `/events` | Ekle, güncelle, sil. `X-Admin-Key` gerekir |
| POST | `/auth/register`, `/auth/login` | Kayıt ve giriş; JWT döner |
| GET / DELETE | `/auth/me` | Hesap bilgisi / hesabı sil (şifre onayıyla) |
| POST | `/auth/logout-all` | Tüm cihazlardaki oturumları kapat |
| GET / PUT / DELETE | `/me/likes`, `/me/likes/{place\|event}/{id}` | Beğeniler |
| GET / POST / PATCH / DELETE | `/organizer/events` | Organizatörün kendi etkinlikleri (onaya düşer) |
| POST | `/organizer/events/{id}/image` | Afiş yükle (JPEG/PNG/WEBP, en fazla 5 MB) |
| GET / POST | `/admin/events`, `/admin/events/{id}/approve\|reject` | Onay bekleyen etkinlikler. `X-Admin-Key` ya da admin hesabı gerekir |
| POST / DELETE | `/admin/places/{id}/image` | Yere kendi fotoğrafını yükle / kaldır (admin) |
| GET | `/health` | Sunucu ayakta mı? |

## Proje yapısı

```
backend/
  app/
    main.py               FastAPI uygulaması, hata biçimi
    models.py             Tablolar ve Create/Update/Public şemaları
    routers/              places, events, weather, recommendations, auth, likes, organizer, admin
    services/weather.py   Open-Meteo istemcisi ve önbellek
    recommendation/       scoring.py (skor formülü), geo.py (Haversine)
    security.py           X-Admin-Key kontrolü
  scripts/                seed_curated.py, import_osm.py, fetch_photos.py
  tests/                  pytest testleri
mobile/
  src/app/                Ekranlar (expo-router: her dosya bir ekran)
  src/components/         SwipeCard, CardContent, Chip...
  src/lib/                API istemcisi, oturum, konum, tercihler, beğeniler
tools/
  make_icons.py           Uygulama ikonlarını koddan üretir (Pillow)
```

## Tasarım kararları

- **Sosyal medyadan veri çekilmez (scraping yok).** Bu, platformların kullanım şartlarına aykırı. Etkinlikleri admin ya da kayıtlı organizatörler ekler; organizatör etkinlikleri admin onayından sonra yayına girer.
- **Fotoğraflar sadece Wikimedia Commons'tan.** Oradaki her dosya özgür lisanslı; yazar ve lisans bilgisi kaydedilip uygulamada gösterilir. Fotoğrafı olmayan yerlerde kategori görseli kullanılır.
- **Zamanlar UTC olarak saklanır.** SQLite saat dilimi tutamadığı için bütün zamanlar UTC'ye çevrilip saklanır. Saat dilimi belirtilmeden gelen girişler Türkiye saati (UTC+3) kabul edilir.
- **OSM kayıtları `(osm_type, osm_id)` çiftiyle tanınır.** OpenStreetMap'te node, way ve relation numaraları birbirinden bağımsızdır, yani aynı numara farklı türlerde farklı yerleri gösterebilir. İçe aktarma betiği tekrar çalıştırılabilir ve elle girilen küratörlü kayıtların üzerine yazmaz.
- **Koordinatlar uydurulmaz.** Küratörlü yerlerin koordinatları OpenStreetMap'ten doğrulanır. Doğrulanamayan bir yer (ör. Mobolla Antik Kenti) koordinatı girilene kadar atlanır.

## Yol haritası (2. sürüm)

- Kullanıcı ve organizatör hesapları (JWT)
- Kaydırmalardan öğrenen öneri: beğenide `w ← w + η·x`, geçişte `w ← w − η·x`
- Organizatörün yapıştırdığı ilan metninden LLM ile tarih, saat, mekan ve ücret çıkarma
- Grup modu, istatistik ekranı, "Sürpriz beni" butonu

## Veri kaynakları ve lisanslar

- Yer verileri © [OpenStreetMap katkıcıları](https://www.openstreetmap.org/copyright), ODbL lisansıyla.
- Hava durumu verileri: [Open-Meteo.com](https://open-meteo.com/), CC BY 4.0 lisansıyla.

## Lisans

Kod [MIT lisansı](LICENSE) ile paylaşılmıştır © 2026 Özlem Sıla Erkal. Yukarıdaki veri kaynaklarının kendi lisansları geçerlidir.
