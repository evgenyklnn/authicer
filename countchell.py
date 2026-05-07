import base64
from cryptography.hazmat.primitives.asymmetric import ed25519

API_SECRET = "CvCUb5+9Y3hx2KUMqRbT0Q4iRfu9APGNBmLXHs7Xu6k="
CHALLENGE = "EcK6gGISmQ5SdFe6aTL4B5LYDLdYoRM9bBjhAB_pasg="

seed = base64.b64decode(API_SECRET)
priv = ed25519.Ed25519PrivateKey.from_private_bytes(seed)
msg = base64.urlsafe_b64decode(CHALLENGE + "=" * (-len(CHALLENGE) % 4))
sig = priv.sign(msg)
print(base64.urlsafe_b64encode(sig).decode().rstrip("="))