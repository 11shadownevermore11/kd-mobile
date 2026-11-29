import base64
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from html import escape
from typing import Literal
from urllib.parse import urlencode

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .catalog import ASSETS, DATA, EVENTS, LOCAL, PLACES, PROMOS, SITES, SLOTS, STORIES, build_route, coords, distance, local_date
from .db import initialize, transaction


@asynccontextmanager
async def lifespan(_app):
    initialize()
    yield


app = FastAPI(title="Код Новороссии · Мобильное API", lifespan=lifespan)
for folder in ("photos", "img"):
    app.mount("/" + folder, StaticFiles(directory=ASSETS / "site" / folder), name=folder)
bearer = HTTPBearer(auto_error=False)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def item(table, key):
    value = table.get(key)
    if value is None:
        raise HTTPException(404, "Объект не найден")
    return value


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    hashed = hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=1, maxmem=64 * 1024 * 1024)
    return f"{salt.hex()}:{hashed.hex()}"


def user_dto(user):
    return {"id": user["id"], "email": user["email"], "name": user["name"],
            "role": "user", "totp_enabled": bool(user["totp_secret"])}


def session(db, user):
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires <= ?", (int(time.time()),))
    db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (digest(token), user["id"], int(time.time()) + 30 * 86400))
    return {"token": token, "user": user_dto(user)}


def optional_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if credentials is None:
        return None
    with transaction() as db:
        return db.execute(
            "SELECT users.* FROM sessions JOIN users ON users.id = sessions.user_id WHERE digest = ? AND expires > ?",
            (digest(credentials.credentials), int(time.time())),
        ).fetchone()


def require_user(user=Depends(optional_user)):
    if user is None:
        raise HTTPException(401, "Войдите в профиль")
    return user


def auth_limit(request, email, operation):
    window = int(time.time()) // 300
    source = request.client.host if request.client else "unknown"
    keys = [(f"{operation}:ip:{source}", 15 if operation == "register" else 60),
            (f"{operation}:email:{digest(email)}", 8)]
    allowed = True
    with transaction(write=True) as db:
        db.execute("DELETE FROM attempts WHERE window < ?", (window - 1,))
        for bucket, limit in keys:
            hits = db.execute(
                """INSERT INTO attempts VALUES (?, ?, 1) ON CONFLICT(bucket) DO UPDATE
                SET hits = CASE WHEN attempts.window = excluded.window THEN attempts.hits + 1 ELSE 1 END,
                    window = excluded.window RETURNING hits""",
                (bucket, window),
            ).fetchone()["hits"]
            allowed = allowed and hits <= limit
    if not allowed:
        raise HTTPException(429, "Слишком много попыток. Попробуйте через пять минут")


def totp_step(secret, code, previous=-1):
    if not code or not re.fullmatch(r"[0-9]{6}", code):
        return None
    key = base64.b32decode(secret, casefold=True)
    step = int(time.time()) // 30
    for counter in range(step - 1, step + 2):
        value = hmac.new(key, counter.to_bytes(8, "big"), hashlib.sha1).digest()
        offset = value[-1] & 15
        number = (int.from_bytes(value[offset:offset + 4], "big") & 0x7fffffff) % 1000000
        if counter > previous and hmac.compare_digest(f"{number:06d}", code):
            return counter
    return None


class Login(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)
    totp: str | None = Field(default=None, max_length=6)


class Register(Login):
    name: str = Field(min_length=1, max_length=120)


