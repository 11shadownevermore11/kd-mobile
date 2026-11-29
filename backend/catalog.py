import json
import os
from datetime import datetime, timedelta, timezone
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

ASSETS = Path(os.environ.get("MOBILE_ASSETS", Path(__file__).resolve().parents[1] / "app/src/main/assets"))
CATALOG = Path(os.environ.get("MOBILE_CATALOG", Path(__file__).with_name("data") / "catalog.json"))
DATA = json.loads((CATALOG if CATALOG.is_file() else ASSETS / "bundle.json").read_text(encoding="utf-8"))
PLACES = {item["id"]: item for item in DATA["places"]}
EVENTS = {item["id"]: item for item in DATA["events"]}
SITES = {item["id"]: item for item in DATA["sites"]}
PROMOS = {item["id"]: item for item in DATA["promos"]}
STORIES = {item["id"]: item for item in DATA["heritage"]}
SLOTS = {slot["id"]: slot for place in PLACES.values() for slot in (place.get("slots") or [])}
CATEGORIES = {cat["id"]: cat for vertical in DATA["config"]["verticals"] for cat in vertical["categories"]}
LOCAL = timezone(timedelta(hours=3))


def local_date(value):
    result = datetime.fromisoformat(value)
    return result.replace(tzinfo=LOCAL) if result.tzinfo is None else result


def distance(a, b):
    lat1, lng1 = map(radians, a)
    lat2, lng2 = map(radians, b)
    half = sin((lat1 - lat2) / 2)**2 + cos(lat1) * cos(lat2) * sin((lng1 - lng2) / 2)**2
    return 6371 * 2 * asin(sqrt(min(1, half)))


def coords(place):
    return place["lat"], place["lng"]


def build_route(hours, interests, lat, lng, transport, candidates=None):
    pool = list(PLACES.values()) if candidates is None else list(candidates)
    pool = [place for place in pool if all(coords(place)) and place["status"] == "open"]
    selected = [place for place in pool if not interests or place["vertical"]["slug"] in interests]
    pool = selected or pool
    position = (lat, lng) if lat is not None and lng is not None else None
    start = datetime.now(LOCAL).replace(hour=10, minute=0, second=0, microsecond=0)
    clock = start
    stops = []
    total_km = 0
    speed = 35 if transport == "car" else 4.5
    while pool and len(stops) < 8:
        place = min(pool, key=lambda item: distance(position, coords(item))) if position else max(pool, key=lambda item: item["rating"])
        pool.remove(place)
        km = distance(position, coords(place)) if position else 0
        minutes = round(60 * km / speed)
        stay = CATEGORIES.get(place["category"]["id"], {}).get("default_stay_min", 45) or 45
        arrival = clock + timedelta(minutes=minutes)
        leave = arrival + timedelta(minutes=stay)
        if leave - start > timedelta(hours=hours):
            continue
        stops.append({"place": place, "order": len(stops) + 1, "kind": "visit", "stay_min": stay,
                      "travel_min": minutes, "travel_m": round(km * 1000),
                      "arrive": arrival.strftime("%H:%M"), "leave": leave.strftime("%H:%M")})
        clock, position, total_km = leave, coords(place), total_km + km
    return {"title": "Маршрут по каталогу", "transport": transport, "start": start.strftime("%H:%M"),
            "finish": clock.strftime("%H:%M"), "duration_min": int((clock - start).total_seconds() / 60),
            "distance_km": round(total_km, 2), "stops": stops, "polyline": [coords(stop["place"]) for stop in stops]}
