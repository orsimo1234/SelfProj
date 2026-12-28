"""Place and address geocoding combining local bilingual landmarks and OSM Photon."""

import logging
import math
import re
from typing import Any

import httpx

from app.config import settings
from app.models import PlaceResult

logger = logging.getLogger(__name__)

CORRIDOR_MIN_LAT = 31.90
CORRIDOR_MAX_LAT = 32.16
CORRIDOR_MIN_LON = 34.70
CORRIDOR_MAX_LON = 34.90
DEFAULT_BIAS_LAT = 32.025
DEFAULT_BIAS_LON = 34.785
_DEDUPE_DISTANCE_METERS = 80.0
_HEBREW_PREFIXES = ("ה", "ב", "ל", "מ", "ו")
_TOKEN_SPLIT_RE = re.compile(r"[^\w\u0590-\u05ff]+")

# Curated bilingual landmarks for instant offline matching including common Hebrew/English aliases.
CORRIDOR_LANDMARKS: tuple[dict[str, Any], ...] = (
    {
        "place_id": "LM_HIT_HOLON",
        "name": "מכון טכנולוגי חולון (HIT)",
        "name_en": "Holon Institute of Technology (HIT)",
        "address": "גולומב 52, חולון",
        "lat": 32.01475,
        "lon": 34.77343,
        "aliases": (
            "hit",
            "h.i.t",
            "hit holon",
            "מכון טכנולוגי חולון",
            "המכון הטכנולוגי חולון",
            "המכון הטכנולוגי בחולון",
            "מכון טכנולוגי",
            "holon institute of technology",
            "גולומב 52",
        ),
    },
    {
        "place_id": "LM_HOLON_MALL",
        "name": "קניון חולון",
        "name_en": "Holon Mall",
        "address": "גולדה מאיר 7, חולון",
        "lat": 32.0112,
        "lon": 34.7795,
        "aliases": ("קניון חולון", "holon mall", "עזריאלי חולון", "azrieli holon"),
    },
    {
        "place_id": "LM_YAMIT_2000",
        "name": "ימית 2000",
        "name_en": "Yamit 2000 Water Park",
        "address": "מפרץ שלמה, חולון",
        "lat": 32.0124,
        "lon": 34.7945,
        "aliases": ("ימית 2000", "ימית", "פארק המים ימית", "yamit 2000"),
    },
    {
        "place_id": "LM_WOLFSON_HOSPITAL",
        "name": "המרכז הרפואי וולפסון",
        "name_en": "Wolfson Medical Center",
        "address": "הלוחמים 62, חולון",
        "lat": 32.0355,
        "lon": 34.7600,
        "aliases": ("בית חולים וולפסון", "וולפסון", "מרכז רפואי וולפסון", "wolfson hospital", "wolfson"),
    },
    {
        "place_id": "LM_ZAHAV_MALL",
        "name": "קניון הזהב",
        "name_en": "Golden Mall (Kanyon HaZahav)",
        "address": "דוד סחרוב 21, ראשון לציון",
        "lat": 31.9888,
        "lon": 34.7726,
        "aliases": ("קניון הזהב", "הזהב", "golden mall", "kanyon hazahav"),
    },
    {
        "place_id": "LM_COLMAN_RISHON",
        "name": "המכללה למנהל ראשון לציון",
        "name_en": "College of Management (COLMAN)",
        "address": "אלי ויזל 2, ראשון לציון",
        "lat": 31.9699,
        "lon": 34.7729,
        "aliases": ("המכללה למנהל", "מכללה למנהל", "ראשון לציון מכללה", "colman", "college of management"),
    },
    {
        "place_id": "LM_CINEMA_CITY_RISHON",
        "name": "סינמה סיטי ראשון לציון",
        "name_en": "Cinema City Rishon LeZion",
        "address": "ילדי טהרן 3, ראשון לציון",
        "lat": 31.9822,
        "lon": 34.7729,
        "aliases": ("סינמה סיטי ראשון", "סינמה סיטי", "cinema city rishon"),
    },
    {
        "place_id": "LM_AZRIELI_TLV",
        "name": "מרכז עזריאלי",
        "name_en": "Azrieli Center",
        "address": "דרך מנחם בגין 132, תל אביב",
        "lat": 32.0741,
        "lon": 34.7920,
        "aliases": ("עזריאלי", "מרכז עזריאלי", "קניון עזריאלי", "השלום", "azrieli", "azrieli center"),
    },
    {
        "place_id": "LM_DIZENGOFF_CENTER",
        "name": "דיזנגוף סנטר",
        "name_en": "Dizengoff Center",
        "address": "דיזנגוף 50, תל אביב",
        "lat": 32.0752,
        "lon": 34.7749,
        "aliases": ("דיזנגוף סנטר", "דיזנגוף", "סנטר", "dizengoff center", "dizengoff"),
    },
    {
        "place_id": "LM_CARMEL_MARKET",
        "name": "שוק הכרמל / כרמלית",
        "name_en": "Carmel Market / Carmelit",
        "address": "הכרמל, תל אביב",
        "lat": 32.0677,
        "lon": 34.7662,
        "aliases": ("שוק הכרמל", "כרמל", "כרמלית", "carmel market", "carmelit"),
    },
    {
        "place_id": "LM_HABIMA_SQUARE",
        "name": "כיכר הבימה",
        "name_en": "Habima Square",
        "address": "שדרות תרס\"ט 2, תל אביב",
        "lat": 32.0729,
        "lon": 34.7791,
        "aliases": ("כיכר הבימה", "הבימה", "תיאטרון הבימה", "habima", "habima square"),
    },
    {
        "place_id": "LM_SAVIDOR_CENTER",
        "name": "רכבת תל אביב סבידור מרכז",
        "name_en": "Tel Aviv Savidor Center Station",
        "address": "על פרשת דרכים, תל אביב",
        "lat": 32.0836,
        "lon": 34.7980,
        "aliases": ("סבידור", "סבידור מרכז", "ארלוזורוב", "savidor", "savidor center"),
    },
    {
        "place_id": "LM_BAT_YAM_MALL",
        "name": "קניון בת ים",
        "name_en": "Bat Yam Mall",
        "address": "יוספטל 92, בת ים",
        "lat": 32.0169,
        "lon": 34.7501,
        "aliases": ("קניון בת ים", "bat yam mall", "יוספטל"),
    },
)


