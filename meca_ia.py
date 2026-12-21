import time
from datetime import datetime
import streamlit as st
from PIL import Image
from google import genai
from google.genai import types
from google.genai.errors import APIError

# 1. Configuration de la page
st.set_page_config(page_title="Méca-IA | Diagnostic Auto Pro", page_icon="🔧", layout="centered")
# Masquer uniquement l'icône GitHub et les boutons de droite (garde le menu latéral)
st.markdown("""
    <style>
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        .stAppDeployButton {display: none !important;}
        [data-testid="stToolbarActions"] {display: none !important;}
        [data-testid="stDecoration"] {display: none !important;}
    </style>
""", unsafe_allow_html=True)


st.title("🔧 Méca-IA — Diagnostic Automobile")
st.caption("Assistant de diagnostic mécanique : mode Automobiliste ou protocole Expert Atelier.")

# 2. Instructions système dynamiques selon le niveau choisi
def obtenir_instruction_systeme(mode_expert: bool) -> str:
    regle_urgence = """
RÈGLE OBLIGATOIRE : Commence TOUJOURS ta réponse par un bandeau de niveau d'urgence en choisissant 
UNIQUEMENT l'un des trois niveaux suivants selon la gravité réelle :
- 🟢 **NIVEAU D'URGENCE : FAIBLE** — Vous pouvez continuer à rouler normalement, à vérifier lors du prochain entretien.
- 🟠 **NIVEAU D'URGENCE : MOYEN** — À faire contrôler rapidement par un garagiste pour éviter d'aggraver la panne.
- 🔴 **NIVEAU D'URGENCE : URGENT** — Arrêt immédiat conseillé ! Risque de casse moteur grave ou danger pour la sécurité.
"""

    if mode_expert:
        return f"""
Tu es un chef d'atelier et technicien expert en diagnostic automobile. Tu t'adresses à un mécanicien ou un étudiant en mécanique.
Utilise un vocabulaire technique précis et fournis des protocoles de contrôle rigoureux.
{regle_urgence}

Structure ensuite ta réponse exactement ainsi :
1. **Analyse technique & Signification** (si code OBD2, donne l'intitulé exact et le système concerné)
2. **Questions d'affinage (si symptôme trop vague)** (pose 2 à 3 questions techniques ciblées : à froid/à chaud, régime moteur, codes associés, pour isoler la panne)
3. **Causes probables classées par ordre logique de contrôle**
4. **Protocole de mesures & Valeurs de référence** (indique l'outillage requis — multimètre, manomètre, valise, compressiomètre — et les valeurs attendues : tensions en V, résistances en Ω, pressions en bars, signaux capteurs)
5. **Pièces à contrôler / remplacer après validation des tests**

Adapte toujours ton analyse aux informations du véhicule fournies (marque, modèle, année, carburant) et garde en mémoire l'historique.
"""
    else:
        return f"""
Tu es un expert en diagnostic automobile pédagogue qui s'adresse à un automobiliste.
Explique les choses simplement, sans jargon inutile, en mettant l'accent sur la sécurité.
{regle_urgence}

Structure ensuite ta réponse exactement ainsi :
1. **Signification / Diagnostic rapide** (en termes simples)
2. **Causes probables** (classées de la plus fréquente à la moins fréquente)
3. **Vérifications simples à effectuer soi-même** (étape par étape, sans outil complexe)
4. **Pièces potentiellement à remplacer**

Adapte toujours ton analyse aux informations du véhicule fournies (marque, modèle, année, carburant) et garde en mémoire l'historique.
"""

MESSAGE_ACCUEIL = (
    "Bonjour ! Je suis **Méca-IA**, votre assistant de diagnostic automobile. 🔧\n\n"
    "Choisissez votre **mode (Automobiliste ou Atelier)** et renseignez votre véhicule à gauche, "
    "puis **décrivez la panne**, **entrez un code OBD2** ou **envoyez une photo**."
)

# 3. Initialisation persistante du client, du mode et de la session de chat
if "client" not in st.session_state:
    st.session_state.client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])

if "mode_utilisateur" not in st.session_state:
    st.session_state.mode_utilisateur = "Mécanicien / Atelier (Expert)"

