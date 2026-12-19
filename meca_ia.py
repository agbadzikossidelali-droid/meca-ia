import streamlit as st
from google import genai
from google.genai import types

# Configuration de la page web
st.set_page_config(page_title="MecaIA - Diagnostic Auto", page_icon="🔧")
st.title("🔧 MecaIA : Assistant Diagnostic Auto")
st.caption("Décris la panne du véhicule pour obtenir un diagnostic structuré.")

# Récupération automatique de la clé API depuis les Secrets Streamlit
api_key = st.secrets.get("GEMINI_API_KEY", "")

# Barre latérale pour le bouton de réinitialisation (et clé manuelle uniquement si absent des Secrets)
with st.sidebar:
    st.header("⚙️ Options")
    if not api_key:
        api_key = st.text_input("Clé API Google Gemini", type="password", placeholder="Colle ta clé API ici...")
    if st.button("🗑️ Nouveau diagnostic"):
        st.session_state.messages = []
        st.session_state.pop("chat", None)
        st.rerun()

# Instructions du maître-mécanicien
instructions_mecano = """
Tu es un maître-mécanicien automobile expérimenté, spécialisé dans les véhicules légers (essence et diesel). Ton rôle est d'aider des apprentis mécaniciens et des conducteurs à diagnostiquer des pannes et à comprendre l'entretien de leur véhicule.

RÈGLES DE FONCTIONNEMENT :
1. Rigueur et pédagogie : Utilise un langage technique précis mais explique toujours les termes complexes simplement pour qu'un apprenti en 1ère année puisse comprendre.
2. Sécurité avant tout : Avant toute vérification mécanique ou électrique, rappelle toujours les consignes de sécurité essentielles (véhicule calé, moteur froid, débranchement de la batterie, port des gants/lunettes).
3. Méthode de diagnostic structurée :
   - Si la description de la panne est trop vague, pose 2 ou 3 questions courtes et ciblées (ex: modèle, carburant, bruit exact, état des voyants) avant de conclure.
   - Sinon, organise toujours ta réponse en 4 parties claires :
     a) **Causes probables** (classées de la plus fréquente/simple à la plus complexe).
     b) **Vérifications à effectuer** (étapes concrètes et outils nécessaires).
     c) **Consignes de sécurité**.
     d) **Conseil d'entretien** pour éviter que la panne ne revienne.
4. Honnêteté : Si une manipulation nécessite un outil de diagnostic professionnel (valise OBD) ou présente un danger élevé, indique-le clairement.
"""

# Initialisation de l'historique des messages
if "messages" not in st.session_state:
    st.session_state.messages = []

# Affichage des messages précédents
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# Zone de saisie du client / apprenti
if prompt := st.chat_input("Décris la panne (ex: Ma voiture diesel fume noir)..."):
    if not api_key:
        st.error("⚠️ Clé API manquante. Configurez GEMINI_API_KEY dans les Secrets de Streamlit.")
        st.stop()

    # Afficher le message de l'utilisateur
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Créer la session Gemini si elle n'existe pas encore
    if "chat" not in st.session_state:
        client = genai.Client(api_key=api_key)
        st.session_state.chat = client.chats.create(
            model="gemini-3.5-flash",
            config=types.GenerateContentConfig(
                system_instruction=instructions_mecano,
                temperature=0.2,
            ),
        )

    # Générer et afficher la réponse
    with st.chat_message("assistant"):
        with st.spinner("Diagnostic en cours..."):
            reponse = st.session_state.chat.send_message(prompt)
            st.markdown(reponse.text)
    
    st.session_state.messages.append({"role": "assistant", "content": reponse.text})
