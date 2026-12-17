"""Veritabanındaki yerlere Wikimedia Commons'tan fotoğraf bulur.

Çalıştırma (backend klasöründe, sanal ortam aktifken):
    python -m scripts.fetch_photos            # sadece fotoğrafı olmayan yerler
    python -m scripts.fetch_photos --refresh  # Wikimedia'dan gelenleri de yenile
    python -m scripts.fetch_photos --dry-run  # veritabanına yazmadan ne bulunduğunu göster

Nasıl çalışır?
1. OSM API'den yerlerin etiketleri okunur (toplu istekle, Overpass'a gerek yok).
2. Etiketlerden bir Commons dosyası bulunur:
   - wikimedia_commons=File:...   (doğrudan dosya)
   - wikidata=Q...                (Wikidata'daki "görsel" (P18) özelliği)
   - image=https://commons.wikimedia.org/wiki/File:...  (sadece Commons bağlantıları)
   Dosya yoksa yerin Commons kategorisindeki (wikimedia_commons=Category:... ya da
   Wikidata P373) ilk fotoğraf kullanılır.
3. Commons API'den 800 px'lik küçük boyut adresi, yazar ve lisans alınır.

NEDEN SADECE COMMONS? Commons'taki her dosya özgür lisanslıdır ve yazar/lisans bilgisi
makine tarafından okunabilir. Lisans gereği bu bilgiyi uygulamada gösteriyoruz
(image_attribution). Başka sitelerdeki görsellerin lisansını bilemeyiz, onları kullanmıyoruz.
Elle girilmiş (Wikimedia dışı) fotoğraflara asla dokunulmaz.
"""

import argparse
import html
import re
import time
from urllib.parse import unquote

import httpx
from sqlmodel import Session, select

from app.database import create_db_and_tables, engine
from app.models import Place

HEADERS = {"User-Agent": "NeYapsam/0.1 (egitim projesi)"}
OSM_API = "https://api.openstreetmap.org/api/0.6"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
THUMB_WIDTH = 800
BATCH = 50  # Wikimedia API'leri tek istekte en fazla 50 başlık kabul eder
# Wikimedia görselleri bu iki sunucudan gelir
WIKIMEDIA_PREFIX = ("https://upload.wikimedia.org/", "https://thumb.wikimedia.org/")

COMMONS_LINK = re.compile(r"^https?://commons\.(?:m\.)?wikimedia\.org/wiki/(File:[^?#]+)", re.IGNORECASE)
WIKIDATA_ID = re.compile(r"^Q\d+$")


def chunks(items: list, size: int):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def get_json(url: str, params: dict) -> dict:
    """Ufak hatalarda (ağ, 429, 5xx) birkaç kez bekleyip tekrar dener."""
    for attempt in range(3):
        try:
            response = httpx.get(url, params=params, headers=HEADERS, timeout=30)
            if response.status_code == 200:
                return response.json()
            error = f"HTTP {response.status_code}"
        except httpx.HTTPError as err:
            error = str(err)
        print(f"  {url} -> {error}, tekrar deneniyor...")
        time.sleep(2 ** (attempt + 1))
    raise SystemExit(f"{url} adresine ulaşılamadı. Biraz sonra tekrar dene.")


# ---------- Etiketlerden Commons dosya adı çıkarma (saf fonksiyonlar, test edilebilir) ----------

def normalize_file_title(value: str) -> str | None:
    """'File:Foo bar.jpg', 'Foo_bar.jpg' gibi yazımları 'File:Foo bar.jpg' biçimine getirir."""
    value = unquote(value).strip().replace("_", " ")
    if ";" in value:  # bazı etiketlerde birden fazla değer olur, ilkini al
        value = value.split(";")[0].strip()
    if value.lower().startswith("category:"):
        return None  # kategori bir dosya değil
    if value.lower().startswith("file:"):
        value = value[5:].strip()
    if not value or "." not in value:
        return None
    return f"File:{value}"


