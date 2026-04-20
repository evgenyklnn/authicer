import requests
import base64
import jwt
from datetime import datetime, timedelta, timezone
from cryptography.hazmat.primitives.asymmetric import ed25519

BASE_URL = "http://127.0.0.1:8000"
JWT_SECRET = "a-string-secret-at-least-256-bit...change-me...s-long"

FINGERPRINT = "42343gi323guy23fgo23g23gi"
APP_ID = "test_app"
EMAIL = "test_auto@example.com"
PASSWORD = "1AB23!11111"


# -----------------------------
# 1. REGISTER USER
# -----------------------------
r = requests.post(f"{BASE_URL}/api/v1/auth/register", json={
    "email": EMAIL,
    "password": PASSWORD
})

try:
    user = r.json()
    print(user)
    user_id = user["id"]

    print("USER:", user)
    payload = {
        "sub": user_id,
        "email": EMAIL,
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())
    }

    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    print("JWT:", token)
except:
    r = requests.post(f"{BASE_URL}/api/v1/auth/login", json={
        "email": EMAIL,
        "password": PASSWORD
    })
    user = r.json()
    print(user)
    token = user["access_token"]
    decoded = jwt.decode(
        token,
        JWT_SECRET,
        algorithms=["HS256"]
    )

    user_id = decoded["sub"]

# -----------------------------
# 3. CREATE API KEY
# -----------------------------
r = requests.post(
    f"{BASE_URL}/api/v1/me/api-keys",
    headers={"Authorization": f"Bearer {token}"},
    json={"name": "test"}
)

api_key = r.json()["key"]
secret_key = r.json()["secret_key"]

key_id = api_key["id"]
print("API KEY:", api_key)


# -----------------------------
# 4. DEVICE REGISTER
# -----------------------------
r = requests.post(
    f"{BASE_URL}/api/v1/auth/device-register",
    json={
        "key_id": key_id,
        "fingerprint": FINGERPRINT,
        "app_id": APP_ID,
        "user_id": user_id
    }
)

device = r.json()
device_id = device["device_id"]
challenge_b64 = device["challenge"]

print("DEVICE:", device)


# -----------------------------
# 5. SIGN CHALLENGE
# -----------------------------
seed = base64.b64decode(secret_key)
challenge = base64.urlsafe_b64decode(challenge_b64)

private_key = ed25519.Ed25519PrivateKey.from_private_bytes(seed)
signature = private_key.sign(challenge)
signature_b64 = base64.urlsafe_b64encode(signature).decode()

print("SIGNATURE:", signature_b64)


# -----------------------------
# 6. VERIFY DEVICE
# -----------------------------
r = requests.post(
    f"{BASE_URL}/api/v1/auth/device-verify",
    json={
        "device_id": device_id,
        "signature": signature_b64
    }
)

verify_resp = r.json()
print("VERIFY:", verify_resp)

access_token = verify_resp["token"]


# -----------------------------
# 7. GET API KEYS
# -----------------------------
r = requests.get(
    f"{BASE_URL}/api/v1/me/api-keys",
    headers={"Authorization": f"Bearer {access_token}"}
)

print("API KEYS:", r.json())


# -----------------------------
# 8. DEVICE CHALLENGE AGAIN
# -----------------------------
r = requests.post(
    f"{BASE_URL}/api/v1/auth/device-challenge",
    json={
        "fingerprint": FINGERPRINT,
        "app_id": APP_ID
    }
)

print("DEVICE CHALLENGE:", r.json())