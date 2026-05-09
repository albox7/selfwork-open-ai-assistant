# ProntoPizza – Pippo

Chatbot conversazionale per la pizzeria fittizia **ProntoPizza** (Piazza del Campo, Siena), realizzato con OpenAI Assistants API e Chainlit. L'assistente virtuale **Pippo** risponde a domande sul menù, sulle consegne e sulle policy della pizzeria, e invia un'email di benvenuto con codice sconto quando un nuovo cliente fornisce il proprio indirizzo.

Progetto didattico realizzato nell'ambito di **AULAB Hackademy – Specializzazione Coding AI**.

## Funzionalità

- **Risposte basate su knowledge base** tramite il tool `file_search` di OpenAI: i file in `kb/` vengono indicizzati in un Vector Store e consultati semanticamente
- **Function calling** sulla function `send_email`: quando il cliente fornisce un'email, l'AI riconosce il pattern, estrae i parametri (nome, email) e attiva l'invio di un'email di benvenuto via Resend
- **Interfaccia di chat** Chainlit con logo, avatar e favicon personalizzati

## Stack tecnologico

- Python `>=3.10,<4.0`
- [OpenAI Python SDK](https://github.com/openai/openai-python) – Assistants API + Vector Stores
- [Chainlit](https://chainlit.io/) – frontend di chat
- [Resend](https://resend.com/) – invio email transazionali
- [python-dotenv](https://github.com/theskumar/python-dotenv) – gestione variabili d'ambiente
- [Poetry](https://python-poetry.org/) – gestione dipendenze e ambienti virtuali

## Struttura del progetto

```
.
├── .chainlit/              # config di Chainlit (auto-generata)
├── kb/                     # knowledge base (Info.txt, more_info.txt)
├── public/                 # asset statici
│   ├── avatars/
│   │   └── assistant.png   # avatar di Pippo nei messaggi
│   ├── favicon.png         # icona del tab del browser
│   ├── logo_dark.png       # logo per tema scuro
│   └── logo_light.png      # logo per tema chiaro
├── virtual_assistant/
│   ├── __init__.py         # entry point Chainlit (handler @cl.on_chat_start / @cl.on_message)
│   ├── chat_logic.py       # classe ChatLogic: thread, polling, tool calls, send_email
│   └── create_assistant.py # script di setup: crea l'Assistant + Vector Store
├── chainlit.md             # pagina di benvenuto della chat
├── .env.example            # template delle variabili d'ambiente
├── .gitignore
├── pyproject.toml
└── README.md
```

## Setup

### 1. Clona il repository

```bash
git clone <url-del-repo>
cd selfwork-open-ai-assistant
```

### 2. Installa le dipendenze con Poetry

```bash
poetry install
```

### 3. Configura le variabili d'ambiente

Copia il template e compilalo con le tue chiavi:

```bash
cp .env.example .env
```

Modifica `.env` inserendo:

- `OPENAI_KEY` – la tua chiave da [platform.openai.com/api-keys](https://platform.openai.com/api-keys)
- `RESEND_KEY` – la tua chiave da [resend.com/api-keys](https://resend.com/api-keys)
- `ASSISTANT_ID` – lascia vuoto per ora (lo otterrai al passo successivo)

### 4. Crea l'Assistant su OpenAI

Da eseguire **una sola volta** per registrare Pippo nel tuo account OpenAI:

```bash
poetry run python virtual_assistant/create_assistant.py
```

Lo script crea l'Assistant, crea un Vector Store, ci carica i file di `kb/`, e stampa l'`ASSISTANT_ID`. Copialo nel file `.env` alla voce `ASSISTANT_ID`.

### 5. Avvia il chatbot

```bash
poetry run chainlit run virtual_assistant/__init__.py -w
```

L'app è disponibile su [http://localhost:8000](http://localhost:8000). Il flag `-w` abilita l'auto-reload sui file Python.

## Uso

Apri l'app nel browser e prova a:

- Chiedere informazioni sul menù: *"che pizze gourmet avete?"*, *"avete opzioni senza glutine?"*
- Chiedere informazioni sulle consegne: *"in quanto tempo arriva la consegna?"*, *"quanto costa la consegna?"*
- Lasciare la tua email per ricevere il codice sconto di benvenuto

> **Nota su Resend**: senza un dominio verificato, Resend permette l'invio solo all'indirizzo email associato all'account. Per testare la function `send_email`, usa quindi la stessa email con cui ti sei registrato a Resend, altrimenti l'invio fallirà.

## Note tecniche

### Path dei moduli

Per via di come Chainlit carica il modulo target (aggiunge al `sys.path` la cartella che contiene il file di entry point), in `virtual_assistant/__init__.py` si usa l'import "piatto":

```python
from chat_logic import ChatLogic
```

Questo è il pattern raccomandato per i progetti Chainlit.

### Vector Stores fuori dalla beta

A partire da `openai>=1.66`, i Vector Stores sono usciti dalla beta: si usa `client.vector_stores` invece di `client.beta.vector_stores`. Gli Assistants invece sono ancora sotto `client.beta.assistants`.

### Deprecazione della Assistants API

OpenAI ha annunciato che la **Assistants API verrà dismessa ad agosto 2026**, sostituita dalla nuova [Responses API](https://platform.openai.com/docs/guides/responses). Per progetti di lunga durata si raccomanda di usare direttamente Responses; per scopi didattici e per imparare i pattern di base (thread, run, tool calling), Assistants resta perfettamente funzionante.

## Licenza

Progetto didattico, senza licenza specifica.
