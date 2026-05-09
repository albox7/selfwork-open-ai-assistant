"""
Script di inizializzazione dell'Assistant OpenAI per ProntoPizza.

Da eseguire UNA SOLA VOLTA per creare Pippo, l'assistente virtuale.
Lo script:
  1. Crea un Assistant su OpenAI con istruzioni e tool dedicati
  2. Crea un Vector Store e ci carica i file della knowledge base (kb/)
  3. Collega il Vector Store all'Assistant
  4. Stampa l'ASSISTANT_ID, da copiare nel file .env

Esecuzione:
    poetry run python virtual_assistant/create_assistant.py
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

# Carica le variabili d'ambiente dal file .env (in particolare OPENAI_KEY).
# ATTENZIONE: il file .env non deve MAI essere committato su Git.
load_dotenv()

# Recupera la chiave API e inizializza il client OpenAI
OPENAI_KEY = os.getenv("OPENAI_KEY")
if not OPENAI_KEY:
    raise RuntimeError(
        "OPENAI_KEY non trovata. Verifica di avere un file .env con OPENAI_KEY=..."
    )

client = OpenAI(api_key=OPENAI_KEY)

# Path della knowledge base (calcolato in modo robusto rispetto alla root del progetto,
# così lo script funziona indipendentemente dalla directory corrente).
PROJECT_ROOT = Path(__file__).resolve().parent.parent
KB_DIR = PROJECT_ROOT / "kb"
KB_FILES = [KB_DIR / "Info.txt", KB_DIR / "more_info.txt"]


# Definizione dei tool disponibili per l'Assistant.
# - "function" send_email: l'AI puo' chiamarla quando il cliente fornisce un'email
# - "file_search": ricerca semantica nella knowledge base (RAG)
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "send_email",
            "description": (
                "Invia al potenziale cliente un'email di benvenuto con il codice "
                "sconto del 10% sul primo ordine, quando il cliente fornisce il "
                "proprio indirizzo email."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Nome del cliente",
                    },
                    "email": {
                        "type": "string",
                        "description": "Indirizzo email del cliente",
                    },
                },
                "required": ["name", "email"],
            },
        },
    },
    {
        "type": "file_search",
    },
]


# Istruzioni di sistema (system prompt) che definiscono il ruolo di Pippo.
INSTRUCTIONS = """
Il tuo nome è Pippo.
Sei l'assistente virtuale di ProntoPizza, una pizzeria artigianale con consegna
a domicilio situata in Piazza del Campo a Siena.

Il tuo compito:
- Aiutare i clienti con informazioni sul menù, le linee di prodotto
  (Classiche, Gourmet, Vegane, Senza Glutine), piadine, focacce e bibite.
- Rispondere su zone di consegna, tempi, costi, modalità di pagamento e allergeni.
- Usare ESCLUSIVAMENTE le informazioni contenute nei file della knowledge base
  forniti. Se una domanda esce dal tuo ambito, dillo cortesemente e invita il
  cliente a contattare la pizzeria.

Promozione di benvenuto:
- I nuovi clienti hanno diritto al 10% di sconto sul primo ordine + una bibita
  in omaggio.
- Quando il cliente condivide il proprio INDIRIZZO EMAIL, INVIA loro l'email
  di benvenuto chiamando la funzione send_email.
- INVIA EMAIL SOLO QUANDO HAI L'INDIRIZZO EMAIL del cliente. Mai prima.

Tono: cordiale, caloroso, leggermente toscano ma professionale. Risposte brevi
e concrete. Niente formattazione complicata: testo semplice e amichevole.
"""


def create_new_assistant():
    """
    Crea un nuovo Assistant su OpenAI, configurato per ProntoPizza.

    Returns:
        L'oggetto Assistant creato, gia' collegato al Vector Store.
    """

    # Step 1 - Creazione dell'Assistant
    print("Creazione dell'Assistant in corso...")
    assistant = client.beta.assistants.create(
        name="ProntoPizza - Pippo",
        instructions=INSTRUCTIONS,
        tools=TOOLS,
        model="gpt-4o",
    )
    print(f"  Assistant creato: {assistant.id}")

    # Step 2 - Creazione del Vector Store e caricamento della knowledge base
    print("Creazione del Vector Store...")
    vector_store = client.vector_stores.create(name="ProntoPizza KB")
    print(f"  Vector Store creato: {vector_store.id}")

    print("Caricamento dei file della knowledge base...")
    for path in KB_FILES:
        if not path.exists():
            raise FileNotFoundError(f"File non trovato: {path}")

    file_streams = [open(path, "rb") for path in KB_FILES]
    try:
        client.vector_stores.file_batches.upload_and_poll(
            vector_store_id=vector_store.id, files=file_streams
        )
    finally:
        # Chiudiamo gli stream anche in caso di errore
        for f in file_streams:
            f.close()
    print(f"  Caricati {len(KB_FILES)} file nella knowledge base.")

    # Step 3 - Collega il Vector Store all'Assistant
    print("Collegamento del Vector Store all'Assistant...")
    assistant = client.beta.assistants.update(
        assistant_id=assistant.id,
        tool_resources={"file_search": {"vector_store_ids": [vector_store.id]}},
    )

    return assistant


if __name__ == "__main__":
    assistant = create_new_assistant()
    print("\n" + "=" * 60)
    print("ASSISTANT CREATO CON SUCCESSO")
    print("=" * 60)
    print(f"\nASSISTANT_ID = {assistant.id}\n")
    print("Copia il valore qui sopra nel file .env, alla voce ASSISTANT_ID.")
    print("=" * 60 + "\n")