def _strip_hebrew_prefix(token: str) -> str:
    """Strip a single common Hebrew prefix letter (ה/ב/ל/מ/ו) on words length >= 3."""
    if len(token) >= 3 and token[0] in _HEBREW_PREFIXES and "\u0590" <= token[0] <= "\u05ff":
        return token[1:]
    return token


def normalize_search_tokens(text: str) -> list[str]:
    """Tokenize Hebrew/English text and normalize single-letter Hebrew prefixes."""
    lowered = text.lower().strip()
    if not lowered:
        return []
    raw_tokens = [tok for tok in _TOKEN_SPLIT_RE.split(lowered) if tok]
    return [_strip_hebrew_prefix(tok) for tok in raw_tokens]


def _token_forms(token: str) -> set[str]:
    """Return both raw token and single-letter Hebrew prefix-stripped form (e.g. 'המכון' -> {'המכון', 'מכון'})."""
    forms = {token}
    stripped = _strip_hebrew_prefix(token)
    if stripped != token:
        forms.add(stripped)
    return forms


def tokens_match_hebrew(query_text: str, candidate_text: str) -> bool:
    """Return True if every word in query_text matches some word in candidate_text with Hebrew prefix tolerance."""
    q_raw = [tok for tok in _TOKEN_SPLIT_RE.split(query_text.lower().strip()) if tok]
    if not q_raw:
        return False
    c_raw = [tok for tok in _TOKEN_SPLIT_RE.split(candidate_text.lower().strip()) if tok]
    if not c_raw:
        return False
    c_forms = [form for tok in c_raw for form in _token_forms(tok)]
    for qt in q_raw:
        q_forms = _token_forms(qt)
        if not any(qf in cf for qf in q_forms for cf in c_forms):
            return False
    return True


def _distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * earth_r * math.asin(math.sqrt(min(1.0, a)))


