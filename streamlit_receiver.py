# streamlit_receiver.py
import time, base64, json, streamlit as st, requests, os
from tinyec import registry
import matplotlib.pyplot as plt
from datetime import datetime
import pandas as pd
# optional autorefresh helper (not required)
try:
    from streamlit_autorefresh import st_autorefresh
    HAS_ST_AUTORE = True
except Exception:
    HAS_ST_AUTORE = False

# imports from local modules
from ecc_utils import (
    generate_keypair, 
    elgamal_decrypt, 
    bytes_to_point,
    is_point_on_curve,  # ← AJOUT IMPORTANT
    point_to_bytes
)
from file_store import encrypt_and_store_privkey, load_and_decrypt_privkey, load_pub_file

# Configuration de la page
st.set_page_config(
    page_title="IoT Cryptographie ECC - Récepteur",
    page_icon="📥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS personnalisé pour un design moderne
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(90deg, #f093fb 0%, #f5576c 100%);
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
        border-left: 4px solid #f5576c;
        margin-bottom: 1rem;
    }
    .metric-value {
        font-size: 2rem;
        font-weight: bold;
        color: #f5576c;
    }
    .metric-label {
        font-size: 0.9rem;
        color: #666;
        text-transform: uppercase;
        letter-spacing: 1px;
    }
    .message-card {
        background: white;
        padding: 1.5rem;
        border-radius: 10px;
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
        border-left: 4px solid #f5576c;
        margin: 1rem 0;
    }
    .stButton>button {
        width: 100%;
        background: linear-gradient(90deg, #f093fb 0%, #f5576c 100%);
        color: white;
        border: none;
        padding: 0.75rem 1.5rem;
        border-radius: 8px;
        font-weight: 600;
        transition: all 0.3s;
    }
    .stButton>button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 8px rgba(245, 87, 108, 0.4);
    }
    .info-box {
        background: #f0f2f6;
        padding: 1.5rem;
        border-radius: 10px;
        border-left: 4px solid #f5576c;
        margin: 1rem 0;
    }
    .success-box {
        background: #d4edda;
        padding: 1rem;
        border-radius: 8px;
        border-left: 4px solid #28a745;
        color: #155724;
    }
    .warning-box {
        background: #fff3cd;
        padding: 1rem;
        border-radius: 8px;
        border-left: 4px solid #ffc107;
        color: #856404;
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

# simple safe plot helper
def plot_points_normalized_safe(curve, points, labels=None):
    p = curve.field.p
    xs=[]; ys=[]; labs=[]
    for i, pt in enumerate(points):
        if pt is None: continue
        if not (hasattr(pt,'x') and hasattr(pt,'y')): continue
        x = int(pt.x) % p; y = int(pt.y) % p
        xs.append(x/p); ys.append(y/p)
        labs.append(labels[i] if labels and i < len(labels) else f"P{i}")
    fig, ax = plt.subplots(figsize=(8,6))
    if len(xs)==0:
        ax.text(0.5,0.5,"Aucun point valide à afficher",ha='center',va='center')
        return fig
    ax.scatter(xs, ys, s=100, alpha=0.7, c=['#f5576c', '#f093fb', '#667eea'][:len(xs)])
    for i,(xx,yy) in enumerate(zip(xs,ys)): 
        ax.annotate(labs[i], (xx,yy), fontsize=12, fontweight='bold')
    ax.set_title("Visualisation des Points ECC", fontsize=14, fontweight='bold')
    ax.set_xlabel("x/p", fontsize=12)
    ax.set_ylabel("y/p", fontsize=12)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    return fig

# En-tête principal
st.markdown("""
<div class="main-header">
    <h1>📥 IoT Cryptographie ECC - Récepteur</h1>
    <p>Réception et déchiffrement des données capteur</p>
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
    
    user_id = st.text_input(
        "👤 Votre user_id (destinataire)",
        value="bob",
        help="Votre identifiant utilisateur"
    )
    
    st.markdown("---")
    
    st.subheader("🔑 Gestion des Clés")
    
    # Bouton pour réinitialiser les clés chargées
    if st.button("♻️ Réinitialiser Clés Chargées", use_container_width=True):
        st.session_state.pop('priv', None)
        st.session_state.pop('pub', None)
        st.session_state.pop('curve', None)
        st.session_state.pop('keys_generated', None)
        st.success("🔄 Clés réinitialisées, rechargez-les s'il vous plaît.")
    
    # Génération de clés
    if st.button("🔐 Générer Paire de Clés", use_container_width=True):
        try:
            with st.spinner("Génération des clés..."):
                curve, priv, pub = generate_keypair('secp256r1')
                st.session_state.curve = curve
                st.session_state.priv = priv
                st.session_state.pub = pub
                st.session_state.keys_generated = True
            st.success("✅ Paire de clés générée!")
        except Exception as e:
            st.error(f"❌ Erreur: {str(e)}")
    
    # Affichage des détails des clés
    if 'pub' in st.session_state:
        with st.expander("📋 Détails de la Clé Publique", expanded=False):
            st.write(f"**X:** `{int(st.session_state.pub.x)}`")
            st.write(f"**Y:** `{int(st.session_state.pub.y)}`")
            st.write(f"**Courbe:** {st.session_state.curve.name}")
        
        # Enregistrement de la clé publique sur le serveur
        if st.button("💾 Enregistrer Clé Publique", use_container_width=True):
            try:
                with st.spinner("Enregistrement..."):
                    r = requests.post(server_url.rstrip('/') + "/register", json={
                        "user_id": user_id,
                        "curve": st.session_state.curve.name,
                        "pub_x": int(st.session_state.pub.x),
                        "pub_y": int(st.session_state.pub.y)
                    }, timeout=5)
                    r.raise_for_status()
                st.success("✅ Clé publique enregistrée sur le serveur!")
            except Exception as e:
                st.error(f"❌ Erreur: {str(e)}")
        
        st.markdown("---")
        
        # Sauvegarde de la clé privée
        st.markdown("**💾 Sauvegarder Clé Privée**")
        save_passphrase = st.text_input(
            "Mot de passe (pour chiffrer)",
            type="password",
            key="save_pass",
            help="Mot de passe pour chiffrer la clé privée avant sauvegarde"
        )
        if st.button("💾 Sauvegarder Clé Privée", use_container_width=True):
            if not save_passphrase:
                st.warning("⚠️ Veuillez entrer un mot de passe")
            else:
                try:
                    with st.spinner("Sauvegarde de la clé privée..."):
                        encrypt_and_store_privkey(user_id, st.session_state.priv, save_passphrase)
                    st.success("✅ Clé privée sauvegardée et chiffrée!")
                except Exception as e:
                    st.error(f"❌ Erreur: {str(e)}")
        
        st.markdown("---")
        
        # Chargement de la clé privée
        st.markdown("**📂 Charger Clé Privée**")
        load_passphrase = st.text_input(
            "Mot de passe (pour déchiffrer)",
            type="password",
            key="load_pass",
            help="Mot de passe pour déchiffrer la clé privée sauvegardée"
        )
        if st.button("📂 Charger Clé Privée", use_container_width=True):
            if not load_passphrase:
                st.warning("⚠️ Veuillez entrer le mot de passe")
            else:
                try:
                    with st.spinner("Chargement de la clé privée..."):
                        priv_loaded = load_and_decrypt_privkey(user_id, load_passphrase)
                        # Charger aussi la courbe et la clé publique associées
                        pub_data = load_pub_file(user_id)
                        if pub_data:
                            curve_loaded = registry.get_curve(pub_data['curve'])
                            pub_loaded = bytes_to_point(curve_loaded, pub_data['pub_bytes'])
                            st.session_state.curve = curve_loaded
                            st.session_state.pub = pub_loaded
                        st.session_state.priv = priv_loaded
                        st.session_state.keys_generated = True
                    st.success("✅ Clé privée chargée avec succès!")
                except FileNotFoundError:
                    st.warning("⚠️ Aucune clé privée sauvegardée trouvée")
                except Exception as e:
                    st.error(f"❌ Erreur: {str(e)}")
    
    # Vérifier si une clé privée existe déjà
    priv_path = os.path.join("privs", f"{user_id}.json")
    if os.path.exists(priv_path):
        st.info("ℹ️ Une clé privée sauvegardée existe pour cet utilisateur")
    
    st.markdown("---")
    
    use_clear = st.checkbox(
        "🗑️ Vider inbox après lecture",
        value=False,
        help="Supprime les messages après les avoir lus"
    )
    st.markdown("---")
    # Auto-refresh controls (to poll server without full browser reload)
    auto_refresh = st.checkbox("🔁 Actualisation automatique (polling)", value=False,
                              help="Rafraîchit automatiquement l'inbox toutes les X secondes sans recharger la page")
    refresh_interval = st.number_input("Intervalle (secondes)", min_value=1, max_value=300, value=5, step=1)
    if auto_refresh:
        if HAS_ST_AUTORE:
            # st_autorefresh expects milliseconds
            st_autorefresh(interval=refresh_interval * 1000, key="autorefresh")
        else:
            st.info("Module `streamlit-autorefresh` non installé — installer avec `pip install streamlit-autorefresh` pour activer l'actualisation automatique.`")
    
    st.markdown("---")
    
    if st.button("🔄 Actualiser Messages", use_container_width=True):
        st.rerun()


# Colonnes principales
col1, col2 = st.columns([2, 1])

with col1:
    st.header("📬 Boîte de Réception")
    
    # Récupération des messages
    msgs = []
    if user_id:
        try:
            with st.spinner("Chargement des messages..."):
                r = requests.get(
                    server_url.rstrip('/') + f"/inbox/{user_id}?clear={'true' if use_clear else 'false'}",
                    timeout=5
                )
                r.raise_for_status()
                msgs = r.json().get("messages", [])
        except Exception as e:
            st.warning(f"⚠️ Impossible de récupérer inbox: {str(e)}")
            msgs = []
    
    if msgs:
        st.success(f"📨 {len(msgs)} nouveau(x) message(s) reçu(s)")
        
        for idx, m in enumerate(msgs):
            st.markdown(f"""
            <div class="message-card">
                <h3>📧 Message #{idx + 1}</h3>
            </div>
            """, unsafe_allow_html=True)
            
            col_msg1, col_msg2 = st.columns(2)
            with col_msg1:
                st.write(f"**Expéditeur:** {m.get('from', 'Inconnu')}")
            with col_msg2:
                timestamp = m.get('timestamp', 0)
                dt = datetime.fromtimestamp(timestamp)
                st.write(f"**Date:** {dt.strftime('%Y-%m-%d %H:%M:%S')}")
            
            c1_b64 = m.get("c1_b64")
            payload_b64 = m.get("payload_b64")
            
            try:
                C1 = base64.b64decode(c1_b64)
                payload = base64.b64decode(payload_b64)
                curve = registry.get_curve(m.get("curve"))
            except Exception as e:
                st.error(f"❌ Format de message invalide: {str(e)}")
                continue
            
            # Remplacement : fonction de déchiffrement robuste et diagnostiquer
            def try_decrypt_message(curve, C1, payload):
                """
                Déchiffre un message ElGamal avec validation complète des clés
                """
                
                # Vérification 1: Clé privée présente
                if 'priv' not in st.session_state:
                    st.warning("""
                    ⚠️ **Clé privée manquante**
                    
                    Vous devez d'abord :
                    1. Générer une nouvelle paire de clés, OU
                    2. Charger votre clé privée existante avec le mot de passe
                    
                    Utilisez les boutons dans la barre latérale.
                    """)
                    return None
                
                # Vérification 2: Clé publique et courbe présentes
                if 'pub' not in st.session_state or 'curve' not in st.session_state:
                    st.error("""
                    ❌ **Configuration incomplète**
                    
                    La clé publique ou la courbe est manquante.
                    Veuillez régénérer vos clés.
                    """)
                    return None
                
                # Vérification 3: Compatibilité des courbes
                loaded_curve_name = st.session_state.curve.name.lower()
                message_curve_name = curve.name.lower()
                
                if loaded_curve_name != message_curve_name:
                    st.error(f"""
                    ❌ **Incompatibilité de courbe ECC**
                    
                    - Courbe du message : `{curve.name}`
                    - Votre courbe : `{st.session_state.curve.name}`
                    
                    Les deux doivent être identiques. L'expéditeur et le récepteur
                    doivent utiliser la même courbe (généralement secp256r1).
                    """)
                    return None
                
                # Vérification 4: Validation de la clé (privée correspond à publique)
                try:
                    expected_pub = st.session_state.priv * st.session_state.curve.g
                    
                    # Comparer les coordonnées x et y
                    keys_match = (
                        int(expected_pub.x) == int(st.session_state.pub.x) and
                        int(expected_pub.y) == int(st.session_state.pub.y)
                    )
                    
                    if not keys_match:
                        st.error("""
                        ❌ **Clés incompatibles**
                        
                        La clé privée ne correspond pas à la clé publique.
                        
                        Causes possibles :
                        - Clé privée chargée incorrecte
                        - Clé publique pour un autre utilisateur
                        - Clés corrompues
                        
                        Solution :
                        1. Vérifiez que vous utilisez le bon user_id
                        2. Rechargez la clé privée avec le bon mot de passe
                        3. Ou générez une nouvelle paire de clés
                        """)
                        return None
                        
                except Exception as e:
                    st.error(f"""
                    ❌ **Erreur de validation des clés**
                    
                    Impossible de valider la correspondance clé privée/publique.
                    Erreur technique : {str(e)}
                    """)
                    return None
                
                # Vérification 5: Validation du point C1
                try:
                    C1_point = bytes_to_point(curve, C1)
                    
                    if not is_point_on_curve(curve, C1_point):
                        st.error("""
                        ❌ **Point C1 invalide**
                        
                        Le point C1 du message chiffré n'est pas sur la courbe.
                        Le message est probablement corrompu.
                        """)
                        return None
                        
                except Exception as e:
                    st.error(f"""
                    ❌ **Erreur de décodage C1**
                    
                    Impossible de décoder le point C1 : {str(e)}
                    """)
                    return None
                
                # Déchiffrement
                try:
                    with st.spinner("🔓 Déchiffrement en cours..."):
                        # Utiliser la fonction elgamal_decrypt
                        plaintext_bytes = elgamal_decrypt(
                            curve, 
                            st.session_state.priv, 
                            C1, 
                            payload
                        )
                    
                    # Essayer de parser en JSON
                    try:
                        plaintext_str = plaintext_bytes.decode('utf-8')
                        data_obj = json.loads(plaintext_str)
                        st.success("✅ Message déchiffré avec succès!")
                        return data_obj
                        
                    except json.JSONDecodeError:
                        # Pas du JSON, retourner le texte brut
                        plaintext_str = plaintext_bytes.decode('utf-8', errors='replace')
                        st.success("✅ Message déchiffré avec succès!")
                        return plaintext_str
                        
                except ValueError as ve:
                    st.error(f"""
                    ❌ **Échec du déchiffrement**
                    
                    Erreur de validation : {str(ve)}
                    
                    Causes possibles :
                    - Mauvaise clé privée (ne correspond pas à la clé publique du destinataire)
                    - Message chiffré corrompu
                    - Tag d'authentification invalide
                    """)
                    return None
                    
                except Exception as e:
                    st.error(f"""
                    ❌ **Erreur de déchiffrement**
                    
                    Une erreur inattendue s'est produite : {str(e)}
                    
                    Détails techniques :
                    - Type d'erreur : {type(e).__name__}
                    - Message : {str(e)}
                    """)
                    return None

            # DIAGNOSTIC SUPPLÉMENTAIRE
            # Ajouter cette fonction pour déboguer les problèmes

            def show_key_diagnostic():
                """
                Affiche des informations de diagnostic sur les clés
                """
                st.subheader("🔍 Diagnostic des Clés")
                
                if 'priv' in st.session_state:
                    st.success("✅ Clé privée chargée")
                    try:
                        st.code(f"Longueur: {st.session_state.priv.bit_length()} bits")
                    except Exception:
                        st.code(str(type(st.session_state.priv)))
                else:
                    st.warning("⚠️ Clé privée manquante")
                
                if 'pub' in st.session_state:
                    st.success("✅ Clé publique chargée")
                    st.code(f"X: {int(st.session_state.pub.x)}\nY: {int(st.session_state.pub.y)}")
                else:
                    st.warning("⚠️ Clé publique manquante")
                
                if 'curve' in st.session_state:
                    st.success(f"✅ Courbe: {st.session_state.curve.name}")
                else:
                    st.warning("⚠️ Courbe manquante")
                
                # Vérifier la correspondance
                if all(k in st.session_state for k in ['priv', 'pub', 'curve']):
                    try:
                        expected_pub = st.session_state.priv * st.session_state.curve.g
                        match = (
                            int(expected_pub.x) == int(st.session_state.pub.x) and
                            int(expected_pub.y) == int(st.session_state.pub.y)
                        )
                        
                        if match:
                            st.success("✅ Clé privée et publique correspondent")
                        else:
                            st.error("❌ Clé privée et publique NE correspondent PAS")
                            st.code(f"Publique attendue:\nX: {int(expected_pub.x)}\nY: {int(expected_pub.y)}")
                            st.code(f"Publique actuelle:\nX: {int(st.session_state.pub.x)}\nY: {int(st.session_state.pub.y)}")
                    except Exception as e:
                        st.error(f"❌ Erreur de validation: {str(e)}")
            
            # Existing visualizations
            st.markdown("### 📐 Visualisation ECC")
            try:
                pub_data = load_pub_file(user_id)
                pub_point = None
                if pub_data:
                    pub_curve = registry.get_curve(pub_data['curve'])
                    pub_point = bytes_to_point(pub_curve, pub_data['pub_bytes'])
                c1_point = bytes_to_point(curve, C1)
                fig = plot_points_normalized_safe(curve, [curve.g, pub_point, c1_point], labels=["G (Générateur)", "Pub (Clé Publique)", "C1 (Chiffré)"])
                st.pyplot(fig)
            except Exception as e:
                st.info(f"ℹ️ Visualisation non disponible: {str(e)}")
            
            # Add decrypt button for message
            decrypt_clicked = st.button(f"🔓 Déchiffrer le message #{idx + 1}", key=f"decrypt_btn_{idx}")
            if decrypt_clicked:
                result = try_decrypt_message(curve, C1, payload)
                if result is None:
                    pass  # warning already shown inside function
                elif isinstance(result, dict):
                    st.markdown("### 📊 Données du Capteur Déchiffrées (sur demande)")
                    metric_col1, metric_col2, metric_col3 = st.columns(3)
                    with metric_col1:
                        st.markdown(f"""
                        <div class="metric-card">
                            <div class="metric-label">🌡️ Température</div>
                            <div class="metric-value">{result.get('temp', 'N/A')}°C</div>
                        </div>
                        """, unsafe_allow_html=True)
                    with metric_col2:
                        st.markdown(f"""
                        <div class="metric-card">
                            <div class="metric-label">💧 Humidité</div>
                            <div class="metric-value">{result.get('hum', 'N/A')}%</div>
                        </div>
                        """, unsafe_allow_html=True)
                    with metric_col3:
                        st.markdown(f"""
                        <div class="metric-card">
                            <div class="metric-label">📱 Device</div>
                            <div class="metric-value" style="font-size: 1.2rem;">{result.get('device_id', 'N/A')}</div>
                        </div>
                        """, unsafe_allow_html=True)
                    info_col1, info_col2 = st.columns(2)
                    with info_col1:
                        st.info(f"🌐 **IP ESP32:** {result.get('ip', 'N/A')}")
                    with info_col2:
                        ts = result.get('ts', 0)
                        st.info(f"🕐 **Timestamp:** {datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M:%S')}")
                    with st.expander("📋 Données JSON Complètes", expanded=False):
                        st.json(result)
                else:
                    st.write("**Message déchiffré (non JSON, sur demande):**")
                    st.code(result)
            if idx < len(msgs) - 1:
                st.markdown("---")
    else:
        st.info("📭 Aucun nouveau message dans la boîte de réception")

with col2:
    st.header("ℹ️ Statut")
    
    # Statut des clés
    if st.session_state.get('keys_generated', False):
        st.markdown("""
        <div class="success-box">
            <strong>✅ Clés Générées</strong><br>
            Paire de clés disponible
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div class="info-box">
            <strong>⏳ Clés</strong><br>
            Génération requise
        </div>
        """, unsafe_allow_html=True)
    
    # Statut de la clé publique sur le serveur
    if user_id:
        try:
            r = requests.get(server_url.rstrip('/') + f"/pub/{user_id}", timeout=5)
            if r.status_code == 200:
                st.markdown("""
                <div class="success-box">
                    <strong>✅ Clé Publique</strong><br>
                    Enregistrée sur le serveur
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown("""
                <div class="warning-box">
                    <strong>⚠️ Clé Publique</strong><br>
                    Non enregistrée
                </div>
                """, unsafe_allow_html=True)
        except:
            st.markdown("""
            <div class="info-box">
                <strong>ℹ️ Clé Publique</strong><br>
                Vérification impossible
            </div>
            """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Informations sur la courbe
    if 'curve' in st.session_state:
        st.subheader("📐 Courbe ECC")
        st.info(f"**Courbe:** {st.session_state.curve.name}")
    
    st.markdown("---")
    
    # Instructions
    st.subheader("📖 Instructions")
    st.markdown("""
    1. **Générer** une paire de clés
    2. **Enregistrer** la clé publique
    3. **Recevoir** et déchiffrer les messages
    """)
    
    st.markdown("---")
    
    # Statistiques
    st.subheader("📊 Statistiques")
    if msgs:
        st.metric("Messages reçus", len(msgs))
    else:
        st.metric("Messages reçus", 0)
