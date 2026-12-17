"""fetch_photos betiğinin internete çıkmayan yardımcı fonksiyonları."""

from scripts.fetch_photos import (
    build_attribution,
    clean_html,
    commons_category_from_tags,
    commons_file_from_tags,
    normalize_file_title,
)


def test_file_title_variants():
    assert normalize_file_title("File:Muğla_30.JPG") == "File:Muğla 30.JPG"
    assert normalize_file_title("Mu%C4%9Fla_30.JPG") == "File:Muğla 30.JPG"
    assert normalize_file_title("File:A.jpg;File:B.jpg") == "File:A.jpg"
    assert normalize_file_title("Category:Muğla") is None
    assert normalize_file_title("") is None


def test_only_commons_links_are_used():
    assert commons_file_from_tags({"wikimedia_commons": "File:A.jpg"}) == "File:A.jpg"
    assert commons_file_from_tags(
        {"image": "https://commons.wikimedia.org/wiki/File:Kale_gece.jpg"}
    ) == "File:Kale gece.jpg"
    # Lisansı bilinmeyen başka sitelerdeki görseller kullanılmaz
    assert commons_file_from_tags({"image": "https://ornek.com/foto.jpg"}) is None
    assert commons_file_from_tags({"wikimedia_commons": "Category:Kurşunlu Mosque"}) is None
    assert commons_category_from_tags({"wikimedia_commons": "Category:Kurşunlu_Mosque"}) == "Category:Kurşunlu Mosque"


def test_attribution_strips_html():
    assert clean_html('<a href="//x">Ali &amp; Veli</a>\n') == "Ali & Veli"
    meta = {"Artist": {"value": "<span>Perencal</span>"}, "LicenseShortName": {"value": "CC BY-SA 4.0"}}
    assert build_attribution(meta) == "Fotoğraf: Perencal · CC BY-SA 4.0 · Wikimedia Commons"
    assert build_attribution({}) == "Fotoğraf: Bilinmeyen yazar · Özgür lisans · Wikimedia Commons"
    assert len(build_attribution({"Artist": {"value": "x" * 1000}})) <= 300
