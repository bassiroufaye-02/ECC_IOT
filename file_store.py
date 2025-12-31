# file_store.py
import os, json, base64, time
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from Crypto.Protocol.KDF import PBKDF2
import hashlib
from Crypto.Hash import SHA256

PUB_DIR = "pubs"
INBOX_DIR = "inbox"
PRIV_DIR = "privs"
SENS_DIR = "sensors"
os.makedirs(PUB_DIR, exist_ok=True)
os.makedirs(INBOX_DIR, exist_ok=True)
os.makedirs(PRIV_DIR, exist_ok=True)
os.makedirs(SENS_DIR, exist_ok=True)

def atomic_write(path, data_bytes):
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data_bytes); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)
    try: os.chmod(path, 0o600)
    except Exception: pass

def atomic_write_text(path, text):
    atomic_write(path, text.encode("utf-8"))

def save_pub_file(user_id: str, curve_name: str, pub_bytes: bytes):
    path = os.path.join(PUB_DIR, f"{user_id}.json")
    data = {"curve": curve_name, "pub_b64": base64.b64encode(pub_bytes).decode(), "revoked": False, "updated": int(time.time())}
    atomic_write_text(path, json.dumps(data, indent=2))

def load_pub_file(user_id: str):
    path = os.path.join(PUB_DIR, f"{user_id}.json")
    if not os.path.exists(path): return None
    with open(path, "r", encoding="utf-8") as f: data = json.load(f)
    data["pub_bytes"] = base64.b64decode(data["pub_b64"]); return data

def push_inbox(user_id: str, message_obj: dict):
    path = os.path.join(INBOX_DIR, f"{user_id}.json")
    msgs = []
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f: msgs = json.load(f)
        except Exception:
            msgs = []
    msgs.append(message_obj)
    atomic_write_text(path, json.dumps(msgs, indent=2))

def read_inbox(user_id: str, clear: bool = False):
    path = os.path.join(INBOX_DIR, f"{user_id}.json")
    if not os.path.exists(path): return []
    with open(path, "r", encoding="utf-8") as f:
        try: msgs = json.load(f)
        except Exception: msgs = []
    if clear: atomic_write_text(path, json.dumps([], indent=2))
    return msgs

def encrypt_and_store_privkey(user_id: str, priv_int: int, passphrase: str, kdf_iters: int = 200_000):
    path = os.path.join(PRIV_DIR, f"{user_id}.json")
    priv_bytes = priv_int.to_bytes((priv_int.bit_length()+7)//8 or 1, 'big')
    salt = get_random_bytes(16)
    key = PBKDF2(passphrase.encode('utf-8'), salt, dkLen=32, count=kdf_iters, hmac_hash_module=SHA256)
    cipher = AES.new(key, AES.MODE_GCM)
    ct, tag = cipher.encrypt_and_digest(priv_bytes)
    data = {
        "salt": base64.b64encode(salt).decode(),
        "nonce": base64.b64encode(cipher.nonce).decode(),
        "tag": base64.b64encode(tag).decode(),
        "ct": base64.b64encode(ct).decode(),
        "kdf_iters": kdf_iters,
    }
    atomic_write_text(path, json.dumps(data, indent=2))

def load_and_decrypt_privkey(user_id: str, passphrase: str):
    path = os.path.join(PRIV_DIR, f"{user_id}.json")
    if not os.path.exists(path):
        raise FileNotFoundError("Private key not found")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    salt = base64.b64decode(data["salt"])
    nonce = base64.b64decode(data["nonce"])
    tag = base64.b64decode(data["tag"])
    ct = base64.b64decode(data["ct"])
    kdf_iters = int(data.get("kdf_iters", 200_000))
    key = PBKDF2(passphrase.encode('utf-8'), salt, dkLen=32, count=kdf_iters, hmac_hash_module=SHA256)
    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
    priv_bytes = cipher.decrypt_and_verify(ct, tag)
    return int.from_bytes(priv_bytes, 'big')

def save_sensor(device_id: str, sensor_obj: dict):
    path = os.path.join(SENS_DIR, f"{device_id}.json")
    atomic_write_text(path, json.dumps(sensor_obj, indent=2))

def load_sensor(device_id: str):
    path = os.path.join(SENS_DIR, f"{device_id}.json")
    if not os.path.exists(path): return None
    with open(path, "r", encoding="utf-8") as f:
        try: return json.load(f)
        except Exception: return None