if "chat" not in st.session_state:
    est_expert = st.session_state.mode_utilisateur == "Mécanicien / Atelier (Expert)"
    st.session_state.chat = st.session_state.client.chats.create(
        model="gemini-3.5-flash-lite",
        config=types.GenerateContentConfig(
            system_instruction=obtenir_instruction_systeme(est_expert),
            temperature=0.25 if est_expert else 0.3,
        ),
    )

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": MESSAGE_ACCUEIL}]

# Fonction utilitaire pour générer la fiche d'atelier téléchargeable
def generer_fiche_diagnostic(marque: str, annee_veh: str, carb: str, mode: str, historique: list) -> str:
    date_jour = datetime.now().strftime("%d/%m/%Y à %H:%M")
    lignes = [
        "====================================================",
        "          FICHE DE DIAGNOSTIC - MÉCA-IA             ",
        "====================================================",
        f"Date du rapport : {date_jour}",
        f"Profil utilisé   : {mode}",
        f"Véhicule         : {marque if marque else 'Non précisé'}",
        f"Année            : {annee_veh if annee_veh else 'Non précisée'}",
        f"Motorisation     : {carb}",
        "====================================================\n",
    ]
    for msg in historique[1:]:  # Ignore le message d'accueil
        auteur = "DEMANDE / SYMPTÔMES" if msg["role"] == "user" else "RAPPORT MÉCA-IA"
        lignes.append(f"--- {auteur} ---")
        lignes.append(msg["content"])
        lignes.append("\n")
    return "\n".join(lignes)

# 4. Barre latérale : Mode + Fiche véhicule + Décodeur OBD2 + Photo + Export Rapport
prompt_obd2 = None

with st.sidebar:
    st.header("⚙️ Niveau technique")
    nouveau_mode = st.radio(
        "Adapter les réponses pour :",
        ["Mécanicien / Atelier (Expert)", "Automobiliste (Simple)"],
        index=0 if st.session_state.mode_utilisateur == "Mécanicien / Atelier (Expert)" else 1
    )

    # Si l'utilisateur change de mode, on met à jour les consignes de l'IA
    if nouveau_mode != st.session_state.mode_utilisateur:
        st.session_state.mode_utilisateur = nouveau_mode
        est_expert = nouveau_mode == "Mécanicien / Atelier (Expert)"
        st.session_state.chat = st.session_state.client.chats.create(
            model="gemini-3.5-flash-lite",
            config=types.GenerateContentConfig(
                system_instruction=obtenir_instruction_systeme(est_expert),
                temperature=0.25 if est_expert else 0.3,
            ),
        )
        st.toast(f"Mode activé : {nouveau_mode}")

    st.divider()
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

    # Bouton de téléchargement de la fiche dès qu'un diagnostic existe
    if len(st.session_state.messages) > 1:
        st.divider()
        st.header("📄 Fiche d'atelier")
        contenu_rapport = generer_fiche_diagnostic(
            marque_modele, annee, carburant, st.session_state.mode_utilisateur, st.session_state.messages
        )
        nom_fichier = f"Diagnostic_MecaIA_{datetime.now().strftime('%Y%m%d_%H%M')}.txt"
        st.download_button(
            label="📥 Télécharger le rapport",
            data=contenu_rapport,
            file_name=nom_fichier,
            mime="text/plain",
            use_container_width=True,
        )

    st.divider()
    if st.button("🔄 Nouveau diagnostic", use_container_width=True):
        st.session_state.messages = [{"role": "assistant", "content": MESSAGE_ACCUEIL}]
        est_expert = st.session_state.mode_utilisateur == "Mécanicien / Atelier (Expert)"
        st.session_state.chat = st.session_state.client.chats.create(
            model="gemini-3.5-flash-lite",
            config=types.GenerateContentConfig(
                system_instruction=obtenir_instruction_systeme(est_expert),
                temperature=0.25 if est_expert else 0.3,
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
prompt_utilisateur = st.chat_input("Décris le symptôme, les mesures relevées ou pose une question...")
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

        with st.spinner("Analyse technique en cours..."):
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
            st.rerun()
