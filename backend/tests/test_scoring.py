"""Skor formülünün birim testleri: sadece saf fonksiyonlar, veritabanı ve internet yok."""

import pytest

from app.recommendation.scoring import (
    LAMBDA_PER_KM,
    W_BUDGET_OVER_PER_LEVEL,
    Candidate,
    UserPrefs,
    WeatherSnapshot,
    event_price_level,
    score_candidate,
)

SUNNY_DAY = WeatherSnapshot(is_sunny=True, is_bad_for_outdoor=False, is_day=True)
RAINY_DAY = WeatherSnapshot(is_sunny=False, is_bad_for_outdoor=True, is_day=True)


def prefs(**overrides) -> UserPrefs:
    values = {"likes": set(), "energy": "medium", "budget": "moderate", "group": False}
    values.update(overrides)
    return UserPrefs(**values)


def nature(**overrides) -> Candidate:
    values = {"category": "nature", "is_outdoor": True, "price_level": "free", "energy_level": "high"}
    values.update(overrides)
    return Candidate(**values)


def cafe(**overrides) -> Candidate:
    values = {"category": "cafe", "is_outdoor": False, "price_level": "cheap", "energy_level": "low"}
    values.update(overrides)
    return Candidate(**values)


def test_liked_category_scores_higher():
    liked = score_candidate(nature(), prefs(likes={"nature"}), SUNNY_DAY, 2)
    not_liked = score_candidate(nature(), prefs(), SUNNY_DAY, 2)
    assert liked.score > not_liked.score


def test_reason_uses_top_two_positive_contributions():
    # Enerji 1 basamak farklı (medium ↔ high): ne bonus ne ceza. Öne çıkanlar zevk ve güneş.
    result = score_candidate(nature(), prefs(likes={"nature"}), SUNNY_DAY, 2)
    assert result.reason == "Doğayı seviyorsun ve bugün hava güneşli ☀️"


def test_rain_penalizes_outdoor_and_favours_indoor():
    p = prefs(likes={"nature", "cafe"}, energy="medium")
    outdoor_sunny = score_candidate(nature(), p, SUNNY_DAY, 2).score
    outdoor_rainy = score_candidate(nature(), p, RAINY_DAY, 2).score
    indoor_rainy = score_candidate(cafe(), p, RAINY_DAY, 2)
    assert outdoor_rainy < outdoor_sunny
    assert indoor_rainy.score > outdoor_rainy
    assert "kötü havada içeride" in indoor_rainy.reason


def test_farther_place_scores_lower_by_lambda_per_km():
    near = score_candidate(cafe(), prefs(), SUNNY_DAY, 1).score
    far = score_candidate(cafe(), prefs(), SUNNY_DAY, 11).score
    assert near - far == pytest.approx(10 * LAMBDA_PER_KM)


def test_over_budget_penalty_grows_per_level():
    cheap_budget = prefs(budget="cheap")
    one_over = score_candidate(cafe(price_level="moderate"), cheap_budget, None, 1)
    two_over = score_candidate(cafe(price_level="expensive"), cheap_budget, None, 1)
    assert one_over.breakdown()["budget"] == W_BUDGET_OVER_PER_LEVEL
    assert two_over.breakdown()["budget"] == 2 * W_BUDGET_OVER_PER_LEVEL


def test_missing_weather_has_no_weather_component():
    result = score_candidate(nature(), prefs(), None, 3)
    assert "weather" not in result.breakdown()


def test_sunset_bonus_only_for_viewpoints_close_to_sunset():
    viewpoint = nature(category="viewpoint", is_viewpoint=True)
    soon = WeatherSnapshot(is_sunny=True, is_bad_for_outdoor=False, is_day=True, minutes_until_sunset=45)
    later = WeatherSnapshot(is_sunny=True, is_bad_for_outdoor=False, is_day=True, minutes_until_sunset=300)
    assert "sunset" in score_candidate(viewpoint, prefs(), soon, 2).breakdown()
    assert "sunset" not in score_candidate(viewpoint, prefs(), later, 2).breakdown()
    assert "sunset" not in score_candidate(nature(), prefs(), soon, 2).breakdown()


def test_group_mode_prefers_group_activities():
    quiz = Candidate(category="quiz_night", is_outdoor=False, price_level="cheap", energy_level="medium")
    with_friends = score_candidate(quiz, prefs(group=True), None, 1)
    alone = score_candidate(quiz, prefs(group=False), None, 1)
    assert with_friends.score > alone.score


def test_close_place_mentions_distance_when_few_reasons():
    # Hiç sevilen kategori yok, bütçe dışı ve enerji uyumsuz -> olumlu tek neden yakınlık
    result = score_candidate(
        cafe(price_level="expensive", energy_level="high"), prefs(budget="free", energy="low"), None, 0.4
    )
    assert "400 m uzakta" in result.reason


@pytest.mark.parametrize(
    "price_tl, expected",
    [(None, "free"), (0, "free"), (150, "cheap"), (200, "cheap"), (350, "moderate"), (900, "expensive")],
)
def test_event_price_level(price_tl, expected):
    assert event_price_level(price_tl) == expected