def normalize_category_title(value: str) -> str | None:
    value = unquote(value).strip().replace("_", " ").split(";")[0].strip()
    if value.lower().startswith("category:"):
        value = value[9:].strip()
    return f"Category:{value}" if value else None


def commons_category_from_tags(tags: dict) -> str | None:
    commons = tags.get("wikimedia_commons", "")
    return normalize_category_title(commons) if commons.lower().startswith("category:") else None


def commons_file_from_tags(tags: dict) -> str | None:
    """Önce doğrudan Commons dosyası; yoksa Commons'a giden bir image bağlantısı."""
    if commons := tags.get("wikimedia_commons"):
        if title := normalize_file_title(commons):
            return title
    if (image := tags.get("image")) and (match := COMMONS_LINK.match(image.strip())):
        return normalize_file_title(match.group(1))
    return None


def clean_html(value: str | None) -> str:
    """Commons yazar bilgisi HTML olarak gelir: etiketleri at, &amp; gibi kodları çöz."""
    if not value:
        return ""
    text = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def build_attribution(extmetadata: dict) -> str:
    """Örn: 'Fotoğraf: Ali Veli · CC BY-SA 4.0 · Wikimedia Commons'"""
    artist = clean_html(extmetadata.get("Artist", {}).get("value")) or "Bilinmeyen yazar"
    license_name = clean_html(extmetadata.get("LicenseShortName", {}).get("value")) or "Özgür lisans"
    artist = artist[:150]
    return f"Fotoğraf: {artist} · {license_name} · Wikimedia Commons"[:300]


# ---------- Ağ istekleri ----------

def fetch_osm_tags(places: list[Place]) -> dict[tuple[str, int], dict]:
    """OSM API'nin çoklu okuma uç noktaları: /nodes?nodes=1,2,3 vb."""
    by_type: dict[str, list[int]] = {}
    for place in places:
        by_type.setdefault(place.osm_type.value, []).append(place.osm_id)

    tags: dict[tuple[str, int], dict] = {}
    for osm_type, ids in by_type.items():
        for part in chunks(ids, 100):
            data = get_json(f"{OSM_API}/{osm_type}s.json", {f"{osm_type}s": ",".join(map(str, part))})
            for element in data.get("elements", []):
                tags[(element["type"], element["id"])] = element.get("tags", {})
    return tags


def first_claim(entity: dict, prop: str) -> str | None:
    for claim in entity.get("claims", {}).get(prop, []):
        value = claim.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(value, str):
            return value
    return None


def fetch_wikidata(qids: list[str]) -> dict[str, tuple[str | None, str | None]]:
    """Wikidata öğesi -> (P18 görsel dosyası, P373 Commons kategorisi)."""
    result: dict[str, tuple[str | None, str | None]] = {}
    for part in chunks(qids, BATCH):
        data = get_json(WIKIDATA_API, {
            "action": "wbgetentities", "ids": "|".join(part), "props": "claims", "format": "json",
        })
        for qid, entity in data.get("entities", {}).items():
            image, category = first_claim(entity, "P18"), first_claim(entity, "P373")
            result[qid] = (
                normalize_file_title(image) if image else None,
                normalize_category_title(category) if category else None,
            )
    return result


def first_photo_in_category(category: str) -> str | None:
    """Kategorideki ilk JPEG fotoğraf (alt kategorilere inmeden)."""
    data = get_json(COMMONS_API, {
        "action": "query", "list": "categorymembers", "cmtitle": category,
        "cmtype": "file", "cmlimit": 50, "format": "json",
    })
    for member in data.get("query", {}).get("categorymembers", []):
        if member["title"].lower().endswith((".jpg", ".jpeg")):
            return member["title"]
    return None