class Totp(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$")
    secret: str = Field(pattern=r"^[A-Z2-7]{32}$")


class Favorites(BaseModel):
    ids: list[int] = Field(default_factory=list, max_length=1000)
    removed: list[int] = Field(default_factory=list, max_length=1000)


class Review(BaseModel):
    rating: int = Field(ge=1, le=5)
    text: str = Field(default="", max_length=4000)


class Checkin(BaseModel):
    place_id: int
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class Booking(BaseModel):
    event_id: int | None = None
    slot_id: int | None = None
    people: int = Field(default=1, ge=1, le=50)


class RouteQuery(BaseModel):
    hours: float = Field(default=3, ge=1, le=24)
    interests: list[str] = Field(default_factory=list, max_length=25)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    transport: Literal["walk", "car"] = "walk"


class RouteStop(BaseModel):
    place_id: int
    stay_min: int = Field(ge=0, le=1440)
    kind: str = Field(default="visit", max_length=32)
    pause_type: str | None = Field(default=None, max_length=32)


class SavedRoute(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    stops: list[RouteStop] = Field(min_length=1, max_length=100)
    transport: Literal["walk", "car"] = "walk"


class Match(BaseModel):
    area_ha: float = Field(default=0, ge=0, le=10000)
    power_mw: float = Field(default=0, ge=0, le=10000)
    needs: set[Literal["gas", "water", "sewage", "railway"]] = Field(default_factory=set)


class Application(BaseModel):
    project: str = Field(min_length=1, max_length=300)
    company: str = Field(default="", max_length=300)
    site_id: int | None = None
    investment_mln: float = Field(default=0, ge=0, le=1e9)
    jobs: int = Field(default=0, ge=0, le=1_000_000)


class Report(BaseModel):
    field: Literal["hours", "status", "address", "contacts", "other"]
    message: str = Field(min_length=3, max_length=4000)


class Complaint(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)


class Copyright(BaseModel):
    place_id: int
    material: str = Field(min_length=1, max_length=3000)
    claimant_name: str = Field(min_length=1, max_length=300)
    claimant_contact: str = Field(min_length=1, max_length=300)


class Analytics(BaseModel):
    type: Literal["share", "route_build"]
    place_id: int


class Chat(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)


@app.get("/health")
def health():
    with transaction() as db:
        db.execute("SELECT 1").fetchone()
    return {"status": "ok", "service": "kod-mobile"}


@app.post("/api/auth/register", status_code=201)
def register(data: Register, request: Request):
    email = data.email.strip().lower()
    name = data.name.strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(data.password) < 8 or not name:
        raise HTTPException(422, "Укажите имя, корректный e-mail и пароль от 8 символов")
    auth_limit(request, email, "register")
    password = password_hash(data.password)
    try:
        with transaction(write=True) as db:
            identifier = db.execute("INSERT INTO users (email, name, password) VALUES (?, ?, ?)", (email, name, password)).lastrowid
            return session(db, db.execute("SELECT * FROM users WHERE id = ?", (identifier,)).fetchone())
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Аккаунт с таким e-mail уже существует") from None


DUMMY_PASSWORD = password_hash(secrets.token_hex(16))


@app.post("/api/auth/login")
def login(data: Login, request: Request):
    email = data.email.strip().lower()
    auth_limit(request, email, "login")
    with transaction() as db:
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    stored = user["password"] if user else DUMMY_PASSWORD
    supplied = password_hash(data.password, bytes.fromhex(stored.split(":")[0]))
    if not hmac.compare_digest(supplied, stored) or user is None:
        raise HTTPException(401, "Неверный e-mail или пароль")
    with transaction(write=True) as db:
        user = db.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
        if user["totp_secret"]:
            if not data.totp:
                return {"need_totp": True}
            step = totp_step(user["totp_secret"], data.totp, user["totp_step"])
            if step is None:
                raise HTTPException(401, "Неверный или уже использованный код")
            db.execute("UPDATE users SET totp_step = ? WHERE id = ?", (step, user["id"]))
        return session(db, user)


@app.get("/api/auth/me")
def me(user=Depends(require_user)):
    return user_dto(user)


@app.post("/api/auth/logout")
def logout(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if credentials:
        with transaction(write=True) as db:
            db.execute("DELETE FROM sessions WHERE digest = ?", (digest(credentials.credentials),))
    return {"ok": True}


@app.post("/api/auth/2fa/setup")
def setup_totp(user=Depends(require_user)):
    if user["totp_secret"]:
        raise HTTPException(409, "Двухфакторная защита уже включена")
    secret = base64.b32encode(secrets.token_bytes(20)).decode()
    return {"secret": secret, "otpauth_uri": "otpauth://totp/KodMobile?" + urlencode({"secret": secret, "issuer": "KodMobile"})}


@app.post("/api/auth/2fa/enable")
def enable_totp(data: Totp, user=Depends(require_user)):
    step = totp_step(data.secret, data.code)
    if step is None:
        raise HTTPException(422, "Код не совпадает")
    with transaction(write=True) as db:
        changed = db.execute("UPDATE users SET totp_secret = ?, totp_step = ? WHERE id = ? AND totp_secret IS NULL",
                             (data.secret, step, user["id"])).rowcount
        if not changed:
            raise HTTPException(409, "Двухфакторная защита уже включена")
        db.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
        return session(db, db.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone())


def totals(db, kind):
    return {row["target"]: row["count"] for row in db.execute(
        "SELECT target, SUM(people) AS count FROM bookings WHERE kind = ? GROUP BY target", (kind,))}


@app.get("/api/sync/bundle")
def bundle():
    with transaction() as db:
        booked = totals(db, "event")
        ratings = {r["place_id"]: r for r in db.execute(
            "SELECT place_id, COUNT(*) AS amount, AVG(rating) AS rating FROM reviews GROUP BY place_id")}
        activations = {r["promo_id"]: r["amount"] for r in db.execute(
            "SELECT promo_id, COUNT(*) AS amount FROM activations GROUP BY promo_id")}
    return {**DATA, "generated_at": now(),
            "places": [{**p, "rating": round(ratings[p["id"]]["rating"], 2), "reviews_count": ratings[p["id"]]["amount"]}
                       if p["id"] in ratings else p for p in PLACES.values()],
            "events": [{**event, "booked": booked.get(event["id"], 0)} for event in EVENTS.values()],
            "promos": [{**promo, "activations": activations.get(promo["id"], 0)} for promo in PROMOS.values()]}


@app.get("/api/places/{identifier}")
def place_details(identifier: int, user=Depends(optional_user)):
    place = item(PLACES, identifier)
    with transaction() as db:
        reviews = [dict(row) for row in db.execute(
            """SELECT reviews.id, user_id, users.name AS user_name, rating, text, created_at FROM reviews
            JOIN users ON users.id = reviews.user_id WHERE place_id = ? ORDER BY reviews.id DESC""", (identifier,))]
        booked = totals(db, "slot")
    return {"rating": round(sum(r["rating"] for r in reviews) / len(reviews), 2) if reviews else place["rating"],
            "reviews_count": len(reviews), "reviews": reviews,
            "my_review": next((r for r in reviews if user and r["user_id"] == user["id"]), None),
            "promos": [p for p in PROMOS.values() if p["place_id"] == identifier],
            "stories": [s for s in STORIES.values() if s["place_id"] == identifier],
            "slots": [{**s, "booked": booked.get(s["id"], 0)} for s in (place.get("slots") or [])],
            "events": [e for e in EVENTS.values() if (e.get("place") or {}).get("id") == identifier],
            "opportunities": [o for o in DATA["opportunities"] if o.get("place_id") == identifier]}


@app.get("/place/{slug}", response_class=HTMLResponse)
def share_place(slug: str):
    place = item({v["slug"]: v for v in PLACES.values()}, slug)
    title = escape(place["name"])
    summary = escape(place.get("description") or place.get("short") or "")
    address = escape(place.get("address") or "")
    return f'<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{title}</title><main><h1>{title}</h1><p>{address}</p><p>{summary}</p></main></html>'


@app.post("/api/me/favorites/sync")
def favorites(data: Favorites, user=Depends(require_user)):
    uid = user["id"]
    with transaction(write=True) as db:
        db.executemany("INSERT OR IGNORE INTO favorites VALUES (?, ?)", [(uid, k) for k in set(data.ids) if k in PLACES])
        db.executemany("DELETE FROM favorites WHERE user_id = ? AND place_id = ?", [(uid, k) for k in set(data.removed)])
        return {"ids": [row["place_id"] for row in db.execute("SELECT place_id FROM favorites WHERE user_id = ? ORDER BY place_id", (uid,))]}


@app.post("/api/places/{identifier}/reviews")
def review(identifier: int, data: Review, user=Depends(require_user)):
    item(PLACES, identifier)
    with transaction(write=True) as db:
        db.execute("""INSERT INTO reviews (user_id, place_id, rating, text, created_at) VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(user_id, place_id) DO UPDATE SET rating=excluded.rating, text=excluded.text""",
                   (user["id"], identifier, data.rating, data.text.strip(), now()))
    return {"ok": True}


@app.post("/api/checkins")
def checkin(data: Checkin, user=Depends(require_user)):
    place = item(PLACES, data.place_id)
    if distance((data.lat, data.lng), coords(place)) > 0.5:
        raise HTTPException(409, "Для отметки нужно находиться в пределах 500 м от места")
    with transaction(write=True) as db:
        db.execute("INSERT OR IGNORE INTO stamps VALUES (?, ?, ?)", (user["id"], data.place_id, now()))
    return {"ok": True}


@app.get("/api/me/passport")
def passport(user=Depends(require_user)):
    with transaction() as db:
        rows = db.execute("SELECT * FROM stamps WHERE user_id = ? ORDER BY at DESC", (user["id"],)).fetchall()
    stamps = [{"at": row["at"], "place": PLACES[row["place_id"]]} for row in rows if row["place_id"] in PLACES]
    return {"stamps": stamps, "level": 1 + len(stamps) // 3, "next_level_in": 3 - len(stamps) % 3,
            "achievements": [{"id": "first", "title": "Первый шаг", "description": "Посетите первое место", "done": bool(stamps)}]}


@app.post("/api/bookings")
def booking(data: Booking, user=Depends(require_user)):
    if (data.event_id is None) == (data.slot_id is None):
        raise HTTPException(422, "Выберите событие или экскурсию")
    kind = "event" if data.event_id is not None else "slot"
    target = data.event_id if kind == "event" else data.slot_id
    event = item(EVENTS if kind == "event" else SLOTS, target)
    if not event.get("registration", kind == "slot") or local_date(event["start"]) <= datetime.now(LOCAL):
        raise HTTPException(409, "Запись закрыта")
    if event.get("group_only") and data.people < 5:
        raise HTTPException(422, "Для группы нужно не меньше пяти участников")
    with transaction(write=True) as db:
        used = db.execute("SELECT COALESCE(SUM(people),0) AS used FROM bookings WHERE kind = ? AND target = ? AND user_id != ?",
                          (kind, target, user["id"])).fetchone()["used"]
        if event.get("capacity") and used + data.people > event["capacity"]:
            raise HTTPException(409, "Недостаточно свободных мест")
        db.execute("INSERT INTO bookings VALUES (?, ?, ?, ?) ON CONFLICT DO UPDATE SET people=excluded.people",
                   (user["id"], kind, target, data.people))
    return {"ok": True, "message": "Запись подтверждена"}


@app.post("/api/promos/{identifier}/activate")
def activate(identifier: int, user=Depends(require_user)):
    promo = item(PROMOS, identifier)
    if not promo.get("active") or (promo.get("valid_until") and local_date(promo["valid_until"]) <= datetime.now(LOCAL)):
        raise HTTPException(409, "Промокод больше не действует")
    with transaction(write=True) as db:
        db.execute("INSERT OR IGNORE INTO activations VALUES (?, ?, ?)", (user["id"], identifier, now()))
    return {"code": promo["code"], "discount": promo["discount"], "qr": promo["code"]}


def operation_key(idempotency_key: str | None = Header(default=None, max_length=36)):
    if idempotency_key is not None and not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", idempotency_key):
        raise HTTPException(422, "Некорректный ключ операции")
    return idempotency_key


def write_operation(scope, key, write):
    with transaction(write=True) as db:
        if key:
            record = db.execute("SELECT result FROM operation_ids WHERE scope = ? AND operation_id = ?", (scope, key)).fetchone()
            if record is not None:
                return json.loads(record["result"])
        result = write(db)
        if key:
            timestamp = int(time.time())
            db.execute("DELETE FROM operation_ids WHERE created < ?", (timestamp - 30 * 86400,))
            db.execute("INSERT INTO operation_ids VALUES (?, ?, ?, ?)", (scope, key, json.dumps(result), timestamp))
        return result


def submit(kind, payload, user, key):
    uid = user["id"] if user else None

    def save(db):
        identifier = db.execute("INSERT INTO submissions (kind,user_id,payload,created_at) VALUES (?,?,?,?)",
                                (kind, uid, json.dumps(payload, ensure_ascii=False), now())).lastrowid
        return {"ok": True, "id": identifier, "number": str(identifier)}

    return write_operation(f"{kind}:{uid}", key, save)


@app.post("/api/routes/generate")
def generate(data: RouteQuery):
    return build_route(data.hours, data.interests, data.lat, data.lng, data.transport)


@app.post("/api/me/routes", status_code=201)
def save_route(data: SavedRoute, user=Depends(require_user), key=Depends(operation_key)):
    for stop in data.stops:
        item(PLACES, stop.place_id)
    return submit("route", data.model_dump(), user, key)


@app.get("/api/me/routes")
def my_routes(user=Depends(require_user)):
    with transaction() as db:
        return [{"id": r["id"], **json.loads(r["payload"])} for r in db.execute(
            "SELECT id, payload FROM submissions WHERE kind='route' AND user_id=? ORDER BY id DESC", (user["id"],))]


@app.post("/api/invest/match")
def match(data: Match):
    out = []
    for site in SITES.values():
        criteria = [(site["area_ha"] >= data.area_ha, "Площадь"), (site["power_mw"] >= data.power_mw, "Электромощность"),
                    (site["status"] == "free", "Свободная площадка")]
        criteria.extend((site[need], {"gas": "Газ", "water": "Вода", "sewage": "Канализация", "railway": "Ж/д"}[need])
                        for need in sorted(data.needs))
        out.append({"site": site, "score": round(100 * sum(ok for ok, _ in criteria) / len(criteria)),
                    "reasons": [label for ok, label in criteria if ok], "misses": [label for ok, label in criteria if not ok]})
    return sorted(out, key=lambda value: -value["score"])


@app.post("/api/invest/applications", status_code=201)
def application(data: Application, user=Depends(require_user), key=Depends(operation_key)):
    if data.site_id is not None:
        item(SITES, data.site_id)
    return submit("investment", data.model_dump(), user, key)


@app.post("/api/places/{identifier}/report", status_code=201)
def report(identifier: int, data: Report, user=Depends(optional_user), key=Depends(operation_key)):
    item(PLACES, identifier)
    return submit("place_report", {**data.model_dump(), "place_id": identifier}, user, key)


@app.post("/api/reviews/{identifier}/complaint", status_code=201)
def complaint(identifier: int, data: Complaint, user=Depends(require_user), key=Depends(operation_key)):
    with transaction() as db:
        row = db.execute("SELECT user_id FROM reviews WHERE id = ?", (identifier,)).fetchone()
    if row is None:
        raise HTTPException(404, "Отзыв не найден")
    if row["user_id"] == user["id"]:
        raise HTTPException(409, "Нельзя пожаловаться на свой отзыв")
    return submit("review_complaint", {"review_id": identifier, "reason": data.reason}, user, key)


@app.post("/api/copyright", status_code=201)
def copyright_claim(data: Copyright, user=Depends(optional_user), key=Depends(operation_key)):
    item(PLACES, data.place_id)
    return submit("copyright", data.model_dump(), user, key)


def count(kind, identifier, key):
    def increment(db):
        db.execute("INSERT INTO counters VALUES (?, ?, 1) ON CONFLICT DO UPDATE SET value = value + 1", (kind, identifier))
        return {"ok": True}

    return write_operation(f"{kind}:{identifier}", key, increment)


@app.post("/api/analytics/event")
def analytics(data: Analytics, key=Depends(operation_key)):
    item(PLACES, data.place_id)
    return count(data.type, data.place_id, key)


@app.post("/api/heritage/stories/{identifier}/listen")
def listen(identifier: int, key=Depends(operation_key)):
    item(STORIES, identifier)
    return count("listen", identifier, key)


@app.post("/api/assistant/chat")
def chat(data: Chat):
    query = data.message.casefold().replace("ё", "е")
    words = set(re.findall(r"[а-яa-z]{3,}", query)) - {"что", "где", "куда", "мне", "можно", "найти", "есть", "про"}
    tags = {"поесть": "кафе", "кофе": "кофейн", "погулять": "парк", "погуляем": "парк", "выставка": "музей"}
    words.update(tags[w] for w in words & tags.keys())

    def rank(entry):
        text = " ".join(str(entry.get(k) or "") for k in ("name", "city", "short", "title", "kind", "description", "tags", "category"))
        text = text.casefold().replace("ё", "е")
        return sum(word in text for word in words)

    places = [p for p in PLACES.values() if p["status"] == "open" and rank(p)]
    places.sort(key=lambda p: (-rank(p), distance((data.lat, data.lng), coords(p)) if data.lat is not None and data.lng is not None else -p["rating"]))
    events = sorted((e for e in EVENTS.values() if local_date(e["end"] or e["start"]) >= datetime.now(LOCAL)), key=lambda e: e["start"])
    if any(stem in query for stem in ("афиш", "событ", "концерт")):
        return {"reply": "Ближайшие события из афиши" if events else "В афише пока нет предстоящих событий", "events": events[:5]}
    if "маршрут" in query:
        route = build_route(3, [], data.lat, data.lng, "walk", places or None)
        return {"reply": "Подобрала места на три часа. Время в пути приблизительное.", "route": route, "places": [s["place"] for s in route["stops"]]}
    return {"reply": "Вот что нашлось в каталоге" if places else "Уточните город, название места или вид досуга",
            "places": places[:6], "suggestions": ["Парки Донецка", "Кофе", "Маршрут на три часа", "Афиша"]}