def match_local_landmarks(query_text: str, *, limit: int = 5) -> list[PlaceResult]:
    """Match curated corridor landmarks using Hebrew/English prefix-tolerant matching."""
    cleaned = query_text.strip().lower()
    if not cleaned:
        return []

    query_tokens = normalize_search_tokens(cleaned)
    if not query_tokens:
        return []
    normalized_query = " ".join(query_tokens)
    compact_query = cleaned.replace(".", "").replace(" ", "")

    scored: list[tuple[int, str, PlaceResult]] = []
    for lm in CORRIDOR_LANDMARKS:
        candidates = [lm["name"], lm["name_en"], lm["address"], *lm["aliases"]]
        best_rank: int | None = None

        for cand in candidates:
            if not cand:
                continue
            cand_lower = cand.lower()
            cand_compact = cand_lower.replace(".", "").replace(" ", "")
            cand_tokens = normalize_search_tokens(cand_lower)
            cand_norm = " ".join(cand_tokens)

            if cleaned == cand_lower or compact_query == cand_compact or (
                normalized_query and normalized_query == cand_norm
            ):
                best_rank = 0
                break
            if cand_norm.startswith(normalized_query) or cand_lower.startswith(cleaned):
                best_rank = 1 if best_rank is None else min(best_rank, 1)
            elif (
                normalized_query
                and query_tokens
                and tokens_match_hebrew(cleaned, cand_lower)
            ):
                best_rank = 2 if best_rank is None else min(best_rank, 2)
            elif len(cleaned) >= 2 and cleaned in cand_lower:
                best_rank = 3 if best_rank is None else min(best_rank, 3)

        if best_rank is not None:
            scored.append(
                (
                    best_rank,
                    lm["name"],
                    PlaceResult(
                        place_id=lm["place_id"],
                        name=lm["name"],
                        name_en=lm["name_en"],
                        address=lm["address"],
                        lat=float(lm["lat"]),
                        lon=float(lm["lon"]),
                        source="landmark",
                    ),
                )
            )

    scored.sort(key=lambda entry: (entry[0], entry[1]))
    return [entry[2] for entry in scored[:limit]]


def _format_photon_address(props: dict[str, Any]) -> str | None:
    parts: list[str] = []
    street = str(props.get("street") or "").strip()
    housenumber = str(props.get("housenumber") or "").strip()
    city = str(props.get("city") or props.get("locality") or "").strip()
    if street:
        parts.append(f"{street} {housenumber}".strip())
    if city and city not in parts:
        parts.append(city)
    return ", ".join(parts) if parts else None


def _is_duplicate_place(candidate: PlaceResult, existing: list[PlaceResult]) -> bool:
    for item in existing:
        if _distance_meters(candidate.lat, candidate.lon, item.lat, item.lon) < _DEDUPE_DISTANCE_METERS:
            return True
    return False


NOMINATIM_BASE_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_USER_AGENT = "MoovitLite/1.0 (local-transit-planner)"


def _format_nominatim_address(item: dict[str, Any]) -> str | None:
    addr = item.get("address")
    if isinstance(addr, dict):
        road = str(addr.get("road") or addr.get("pedestrian") or "").strip()
        number = str(addr.get("house_number") or "").strip()
        city = str(addr.get("city") or addr.get("town") or addr.get("suburb") or "").strip()
        parts: list[str] = []
        if road:
            parts.append(f"{road} {number}".strip())
        if city and city not in parts:
            parts.append(city)
        if parts:
            return ", ".join(parts)
    display = str(item.get("display_name") or "").strip()
    if not display:
        return None
    return ", ".join(piece.strip() for piece in display.split(",")[:3] if piece.strip())


