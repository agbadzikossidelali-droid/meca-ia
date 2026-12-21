import time
import streamlit as st
from PIL import Image
from google import genai
from google.genai import types
from google.genai.errors import APIError

# 1. Configuration de la page
st.set_page_config(page_title="Méca-IA | Diagnostic Auto", page_icon="🔧", layout="centered")
st.title("🔧 Méca-IA — Diagnostic Automobile")
st.caption("Décris la panne, entre un code OBD2 ou envoie une photo d'un voyant pour obtenir un diagnostic structuré.")

# 2. Instructions système pour guider l'IA (avec indicateur d'urgence visuel + OBD2)
SYSTEM_INSTRUCTION = """
Tu es un expert en diagnostic automobile. Lorsque l'utilisateur décrit une panne, un symptôme, 
un code défaut OBD2 ou envoie une photo (voyant tableau de bord, pièce moteur, fuite), fournis un diagnostic 
structuré, clair et pédagogique.

RÈGLE OBLIGATOIRE : Commence TOUJOURS ta réponse par un bandeau de niveau d'urgence en choisissant 
UNIQUEMENT l'un des trois niveaux suivants selon la gravité réelle :
- 🟢 **NIVEAU D'URGENCE : FAIBLE** — Vous pouvez continuer à rouler normalement, à vérifier lors du prochain entretien.
- 🟠 **NIVEAU D'URGENCE : MOYEN** — À faire contrôler rapidement par un garagiste pour éviter d'aggraver la panne.
- 🔴 **NIVEAU D'URGENCE : URGENT** — Arrêt immédiat conseillé ! Risque de casse moteur grave ou danger pour la sécurité.

Structure ensuite le reste de ta réponse exactement ainsi :
1. **Signification / Diagnostic rapide** (si c'est un code OBD2, donne sa définition officielle exacte)
2. **Causes probables** (classées de la plus fréquente à la moins fréquente)
3. **Vérifications simples à effectuer** (étape par étape)
4. **Pièces potentiellement à remplacer**

Adapte toujours ton analyse aux informations du véhicule fournies (marque, modèle, année, carburant) 
et garde en mémoire l'historique de la conversation.
"""

MESSAGE_ACCUEIL = (
    "Bonjour ! Je suis **Méca-IA**, votre assistant de diagnostic automobile. 🔧\n\n"
    "Renseignez les infos de votre véhicule ou un **code défaut OBD2** dans le menu à gauche, "
    "**choisissez un symptôme rapide** ou **envoyez une photo** d'un voyant."
)

# 3. Initialisation persistante du client et de la session de chat
if "client" not in st.session_state:
    st.session_state.client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

if "chat" not in st.session_state:
    st.session_state.chat = st.session_state.client.chats.create(
        model="gemini-3.5-flash-lite",
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.3,
        ),
    )

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": MESSAGE_ACCUEIL}]

# 4. Barre latérale : Fiche véhicule + Décodeur OBD2 + Analyse photo + Réinitialisation
prompt_obd2 = None

with st.sidebar:
    st.header("🚗 Votre véhicule")
    marque_modele = st.text_input("Marque et modèle", placeholder="Ex : Toyota Corolla, Peugeot 208")
    annee = st.text_input("Année", placeholder="Ex : 2016")
    carburant = st.selectbox("Motorisation", ["Non précisé", "Essence", "Diesel", "Hybride", "Électrique"])

    st.divider()
    st.header("📟 Décodeur code OBD2")
    code_obd2 = st.text_input("Entrez le code défaut", placeholder="Ex : P0300, P0171, P0420").strip().upper()
    if st.button("🔍 Analyser le code OBD2", use_container_width=True):
        if code_obd2:
            prompt_obd2 = f"Analyse complète du code défaut OBD2 : {code_obd2}"
        else:
            st.warning("Veuillez saisir un code OBD2 (ex : P0300).")

    st.divider()
    st.header("📷 Analyser une photo")
    photo_uploadee = st.file_uploader(
        "Voyant, fuite ou pièce moteur",
        type=["jpg", "jpeg", "png", "webp"],
        key="photo_input"
    )
    image_pil = None
    if photo_uploadee is not None:
        image_pil = Image.open(photo_uploadee)
        st.image(image_pil, caption="Photo prête à être analysée", use_container_width=True)

    st.divider()
    if st.button("🔄 Nouveau diagnostic", use_container_width=True):
        st.session_state.messages = [{"role": "assistant", "content": MESSAGE_ACCUEIL}]
        st.session_state.chat = st.session_state.client.chats.create(
            model="gemini-3.5-flash-lite",
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.3,
            ),
        )
        st.rerun()

