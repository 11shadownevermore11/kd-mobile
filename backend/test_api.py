import base64
import hashlib
import hmac
import os
import time
import uuid
import tempfile
import unittest
from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from backend.catalog import EVENTS, LOCAL, PLACES, PROMOS
from backend.main import app


class MobileApiTest(unittest.TestCase):
    def test_catalog_and_persisted_actions(self):
        with tempfile.TemporaryDirectory() as directory:
            previous = os.environ.get("MOBILE_DB")
            os.environ["MOBILE_DB"] = directory + "/test.sqlite3"
            try:
                with TestClient(app) as client:
                    place = next(iter(PLACES.values()))
                    identifier = place["id"]
                    self.assertEqual(client.get("/health").json()["service"], "kod-mobile")
                    self.assertEqual(len(client.get("/api/sync/bundle").json()["places"]), len(PLACES))
                    self.assertEqual(client.get("/img/hero-main.jpg").status_code, 200)
                    self.assertEqual(client.get("/place/" + place["slug"]).status_code, 200)
                    self.assertEqual(client.get("/api/auth/me").status_code, 401)
                    account = {"email": "mobile@example.org", "password": "sample-passphrase", "name": "Анна"}
                    reg = client.post("/api/auth/register", json=account)
                    self.assertEqual(reg.status_code, 201, reg.text)
                    auth = {"Authorization": "Bearer " + reg.json()["token"]}
                    self.assertEqual(client.post("/api/auth/login", json=account).status_code, 200)
                    self.assertEqual(client.post("/api/me/favorites/sync", headers=auth, json={"ids": [identifier]}).json(), {"ids": [identifier]})
                    result = client.post(f"/api/places/{identifier}/reviews", headers=auth, json={"rating": 5, "text": "Понравилось"})
                    self.assertEqual(result.status_code, 200, result.text)
                    self.assertEqual(client.get(f"/api/places/{identifier}", headers=auth).json()["my_review"]["rating"], 5)
                    self.assertEqual(client.post("/api/checkins", headers=auth, json={"place_id": identifier, "lat": place["lat"], "lng": place["lng"]}).status_code, 200)
                    self.assertEqual(len(client.get("/api/me/passport", headers=auth).json()["stamps"]), 1)
                    self.assertTrue(client.post("/api/routes/generate", json={"hours": 4}).json()["stops"])
                    saved = {"title": "Поездка", "stops": [{"place_id": identifier, "stay_min": 30}]}
                    self.assertEqual(client.post("/api/me/routes", headers=auth, json=saved).status_code, 201)
                    self.assertEqual(client.get("/api/me/routes", headers=auth).json()[0]["title"], "Поездка")
                    self.assertTrue(client.post("/api/invest/match", json={"area_ha": 2, "needs": ["water"]}).json())
                    self.assertEqual(client.post("/api/invest/applications", headers=auth, json={"project": "Мастерская"}).status_code, 201)
                    self.assertTrue(client.post("/api/assistant/chat", json={"message": "Маршрут на три часа"}).json()["route"])
                    report_headers = {"Idempotency-Key": str(uuid.uuid4())}
                    report_data = {"field": "address", "message": "Уточнить адрес"}
                    report = client.post(f"/api/places/{identifier}/report", headers=report_headers, json=report_data)
                    self.assertEqual(report.status_code, 201)
                    self.assertEqual(client.post(f"/api/places/{identifier}/report", headers=report_headers, json=report_data).json(), report.json())
                    end = (datetime.now(LOCAL) + timedelta(days=30)).isoformat()
                    event_id, promo_id = max(EVENTS) + 1, max(PROMOS) + 1
                    EVENTS[event_id] = {"id": event_id, "start": end, "registration": True, "capacity": 2}
                    PROMOS[promo_id] = {"id": promo_id, "place_id": identifier, "discount": 10, "active": True, "valid_until": end, "code": "TEST"}
                    try:
                        self.assertEqual(client.post("/api/bookings", headers=auth, json={"event_id": event_id, "people": 3}).status_code, 409)
                        for _ in range(2):
                            self.assertEqual(client.post("/api/bookings", headers=auth, json={"event_id": event_id, "people": 2}).status_code, 200)
                        self.assertEqual(client.post(f"/api/promos/{promo_id}/activate", headers=auth).json()["discount"], 10)
                        server_state = client.get("/api/sync/bundle").json()
                        self.assertEqual(next(e for e in server_state["events"] if e["id"] == event_id)["booked"], 2)
                    finally:
                        del EVENTS[event_id], PROMOS[promo_id]
                with TestClient(app) as client:
                    self.assertEqual(client.get("/api/me/routes", headers=auth).json()[0]["title"], "Поездка")
                    client.post("/api/auth/logout", headers=auth)
                    self.assertEqual(client.get("/api/auth/me", headers=auth).status_code, 401)
                with TestClient(app) as client:
                    login = client.post("/api/auth/login", json=account)
                    headers = {"Authorization": "Bearer " + login.json()["token"]}
                    secret = client.post("/api/auth/2fa/setup", headers=headers).json()["secret"]
                    key = base64.b32decode(secret)

                    def code(counter):
                        value = hmac.new(key, counter.to_bytes(8, "big"), hashlib.sha1).digest()
                        offset = value[-1] & 15
                        return f"{(int.from_bytes(value[offset:offset + 4], 'big') & 0x7fffffff) % 1000000:06d}"

                    step = int(time.time()) // 30
                    enabled = client.post("/api/auth/2fa/enable", headers=headers, json={"secret": secret, "code": code(step)})
                    self.assertEqual(enabled.status_code, 200, enabled.text)
                    self.assertEqual(client.get("/api/auth/me", headers=headers).status_code, 401)
                    self.assertTrue(client.post("/api/auth/login", json=account).json()["need_totp"])
                    self.assertEqual(client.post("/api/auth/login", json={**account, "totp": code(step)}).status_code, 401)
                    self.assertEqual(client.post("/api/auth/login", json={**account, "totp": code(step + 1)}).status_code, 200)
            finally:
                if previous is None:
                    os.environ.pop("MOBILE_DB", None)
                else:
                    os.environ["MOBILE_DB"] = previous


if __name__ == "__main__":
    unittest.main()