async def _query_nominatim(
    query_text: str,
    limit: int,
    http_client: httpx.AsyncClient,
) -> list[PlaceResult]:
    params = {
        "q": query_text,
        "format": "json",
        "addressdetails": "1",
        "countrycodes": "il",
        "viewbox": f"{CORRIDOR_MIN_LON},{CORRIDOR_MAX_LAT},{CORRIDOR_MAX_LON},{CORRIDOR_MIN_LAT}",
        "bounded": "1",
        "limit": str(limit * 2),
        "accept-language": "he,en",
    }
    response = await http_client.get(
        NOMINATIM_BASE_URL,
        params=params,
        headers={"User-Agent": NOMINATIM_USER_AGENT},
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list):
        return []

    found: list[PlaceResult] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        try:
            lat = float(item["lat"])
            lon = float(item["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (CORRIDOR_MIN_LAT <= lat <= CORRIDOR_MAX_LAT and CORRIDOR_MIN_LON <= lon <= CORRIDOR_MAX_LON):
            continue
        name = str(item.get("name") or "").strip()
        address = _format_nominatim_address(item)
        if not name:
            name = address or query_text
        osm_id = str(item.get("osm_id") or f"{lat:.5f}_{lon:.5f}")
        found.append(
            PlaceResult(
                place_id=f"NOM_{osm_id}",
                name=name,
                name_en=None,
                address=address,
                lat=lat,
                lon=lon,
                source="osm",
            )
        )
    return found


async def search_places(
    query_text: str,
    *,
    limit: int = 5,
    client: httpx.AsyncClient | None = None,
) -> list[PlaceResult]:
    """Search local bilingual landmarks first, then OpenStreetMap Photon + Nominatim fallback."""
    results = match_local_landmarks(query_text, limit=limit)
    cleaned = query_text.strip()

    if not settings.geocoding_enabled or len(results) >= limit or len(cleaned) < 2:
        return results

    timeout = httpx.Timeout(settings.geocoding_timeout_seconds)
    params = {
        "q": cleaned,
        "lat": str(DEFAULT_BIAS_LAT),
        "lon": str(DEFAULT_BIAS_LON),
        "limit": str(limit * 3),
    }

    async def _run_with_client(http_client: httpx.AsyncClient) -> None:
        # 1. Photon fuzzy geocoder (fast autocomplete for Hebrew/English streets & POIs)
        try:
            response = await http_client.get(settings.geocoding_base_url, params=params, timeout=timeout)
            response.raise_for_status()
            payload = response.json()
            features = payload.get("features") if isinstance(payload, dict) else None
            if isinstance(features, list):
                for feature in features:
                    if len(results) >= limit:
                        break
                    if not isinstance(feature, dict):
                        continue
                    geom = feature.get("geometry") or {}
                    coords = geom.get("coordinates")
                    props = feature.get("properties") or {}
                    if not isinstance(coords, list) or len(coords) != 2:
                        continue
                    try:
                        lon = float(coords[0])
                        lat = float(coords[1])
                    except (TypeError, ValueError):
                        continue
                    if not (CORRIDOR_MIN_LAT <= lat <= CORRIDOR_MAX_LAT and CORRIDOR_MIN_LON <= lon <= CORRIDOR_MAX_LON):
                        continue
                    name = str(props.get("name") or props.get("street") or "").strip()
                    if not name:
                        continue
                    osm_type = str(props.get("osm_type") or "N")
                    osm_id = str(props.get("osm_id") or f"{lat:.5f}_{lon:.5f}")
                    place = PlaceResult(
                        place_id=f"OSM_{osm_type}_{osm_id}",
                        name=name,
                        name_en=None,
                        address=_format_photon_address(props),
                        lat=lat,
                        lon=lon,
                        source="osm",
                    )
                    if not _is_duplicate_place(place, results):
                        results.append(place)
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Photon geocoding failed for %r: %s", cleaned, exc)

        # 2. Nominatim fallback when Photon returns few/no matches (only when using live HTTP client).
        if client is None and len(results) < limit:
            try:
                nom_results = await _query_nominatim(cleaned, limit, http_client)
                for place in nom_results:
                    if len(results) >= limit:
                        break
                    if not _is_duplicate_place(place, results):
                        results.append(place)
                if len(results) < limit:
                    stripped_query = " ".join(normalize_search_tokens(cleaned))
                    if stripped_query and stripped_query != cleaned.lower():
                        for place in await _query_nominatim(stripped_query, limit, http_client):
                            if len(results) >= limit:
                                break
                            if not _is_duplicate_place(place, results):
                                results.append(place)
            except (httpx.HTTPError, ValueError) as exc:
                logger.warning("Nominatim geocoding failed for %r: %s", cleaned, exc)

    if client is not None:
        await _run_with_client(client)
    else:
        async with httpx.AsyncClient(timeout=timeout) as http_client:
            await _run_with_client(http_client)

    return results
