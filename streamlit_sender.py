# streamlit_sender.py
import streamlit as st, base64, requests, json
from tinyec import registry
from ecc_utils import elgamal_encrypt, bytes_to_point
from datetime import datetime

# Configuration de la page
st.set_page_config(
    page_title="IoT Cryptographie ECC - Expéditeur",
    page_icon="🔐",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS personnalisé pour un design moderne
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        padding: 2rem;
        border-radius: 10px;
        color: white;
        text-align: center;
        margin-bottom: 2rem;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    }
    .main-header h1 {
        color: white;
        margin: 0;
        font-size: 2.5rem;
    }
    .main-header p {
        color: rgba(255, 255, 255, 0.9);
        margin: 0.5rem 0 0 0;
        font-size: 1.1rem;
    }
    .metric-card {
        background: white;
        padding: 1.5rem;
        border-radius: 10px;
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
        border-left: 4px solid #667eea;
        margin-bottom: 1rem;
    }
    .metric-value {
        font-size: 2rem;
        font-weight: bold;
        color: #667eea;
    }
    .metric-label {
        font-size: 0.9rem;
        color: #666;
        text-transform: uppercase;
        letter-spacing: 1px;
    }
    .stButton>button {
        width: 100%;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        color: white;
        border: none;
        padding: 0.75rem 1.5rem;
        border-radius: 8px;
        font-weight: 600;
        transition: all 0.3s;
    }
    .stButton>button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 8px rgba(102, 126, 234, 0.4);
    }
    .info-box {
        background: #f0f2f6;
        padding: 1.5rem;
        border-radius: 10px;
        border-left: 4px solid #667eea;
        margin: 1rem 0;
    }
    .success-box {
        background: #d4edda;
        padding: 1rem;
        border-radius: 8px;
        border-left: 4px solid #28a745;
        color: #155724;
    }
    .error-box {
        background: #f8d7da;
        padding: 1rem;
        border-radius: 8px;
        border-left: 4px solid #dc3545;
        color: #721c24;
    }
</style>
""", unsafe_allow_html=True)

# En-tête principal
st.markdown("""
<div class="main-header">
    <h1>🔐 IoT Cryptographie ECC - Expéditeur</h1>
    <p>Application de la cryptographie dans l'IoT (capteurs + ECC)</p>
