"""
Logica di chat con l'Assistant OpenAI.

Questo modulo definisce la classe ChatLogic, che incapsula tutto il
ciclo di vita di una conversazione con Pippo:
  - creazione e mantenimento del thread
  - invio del messaggio dell'utente
  - polling sullo stato del run dell'Assistant
  - gestione delle chiamate a funzione (function calling), in particolare
    l'invio di email tramite Resend
  - recupero della risposta finale dell'assistente
"""

import json
import re
from dataclasses import dataclass
from typing import Optional


import resend
from openai import OpenAI


@dataclass
class Message:
    """
    Rappresentazione minimale di un messaggio di chat.

    Attributi:
        role: 'user' oppure 'assistant'
        content: testo del messaggio
    """

    role: str
    content: str


class ChatLogic:
    """
    Orchestratore della conversazione con l'Assistant OpenAI.

    Una istanza di ChatLogic mantiene un singolo thread di conversazione
    e una connessione al client OpenAI. Va istanziata una volta per ogni
    sessione utente di Chainlit.
    """

    def __init__(self, openai_key: str, resend_key: str, assistant_id: str):
        """
        Args:
            openai_key: chiave API di OpenAI
            resend_key: chiave API di Resend (per invio email)
            assistant_id: ID dell'Assistant da utilizzare (creato con
                          create_assistant.py)
        """
        if not openai_key:
            raise ValueError("openai_key mancante")
        if not resend_key:
            raise ValueError("resend_key mancante")
        if not assistant_id:
            raise ValueError(
                "assistant_id mancante: hai gia' eseguito create_assistant.py "
                "e copiato l'ID nel file .env?"
            )

        self.client = OpenAI(api_key=openai_key)
        resend.api_key = resend_key
        self.assistant_id = assistant_id
        self.thread_id: Optional[str] = None

    def initialize_thread(self) -> str:
        """
        Crea un nuovo thread se non ne esiste gia' uno per questa sessione.

        Returns:
            L'ID del thread, riutilizzato nelle chiamate successive.
        """
        if not self.thread_id:
            thread = self.client.beta.threads.create()
            self.thread_id = thread.id
        return self.thread_id

    def send_email(self, name: str, email: str) -> str:
        """
        Invia l'email di benvenuto al nuovo cliente, con il codice sconto
        del 10% sul primo ordine.

        Args:
            name: nome del cliente
            email: indirizzo email del cliente

        Returns:
            Stringa di esito ('Email sent successfully' oppure messaggio di errore)
        """
        try:
            resend.Emails.send(
                {
                    "from": "onboarding@resend.dev",
                    "to": email,
                    "subject": "Benvenuto in ProntoPizza! Il tuo 10% di sconto",
                    "html": f"""
                    <p>Ciao {name},</p>
                    <p>grazie per averci scelto! Siamo ProntoPizza, la pizzeria
                    artigianale di Piazza del Campo a Siena.</p>
                    <p>Come benvenuto ti regaliamo:</p>
                    <ul>
                        <li><strong>10% di sconto</strong> sul tuo primo ordine</li>
                        <li>Una <strong>bibita in omaggio</strong> a scelta</li>
                    </ul>
                    <p>Codice sconto: <strong>BENVENUTO10</strong></p>
                    <p>Ti aspettiamo a tavola (anzi, a casa tua)!</p>
                    <p>A presto,<br/>
                    Il team di ProntoPizza</p>
                    """,
                }
            )
            return "Email sent successfully"
        except Exception as e:
            return f"Failed to send email: {str(e)}"

    def handle_function_calls(self, run, thread_id: str):
        """
        Gestisce le tool call richieste dall'Assistant durante un run.

        Per ogni tool call, esegue la funzione corrispondente (al momento
        solo send_email) e rimanda l'output a OpenAI per far proseguire
        il run.

        Args:
            run: oggetto run con stato 'requires_action'
            thread_id: ID del thread corrente

        Returns:
            Il run aggiornato dopo il submit dei tool outputs, oppure None
            se l'invio degli output e' fallito.
        """
        tool_calls = run.required_action.submit_tool_outputs.tool_calls
        tool_outputs = []

        for tool in tool_calls:
            function_name = tool.function.name
            function_args = json.loads(tool.function.arguments)

            if function_name == "send_email":
                output = self.send_email(**function_args)
            else:
                output = f"Unknown function: {function_name}"

            tool_outputs.append({"tool_call_id": tool.id, "output": output})

        # Debug: utile in fase di sviluppo, da rimuovere/sostituire con logging in produzione
        print("=" * 80)
        print("[DEBUG] tool_outputs:", tool_outputs)
        print("=" * 80)

        if not tool_outputs:
            return run

        try:
            return self.client.beta.threads.runs.submit_tool_outputs_and_poll(
                thread_id=thread_id, run_id=run.id, tool_outputs=tool_outputs
            )
        except Exception as e:
            print(f"[ERROR] Failed to submit tool outputs: {e}")
            return None

    def process_message(self, user_message: str) -> Optional[str]:
        """
        Elabora un messaggio dell'utente e restituisce la risposta dell'assistente.

        Flusso:
            1. Inizializza il thread (se non esiste)
            2. Aggiunge il messaggio dell'utente al thread
            3. Avvia un run dell'Assistant
            4. Esegue il polling sullo stato del run, gestendo le tool call
            5. Recupera e ritorna l'ultima risposta dell'assistente

        Stati possibili di run.status:
            queued | in_progress | completed | requires_action | failed | cancelled | expired

        Args:
            user_message: testo del messaggio dell'utente

        Returns:
            Il testo della risposta dell'assistente, o None se non disponibile.
        """
        thread_id = self.initialize_thread()

        # Aggiungi il messaggio dell'utente al thread
        self.client.beta.threads.messages.create(
            thread_id=thread_id, role="user", content=user_message
        )

        # Avvia il run e aspetta (poll) il primo cambio di stato significativo
        run = self.client.beta.threads.runs.create_and_poll(
            thread_id=thread_id, assistant_id=self.assistant_id
        )

        # Loop di polling fino a 'completed', con gestione delle tool call
        while run.status != "completed":
            if run.status == "requires_action":
                run = self.handle_function_calls(run, thread_id)
                if run is None:
                    return None
                continue

            if run.status in ("failed", "cancelled", "expired"):
                print(f"[ERROR] Run terminato con stato: {run.status}")
                return None

            # Stati in transizione: queued / in_progress -> ricontrolla
            run = self.client.beta.threads.runs.retrieve(
                thread_id=thread_id, run_id=run.id
            )

        # Recupera l'ultimo messaggio dell'assistente prodotto da questo run
        messages = self.client.beta.threads.messages.list(thread_id=thread_id)
        for message in messages.data:
            if message.run_id == run.id and message.role == "assistant":
                text = message.content[0].text.value
                # Rimuove i marker di citazione del file_search
                # (es. "...prezzo 13-17 euro【4:2†more_info.txt】" -> "...prezzo 13-17 euro")
                text = re.sub(r"【[^】]*】", "", text)
                return text.strip()

        return None

    def fetch_messages(self, thread_id: str):
        """
        Restituisce tutti i messaggi del thread indicato.

        Utile per debug o per ricostruire la cronologia di una conversazione.
        """
        return self.client.beta.threads.messages.list(thread_id=thread_id)
