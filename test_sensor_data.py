"""
Script de test pour simuler l'envoi de donnees capteur au serveur
Utile pour tester le systeme sans ESP32
Version corrigee pour Windows (sans emojis)
"""
import sys
import io
import requests
import time
import json
from datetime import datetime

# Fix encoding pour Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

SERVER_URL = "http://172.20.10.3:8000"
DEVICE_ID = "esp32_01"

def check_server():
    """Verifie si le serveur est accessible"""
    try:
        response = requests.get(f"{SERVER_URL}/docs", timeout=2)
        return response.status_code == 200
    except:
        return False

def send_test_sensor_data():
    """Envoie des donnees de test au serveur"""
    url = f"{SERVER_URL}/sensor/{DEVICE_ID}"
    
    # Donnees de test
    payload = {
        "device_id": DEVICE_ID,
        "ip": "192.168.1.50",  # IP simulee
        "temp": 23.5,  # Temperature simulee
        "hum": 65.0,   # Humidite simulee
        "ts": int(time.time())  # Timestamp actuel
    }
    
    try:
        print(f"Envoi des donnees de test a {url}...")
        print(f"Payload: {json.dumps(payload, indent=2)}")
        
        response = requests.post(url, json=payload, timeout=5)
        response.raise_for_status()
        
        print(f"[OK] Succes! Reponse: {response.json()}")
        return True
    except requests.exceptions.ConnectionError:
        print("[ERREUR] Impossible de se connecter au serveur")
        print("   Assurez-vous que le serveur FastAPI est demarre:")
        print("   uvicorn server:app --reload --host 0.0.0.0 --port 8000")
        return False
    except requests.exceptions.HTTPError as e:
        print(f"[ERREUR] HTTP: {e}")
        print(f"   Reponse: {response.text}")
        return False
    except Exception as e:
        print(f"[ERREUR]: {e}")
        return False

def verify_sensor_data():
    """Verifie que les donnees sont bien stockees"""
    url = f"{SERVER_URL}/sensor/{DEVICE_ID}"
    
    try:
        print(f"\nVerification des donnees a {url}...")
        response = requests.get(url, timeout=5)
        response.raise_for_status()
        
        data = response.json()
        print("[OK] Donnees trouvees:")
        print(json.dumps(data, indent=2))
        return True
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 404:
            print("[ERREUR] Aucune donnee trouvee (404)")
            print("   Les donnees n'ont pas ete enregistrees")
        else:
            print(f"[ERREUR] HTTP: {e}")
        return False
    except Exception as e:
        print(f"[ERREUR]: {e}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("Test d'envoi de donnees capteur au serveur")
    print("=" * 60)
    print()
    
    # Verifier que le serveur est accessible
    if not check_server():
        print("[ERREUR] Le serveur n'est pas accessible")
        print(f"   URL testee: {SERVER_URL}")
        print()
        print("ATTENTION: Assurez-vous que le serveur FastAPI est demarre:")
        print("   uvicorn server:app --reload --host 0.0.0.0 --port 8000")
        sys.exit(1)
    
    print("[OK] Serveur accessible")
    print()
    
    # Envoyer les donnees
    if send_test_sensor_data():
        print()
        # Verifier les donnees
        if verify_sensor_data():
            print()
            print("=" * 60)
            print("[OK] Test termine avec succes!")
            print("   Vous pouvez maintenant utiliser l'interface Sender")
            print("   pour recuperer les donnees du capteur.")
            print("=" * 60)
            sys.exit(0)
        else:
            print()
            print("=" * 60)
            print("ATTENTION: Donnees envoyees mais non verifiables")
            print("=" * 60)
            sys.exit(1)
    else:
        print()
        print("=" * 60)
        print("[ERREUR] Test echoue. Verifiez les erreurs ci-dessus.")
        print("=" * 60)
        sys.exit(1)