# server.py
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from tinyec import registry
from ecc_utils import point_to_bytes, bytes_to_point, is_point_on_curve
from file_store import save_pub_file, load_pub_file, push_inbox, read_inbox, save_sensor, load_sensor
import time, base64

app = FastAPI(title="ECC Server (file-based)")

class RegisterReq(BaseModel):
    user_id: str; curve: str; pub_x: int; pub_y: int

class SendReq(BaseModel):
    from_user: str; to_user: str; c1_b64: str; payload_b64: str; curve: str

class SensorReq(BaseModel):
    device_id: str; ip: str; temp: float; hum: float; ts: int

@app.post("/register")
def register(req: RegisterReq):
    """
    Enregistre un nouvel utilisateur avec sa clé publique ECC.

    Cette fonction valide la courbe elliptique et le point public fourni,
    puis sauvegarde la clé publique dans le système de fichiers.
    - HTTPException : Si la courbe ou le point est invalide, ou si le point n'est pas sur la courbe.
    """
    try:
        curve = registry.get_curve(req.curve)
        from tinyec.ec import Point
        pub = Point(curve, req.pub_x, req.pub_y)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid curve or point")
    if not is_point_on_curve(curve, pub):
        raise HTTPException(status_code=400, detail="Point not on curve")
    raw = point_to_bytes(pub)
    save_pub_file(req.user_id, req.curve, raw)
    return {"status":"ok","user_id":req.user_id}

@app.get("/pub/{user_id}")
def get_pub(user_id: str):
    """
    Récupère la clé publique d'un utilisateur.

    Cette fonction charge la clé publique sauvegardée pour l'utilisateur spécifié.

    - HTTPException : Si l'utilisateur n'est pas trouvé.
    """
    data = load_pub_file(user_id)
    if not data: raise HTTPException(status_code=404, detail="Not found")
    return {"curve": data["curve"], "pub_b64": data["pub_b64"], "revoked": data.get("revoked", False)}

@app.post("/send")
def send_message(req: SendReq):
    """
    Envoie un message chiffré à un autre utilisateur.

    Cette fonction valide le destinataire et les données base64, puis ajoute le message
    à la boîte de réception du destinataire.
    - HTTPException : Si le destinataire n'est pas trouvé ou si les données base64 sont invalides.
    """
    dest = load_pub_file(req.to_user)
    if not dest: raise HTTPException(status_code=404, detail="Recipient not found")
    try:
        _ = base64.b64decode(req.c1_b64); _ = base64.b64decode(req.payload_b64)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64")
    msg = {"id": int(time.time()*1000), "from": req.from_user, "curve": req.curve,
           "c1_b64": req.c1_b64, "payload_b64": req.payload_b64, "timestamp": int(time.time())}
    push_inbox(req.to_user, msg)
    return {"status":"ok","to":req.to_user}

@app.get("/inbox/{user_id}")
def get_inbox(user_id: str, clear: bool = Query(False)):
    """
    Récupère les messages de la boîte de réception d'un utilisateur.

    Cette fonction lit les messages de la boîte de réception et peut les effacer si demandé.

    """
    msgs = read_inbox(user_id, clear=clear)
    return {"messages": msgs, "count": len(msgs)}

@app.post("/sensor/{device_id}")
def post_sensor(device_id: str, payload: SensorReq):
    """
    Enregistre les données d'un capteur pour un dispositif.

    Cette fonction sauvegarde les données de température, humidité, etc., pour un capteur spécifique.

    """
    obj = {"device_id": payload.device_id, "ip": payload.ip, "temp": payload.temp, "hum": payload.hum, "ts": payload.ts}
    save_sensor(device_id, obj)
    return {"status":"ok","device":device_id}

@app.get("/sensor/{device_id}")
def get_sensor(device_id: str):
    """
    Récupère les dernières données d'un capteur.

    Cette fonction charge les données sauvegardées pour le dispositif spécifié.

    - HTTPException : Si aucune donnée n'est trouvée.
    """
    s = load_sensor(device_id)
    if not s: raise HTTPException(status_code=404, detail="No data")
    return s