def fetch_commons_info(titles: list[str]) -> dict[str, tuple[str, str]]:
    """Dosya adı -> (küçük resim adresi, kaynak bilgisi)."""
    result: dict[str, tuple[str, str]] = {}
    for part in chunks(titles, BATCH):
        data = get_json(COMMONS_API, {
            "action": "query", "titles": "|".join(part), "prop": "imageinfo",
            "iiprop": "url|extmetadata|mime", "iiurlwidth": THUMB_WIDTH, "format": "json",
        })
        query = data.get("query", {})
        # API başlıkları kendi biçimine çevirebilir (ör. ilk harfi büyütür); eşleştirmeyi geri kur
        renamed = {item["to"]: item["from"] for key in ("normalized", "redirects") for item in query.get(key, [])}
        for page in query.get("pages", {}).values():
            info = (page.get("imageinfo") or [None])[0]
            if not info or not info.get("mime", "").startswith("image/"):
                continue  # dosya yok, silinmiş ya da resim değil (ör. PDF)
            url = (info.get("thumburl") or info.get("url") or "").split("?")[0]  # takip parametrelerini at
            if not url.startswith(WIKIMEDIA_PREFIX):
                continue
            title = page["title"]
            original = renamed.get(title, title)
            result[original] = result[title] = (url, build_attribution(info.get("extmetadata", {})))
    return result


# ---------- Ana akış ----------

def main() -> None:
    parser = argparse.ArgumentParser(description="Yerlere Wikimedia Commons fotoğrafı bul")
    parser.add_argument("--refresh", action="store_true", help="Wikimedia'dan gelmiş fotoğrafları da yenile")
    parser.add_argument("--dry-run", action="store_true", help="veritabanına yazma, sadece göster")
    args = parser.parse_args()

    create_db_and_tables()
    with Session(engine) as session:
        places = [
            p for p in session.exec(select(Place).where(Place.osm_id.is_not(None))).all()
            if p.image_url is None or (args.refresh and p.image_url.startswith(WIKIMEDIA_PREFIX))
        ]
        print(f"{len(places)} yer için OSM etiketleri okunuyor...")
        tags = fetch_osm_tags(places)

        # Her yer için Commons dosyası. Öncelik: doğrudan dosya > Wikidata görseli > kategori fotoğrafı
        place_tags = {p.id: tags.get((p.osm_type.value, p.osm_id), {}) for p in places}
        qids = {
            pid: q for pid, t in place_tags.items()
            if WIKIDATA_ID.match(q := t.get("wikidata", "").strip())
        }
        wikidata = fetch_wikidata(sorted(set(qids.values()))) if qids else {}

        files: dict[int, str | None] = {}
        category_cache: dict[str, str | None] = {}
        for pid, t in place_tags.items():
            image, category = wikidata.get(qids.get(pid, ""), (None, None))
            title = commons_file_from_tags(t) or image
            category = category or commons_category_from_tags(t)
            if title is None and category:
                if category not in category_cache:
                    category_cache[category] = first_photo_in_category(category)
                title = category_cache[category]
            files[pid] = title
        print(f"  {len(qids)} Wikidata bağlantısı, {sum(1 for t in files.values() if t)} aday fotoğraf bulundu.")
        wanted = sorted({t for t in files.values() if t})
        infos = fetch_commons_info(wanted) if wanted else {}

        found = 0
        for place in places:
            title = files.get(place.id)
            if not title or title not in infos:
                continue
            url, attribution = infos[title]
            found += 1
            print(f"  ✓ {place.name}: {title}")
            if not args.dry_run:
                place.image_url, place.image_attribution = url, attribution
                session.add(place)
        if not args.dry_run:
            session.commit()

    note = " (deneme, kaydedilmedi)" if args.dry_run else ""
    print(f"{found} yere fotoğraf eklendi{note}; {len(places) - found} yerde uygun fotoğraf yok "
          "(uygulama bunlarda kategori görseli gösterecek).")


if __name__ == "__main__":
    main()
