# ecc_utils.py
from tinyec import registry
from tinyec.ec import Point
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
import hashlib, hmac

def hkdf_extract(salt: bytes, ikm: bytes, hashmod=hashlib.sha256):
    if not salt:
        salt = b'\x00' * hashmod().digest_size
    return hmac.new(salt, ikm, hashmod).digest()

def hkdf_expand(prk: bytes, info: bytes, length: int, hashmod=hashlib.sha256):
    hash_len = hashmod().digest_size
    n = (length + hash_len - 1) // hash_len
    okm = b''; t = b''
    for i in range(1, n+1):
        t = hmac.new(prk, t + info + bytes([i]), hashmod).digest()
        okm += t
    return okm[:length]

def hkdf(ikm: bytes, length: int = 32, salt: bytes = b'', info: bytes = b'ec-elgamal-v1'):
    prk = hkdf_extract(salt, ikm)
    return hkdf_expand(prk, info, length)

def point_to_bytes(point: Point) -> bytes:
    if point is None: return b'None'
    x = int(point.x); y = int(point.y)
    xb = x.to_bytes((x.bit_length()+7)//8 or 1, 'big')
    yb = y.to_bytes((y.bit_length()+7)//8 or 1, 'big')
    return len(xb).to_bytes(2,'big') + len(yb).to_bytes(2,'big') + xb + yb

def bytes_to_point(curve, b: bytes) -> Point:
    if b == b'None': return None
    lx = int.from_bytes(b[0:2],'big'); ly = int.from_bytes(b[2:4],'big')
    x = int.from_bytes(b[4:4+lx],'big'); y = int.from_bytes(b[4+lx:4+lx+ly],'big')
    return Point(curve, x, y)

def is_point_on_curve(curve, point: Point) -> bool:
    if point is None: return False
    p = curve.field.p
    lhs = (point.y * point.y) % p
    rhs = (point.x**3 + curve.a * point.x + curve.b) % p
    return lhs == rhs

def aes_gcm_encrypt(key: bytes, plaintext: bytes) -> bytes:
    nonce = get_random_bytes(12)
    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
    ct, tag = cipher.encrypt_and_digest(plaintext)
    return nonce + tag + ct

def aes_gcm_decrypt(key: bytes, payload: bytes) -> bytes:
    if len(payload) < 28:
        raise ValueError("Payload too short")
    nonce = payload[:12]; tag = payload[12:28]; ct = payload[28:]
    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
    return cipher.decrypt_and_verify(ct, tag)

def generate_keypair(curve_name='secp256r1'):
    curve = registry.get_curve(curve_name)
    priv = int.from_bytes(get_random_bytes(32), 'big') % curve.field.n
    if priv == 0: priv = 1
    pub = priv * curve.g
    return curve, priv, pub

def derive_key_from_point(point: Point, length=32, salt=b'', info=b'ec-elgamal-v1'):
    xb = int(point.x).to_bytes((point.x.bit_length()+7)//8 or 1,'big')
    yb = int(point.y).to_bytes((point.y.bit_length()+7)//8 or 1,'big')
    ikm = xb + yb
    return hkdf(ikm, length, salt=salt, info=info)

def elgamal_encrypt(curve, pubkey: Point, plaintext: bytes):
    if not is_point_on_curve(curve, pubkey):
        raise ValueError("Destination public key not on curve")
    k = int.from_bytes(get_random_bytes(32),'big') % curve.field.n
    if k == 0: k = 1
    C1 = k * curve.g
    S = k * pubkey
    key = derive_key_from_point(S, 32)
    payload = aes_gcm_encrypt(key, plaintext)
    return point_to_bytes(C1), payload

def elgamal_decrypt(curve, privkey: int, C1_bytes: bytes, payload: bytes):
    C1 = bytes_to_point(curve, C1_bytes)
    if not is_point_on_curve(curve, C1):
        raise ValueError("C1 is not on curve")
    S = privkey * C1
    key = derive_key_from_point(S, 32)
    return aes_gcm_decrypt(key, payload)
