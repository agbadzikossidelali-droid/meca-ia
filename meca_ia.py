import os
from google import genai
from google.genai import types

# 1. 
os.environ["GEMINI_API_KEY"] = "COLLE_TA_CLE_API_ICI"

client = genai.Client()

# 2. Le cerveau de ton assistant (tes System Instructions)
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

# 3. Création de la session de discussion avec mémoire
chat = client.chats.create(
    model="gemini-2.5-flash",
    config=types.GenerateContentConfig(
        system_instruction=instructions_mecano,
        temperature=0.2,
    ),
)

print("=== MecaIA : Assistant Diagnostic Auto ===")
print("Décris la panne du véhicule (ou tape 'quitter' pour arrêter).\n")

# 4. Boucle pour discuter en continu
while True:
  question_utilisateur = input("Client / Apprenti > ")

  if question_utilisateur.lower() in ["quitter", "exit", "stop"]:
    print("Fin du diagnostic. Bon courage à l'atelier !")
    break

  print("\nAnalyse en cours...\n")
  reponse = chat.send_message(question_utilisateur)
  print("MecaIA > " + reponse.text)
  print("-" * 50 + "\n")