# 5. Affichage de l'historique de conversation
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        if "image" in message and message["image"] is not None:
            st.image(message["image"], width=250)
        st.markdown(message["content"])

# 6. Boutons de symptômes rapides (affichés au début de la conversation)
prompt_rapide = None
if len(st.session_state.messages) == 1:
    st.markdown("**Symptômes fréquents :**")
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("🔋 Démarreur lent", use_container_width=True):
            prompt_rapide = "Le démarreur tourne difficilement et le moteur peine à se lancer."
    with col2:
        if st.button("⚠️ Voyant moteur", use_container_width=True):
            prompt_rapide = "Le voyant moteur orange est allumé sur mon tableau de bord."
    with col3:
        if st.button("🛑 Bruit au freinage", use_container_width=True):
            prompt_rapide = "J'entends un bruit de frottement métallique quand je freine."

# 7. Zone de saisie et traitement de la demande
prompt_utilisateur = st.chat_input("Ex : fumée blanche à l'échappement, code P0300, perte de puissance...")
prompt_final = prompt_obd2 or prompt_rapide or prompt_utilisateur

if prompt_final:
    # Construire le contexte véhicule s'il a été renseigné
    infos_vehicule = []
    if marque_modele:
        infos_vehicule.append(f"Véhicule : {marque_modele}")
    if annee:
        infos_vehicule.append(f"Année : {annee}")
    if carburant != "Non précisé":
        infos_vehicule.append(f"Carburant : {carburant}")

    texte_envoye_ia = prompt_final
    if infos_vehicule:
        texte_envoye_ia = f"[Contexte : {', '.join(infos_vehicule)}]\nDemande : {prompt_final}"

    # Préparer le contenu (texte seul ou texte + image)
    contenu_ia = [texte_envoye_ia, image_pil] if image_pil is not None else texte_envoye_ia

    # Afficher le message utilisateur dans le chat
    st.session_state.messages.append({
        "role": "user",
        "content": prompt_final,
        "image": image_pil
    })
    with st.chat_message("user"):
        if image_pil is not None:
            st.image(image_pil, width=250)
        st.markdown(prompt_final)

    # Appeler Gemini avec relance automatique en cas de surcharge (503/429)
    with st.chat_message("assistant"):
        reponse_texte = None
        tentatives = 3

        with st.spinner("Analyse mécanique en cours..."):
            for essai in range(tentatives):
                try:
                    reponse = st.session_state.chat.send_message(contenu_ia)
                    reponse_texte = reponse.text
                    break
                except APIError as e:
                    if e.code in (429, 503) and essai < tentatives - 1:
                        time.sleep(2 * (essai + 1))
                    else:
                        st.error(
                            f"Les serveurs sont momentanément surchargés (Erreur {e.code}). "
                            "Veuillez réessayer dans quelques secondes."
                        )
                        break
                except Exception as e:
                    st.error(f"Une erreur inattendue est survenue : {e}")
                    break

        if reponse_texte:
            st.markdown(reponse_texte)
            st.session_state.messages.append({
                "role": "assistant",
                "content": reponse_texte
            })
