import streamlit as st
from google import genai
from google.genai import types
from google.genai.errors import ClientError

# 1. Configuration de la page
st.set_page_config(page_title="Méca-IA | Diagnostic Auto", page_icon="🔧")
st.title("🔧 Méca-IA — Diagnostic Automobile")
st.caption("Décris la panne du véhicule pour obtenir un diagnostic structuré.")

# 2. Instructions système pour guider l'IA
SYSTEM_INSTRUCTION = """
Tu es un expert en diagnostic automobile. Lorsque l'utilisateur décrit une panne ou un symptôme, 
fournis un diagnostic structuré, clair et pédagogique comprenant :
1. Causes probables (classées de la plus fréquente à la moins fréquente)
2. Vérifications simples à effectuer (étape par étape)
3. Niveau d'urgence / sécurité (peut-on rouler ou non ?)
4. Pièces potentiellement à remplacer
"""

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
    st.session_state.messages = []

# 4. Bouton dans la barre latérale pour réinitialiser le diagnostic
with st.sidebar:
    st.header("Options")
    if st.button("Nouveau diagnostic", use_container_width=True):
        st.session_state.messages = []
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
        st.markdown(message["content"])

import time
from google.genai.errors import APIError

# 6. Zone de saisie et envoi du message
if prompt := st.chat_input("Ex : le démarreur tourne difficilement..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        reponse_texte = None
        tentatives = 3

        with st.spinner("Analyse de la panne en cours..."):
            for essai in range(tentatives):
                try:
                    reponse = st.session_state.chat.send_message(prompt)
                    reponse_texte = reponse.text
                    break  # Succès : on sort de la boucle
                except APIError as e:
                    # Si erreur 503 (surcharge) ou 429 (limite de requêtes), on réessaie
                    if e.code in (429, 503) and essai < tentatives - 1:
                        time.sleep(2 * (essai + 1))  # Attente de 2s, puis 4s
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
            st.session_state.messages.append(
                {"role": "assistant", "content": reponse_texte}
            )

        except ClientError as e:
            st.error(f"Erreur API Google GenAI ({e.code}) : {e.message}")
        except Exception as e:
            st.error(f"Une erreur inattendue est survenue : {e}")
