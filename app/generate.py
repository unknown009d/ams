import base64
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization

key = ec.generate_private_key(ec.SECP256R1())

priv_raw = key.private_numbers().private_value.to_bytes(32, "big")
private_key = base64.urlsafe_b64encode(priv_raw).rstrip(b"=").decode()

pub_raw = key.public_key().public_bytes(
    encoding=serialization.Encoding.X962,
    format=serialization.PublicFormat.UncompressedPoint,
)
public_key = base64.urlsafe_b64encode(pub_raw).rstrip(b"=").decode()

print("VAPID_PRIVATE_KEY =", private_key)
print("VAPID_PUBLIC_KEY  =", public_key)