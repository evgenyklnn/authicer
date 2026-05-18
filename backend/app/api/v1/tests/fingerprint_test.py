import requests
import jwt
from datetime import datetime, timedelta, timezone

BASE_URL = "http://127.0.0.1:8000"
JWT_SECRET = "a-string-secret-at-least-256-bit...change-me...s-long"
SPA_CLIENT_API_KEY = "test-spa-client-key-for-local-testing-only"

FINGERPRINT = "42343gi323guy23fgo23g23gi"
APP_ID = "test_app"
EMAIL = "test_auto@example.com"
PASSWORD = "1AB23!11111"


r = requests.post(
    f"{BASE_URL}/api/v1/auth/register",
    json={"email": EMAIL, "password": PASSWORD},
)

try:
    user = r.json()
    user_id = user["id"]
    payload = {
        "sub": user_id,
        "email": EMAIL,
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
except Exception:
    r = requests.post(f"{BASE_URL}/api/v1/auth/login", json={"email": EMAIL, "password": PASSWORD})
    user = r.json()
    token = user["access_token"]
    decoded = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    user_id = decoded["sub"]

r = requests.post(
    f"{BASE_URL}/api/v1/me/api-keys",
    headers={"Authorization": f"Bearer {token}"},
    json={"name": "test"},
)
r.raise_for_status()
composite_key = r.json()["api_key"]

rk = requests.get(
    f"{BASE_URL}/api/v1/me/api-keys",
    headers={"Authorization": f"Bearer {token}"},
)
key_id = None
for k in rk.json().get("keys", []):
    if k["name"] == "test":
        key_id = k["id"]
        break
print("KEY_ID", key_id)

# Register device: SPA key + session
r = requests.post(
    f"{BASE_URL}/api/v1/auth/device-register",
    headers={
        "X-Api-Key": SPA_CLIENT_API_KEY,
        "Authorization": f"Bearer {token}",
    },
    json={
        "key_id": key_id,
        "fingerprint": FINGERPRINT,
        "app_id": APP_ID,
        "user_id": user_id,
    },
)
print("REGISTER", r.status_code, r.text)
r.raise_for_status()

# Device login with user API key only
r = requests.post(
    f"{BASE_URL}/api/v1/auth/device-challenge",
    headers={"X-Api-Key": composite_key},
    json={
        "fingerprint": FINGERPRINT,
        "app_id": APP_ID,
        "email": EMAIL,
    },
)
print("CHALLENGE", r.status_code, r.json())
