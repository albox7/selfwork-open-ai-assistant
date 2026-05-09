"""
Entry point Chainlit del chatbot Pippo (ProntoPizza).

Avvio:
    poetry run chainlit run virtual_assistant/__init__.py -w

Il flag -w abilita l'auto-reload sul salvataggio dei file (utile in sviluppo).
"""

import os

import chainlit as cl
from dotenv import load_dotenv

from chat_logic import ChatLogic

# Caricamento variabili d'ambiente dal file .env
load_dotenv()

OPENAI_KEY = os.getenv("OPENAI_KEY")
RESEND_KEY = os.getenv("RESEND_KEY")
ASSISTANT_ID = os.getenv("ASSISTANT_ID")

# Validazione anticipata: se manca una chiave fondamentale, fermati subito
# con un messaggio chiaro, invece di lasciar fallire una chiamata API in seguito.
_missing = [
    name
    for name, value in (
        ("OPENAI_KEY", OPENAI_KEY),
        ("RESEND_KEY", RESEND_KEY),
        ("ASSISTANT_ID", ASSISTANT_ID),
    )
    if not value
]
if _missing:
    raise RuntimeError(
        f"Variabili d'ambiente mancanti: {', '.join(_missing)}. "
        "Verifica il file .env."
    )


@cl.on_chat_start
def on_chat_start():
    """
    Inizializza la sessione di chat creando un'istanza di ChatLogic
    dedicata a questo utente, e salvandola nello user_session di Chainlit.
    """
    cl.user_session.set(
        "chat_logic",
        ChatLogic(
            openai_key=OPENAI_KEY,
            resend_key=RESEND_KEY,
            assistant_id=ASSISTANT_ID,
        ),
    )


@cl.on_message
async def main(message: cl.Message):
    """
    Gestisce ogni messaggio dell'utente:
      1. estrae il testo del messaggio
      2. lo passa a ChatLogic.process_message
      3. invia la risposta dell'assistente nella UI
    """
    user_message = message.content

    chat_logic: ChatLogic = cl.user_session.get("chat_logic")
    response = chat_logic.process_message(user_message)

    if response is None:
        response = (
            "Mi dispiace, c'e' stato un problema nel generare la risposta. "
            "Riprova tra un attimo."
        )

    await cl.Message(author="assistant", content=response).send()