</div>
""", unsafe_allow_html=True)

# Sidebar pour la configuration
with st.sidebar:
    st.header("⚙️ Configuration")
    st.markdown("---")
    
    server_url = st.text_input(
        "🌐 URL du Serveur",
        value="http://172.20.10.3:8000",
        help="Adresse du serveur FastAPI"
    )
    
    st.markdown("---")
    
    st.subheader("👤 Identifiants")
    from_user = st.text_input(
        "Expéditeur (user_id)",
        value="alice",
        help="Votre identifiant utilisateur"
    )
    to_user = st.text_input(
        "Destinataire (user_id)",
        value="bob",
        help="Identifiant du destinataire"
    )
    
    st.markdown("---")
    
    st.subheader("📱 Capteur ESP32")
    device = st.text_input(
        "Device ID",
        value="esp32_01",
        help="Identifiant de votre ESP32"
    )
    
    esp32_ip = st.text_input(
        "🌐 Adresse IP ESP32",
        value="172.20.10.8",
        placeholder="172.20.10.8",
        help="Adresse IP affichée dans le moniteur série Arduino"
    )
    
    if esp32_ip:
        st.info(f"📡 ESP32 détecté: {esp32_ip}")

# Colonnes principales
col1, col2 = st.columns([2, 1])

with col1:
    st.header("📊 Données du Capteur")
    
    # Section pour récupérer les données du capteur
    col1a, col1b = st.columns(2)
    
    # Bouton pour tester avec des données simulées
    if st.button("🧪 Créer Données de Test", use_container_width=True, help="Crée des données de test si l'ESP32 n'est pas disponible"):
        try:
            import subprocess
            import sys
            with st.spinner("Création de données de test..."):
                result = subprocess.run([sys.executable, "test_sensor_data.py"], 
                                      capture_output=True, text=True, timeout=10)
                if result.returncode == 0:
                    st.success("✅ Données de test créées avec succès!")
                    st.info("Vous pouvez maintenant récupérer les données du capteur")
                    st.rerun()
                else:
                    st.error(f"❌ Erreur: {result.stderr}")
        except FileNotFoundError:
            st.error("❌ Fichier test_sensor_data.py non trouvé")
        except Exception as e:
            st.error(f"❌ Erreur: {str(e)}")
    
    with col1a:
        if st.button("🔄 Récupérer Données Capteur", use_container_width=True):
            try:
                with st.spinner("Connexion au serveur..."):
                    r = requests.get(server_url.rstrip('/') + f"/sensor/{device}", timeout=5)
                    r.raise_for_status()
                    sensor = r.json()
                    st.session_state.sensor_data = sensor
                    st.session_state.sensor_loaded = True
                    st.success("✅ Données capteur récupérées avec succès!")
            except requests.exceptions.ConnectionError:
                st.error("❌ Erreur de connexion au serveur")
                st.warning("⚠️ Assurez-vous que le serveur FastAPI est démarré:")
                st.code("uvicorn server:app --reload --host 0.0.0.0 --port 8000")
                st.session_state.sensor_loaded = False
            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 404:
                    st.error(f"❌ Erreur 404: Aucune donnée trouvée pour '{device}'")
                    st.warning("""
                    ⚠️ **Le capteur n'a pas encore envoyé de données au serveur.**
                    
                    **Solutions possibles :**
                    1. **Vérifiez que l'ESP32 est connecté et fonctionne**
                       - Ouvrez le moniteur série Arduino
                       - Vérifiez que l'ESP32 est connecté au WiFi
                       - Vérifiez que les données sont envoyées (toutes les 5 secondes)
                    
                    2. **Testez avec des données simulées**
                       - Exécutez le script de test : `python test_sensor_data.py`
                       - Cela créera des données de test dans le serveur
                    
                    3. **Vérifiez la configuration de l'ESP32**
                       - L'URL du serveur doit être correcte dans le code Arduino
                       - Le Device ID doit correspondre : `{device}`
                       - L'ESP32 et le serveur doivent être sur le même réseau
                    """)
                else:
                    st.error(f"❌ Erreur HTTP {e.response.status_code}: {str(e)}")
                st.session_state.sensor_loaded = False
            except Exception as e:
                st.error(f"❌ Erreur: {str(e)}")
                st.session_state.sensor_loaded = False
    
    with col1b:
        if st.button("🔑 Récupérer Clé Publique", use_container_width=True):
            try:
                with st.spinner("Récupération de la clé publique..."):
                    r = requests.get(server_url.rstrip('/') + f"/pub/{to_user}", timeout=5)
                    r.raise_for_status()
                    j = r.json()
                    pub_raw = base64.b64decode(j['pub_b64'])
                    curve = registry.get_curve(j['curve'])
                    pub = bytes_to_point(curve, pub_raw)
                    st.session_state.dest_curve = curve
                    st.session_state.dest_pub = pub
                    st.session_state.pub_loaded = True
                    st.success("✅ Clé publique récupérée!")
            except Exception as e:
                st.error(f"❌ Erreur: {str(e)}")
                st.session_state.pub_loaded = False
    
    # Affichage des données du capteur
    if 'sensor_data' in st.session_state and st.session_state.get('sensor_loaded', False):
        sensor = st.session_state.sensor_data
        
        st.markdown("### 📈 Mesures en Temps Réel")
        
        # Métriques pour température et humidité
        metric_col1, metric_col2, metric_col3 = st.columns(3)
        
        with metric_col1:
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">🌡️ Température</div>
                <div class="metric-value">{sensor.get('temp', 'N/A')}°C</div>
            </div>
            """, unsafe_allow_html=True)
        
        with metric_col2:
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">💧 Humidité</div>
                <div class="metric-value">{sensor.get('hum', 'N/A')}%</div>
            </div>
            """, unsafe_allow_html=True)
        
        with metric_col3:
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-label">📱 Device IP</div>
                <div class="metric-value" style="font-size: 1.2rem;">{sensor.get('ip', 'N/A')}</div>
            </div>
            """, unsafe_allow_html=True)
        
        # Informations détaillées
        with st.expander("📋 Détails des Données", expanded=False):
            st.json(sensor)
    
    st.markdown("---")
    
    # Section chiffrement et envoi
    st.header("🔒 Chiffrement et Envoi")
    
    if st.button("🚀 Chiffrer et Envoyer", use_container_width=True, type="primary"):
        try:
            if 'sensor_data' not in st.session_state or not st.session_state.get('sensor_loaded', False):
                st.warning("⚠️ Veuillez d'abord récupérer les données du capteur")
            elif 'dest_pub' not in st.session_state or not st.session_state.get('pub_loaded', False):
                st.warning("⚠️ Veuillez d'abord récupérer la clé publique du destinataire")
            else:
                with st.spinner("Chiffrement en cours..."):
                    sensor = st.session_state.sensor_data
                    payload_bytes = json.dumps(sensor).encode('utf-8')
                    c1, enc = elgamal_encrypt(st.session_state.dest_curve, st.session_state.dest_pub, payload_bytes)
                    c1_b64 = base64.b64encode(c1).decode()
                    enc_b64 = base64.b64encode(enc).decode()
                    
                    with st.spinner("Envoi au serveur..."):
                        r2 = requests.post(server_url.rstrip('/') + "/send", json={
                            "from_user": from_user,
                            "to_user": to_user,
                            "c1_b64": c1_b64,
                            "payload_b64": enc_b64,
                            "curve": st.session_state.dest_curve.name
                        }, timeout=5)
                        r2.raise_for_status()
                    
                    st.success("✅ Données chiffrées et envoyées avec succès!")
                    st.info(f"📬 Message envoyé à {to_user} à {datetime.now().strftime('%H:%M:%S')}")
        except Exception as e:
            st.error(f"❌ Erreur: {str(e)}")

with col2:
    st.header("ℹ️ Statut")
    
    # Statut de la clé publique
    if st.session_state.get('pub_loaded', False):
        st.markdown("""
        <div class="success-box">
            <strong>✅ Clé Publique</strong><br>
            Chargée et prête
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div class="info-box">
            <strong>⏳ Clé Publique</strong><br>
            En attente de chargement
        </div>
        """, unsafe_allow_html=True)
    
    # Statut des données capteur
    if st.session_state.get('sensor_loaded', False):
        st.markdown("""
        <div class="success-box">
            <strong>✅ Données Capteur</strong><br>
            Disponibles
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div class="info-box">
            <strong>⏳ Données Capteur</strong><br>
            En attente de chargement
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Informations sur la courbe
    if 'dest_curve' in st.session_state:
        st.subheader("📐 Courbe ECC")
        st.info(f"**Courbe:** {st.session_state.dest_curve.name}")
    
    st.markdown("---")
    
    # Instructions
    st.subheader("📖 Instructions")
    st.markdown("""
    1. **Récupérer les données** du capteur ESP32
    2. **Récupérer la clé publique** du destinataire
    3. **Chiffrer et envoyer** les données
    """)
