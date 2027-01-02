# AI Command Center sul Mac

## Apri la demo

1. Nel Finder apri **AI-Command-Center** nella cartella dei tuoi progetti.
   Se hai il progetto aperto in Codex, puoi usare il comando per mostrarlo nel Finder.
2. Fai doppio clic su **Avvia AI Command Center.command**.
   Se il Finder nasconde le estensioni, vedrai solo **Avvia AI Command Center**.
3. Lascia aperto il **Terminale**. Il browser predefinito apre **Portfolio progetti**.
   In alto trovi **Demo · dati sintetici**.

La demo usa esempi in memoria. Puoi esplorarla senza account, chiamate AI,
consumi aggiuntivi o accesso al catalogo personale. I numeri che vedi sono
esempi. Non indicano lo stato del tuo repository o del tuo abbonamento.

Se hai già una vecchia scheda aperta, usa quella appena comparsa.
Nella [verifica sul Mac](docs/iteration-070.md) il doppio clic ha aperto Chrome
con sette progetti di esempio. Puoi controllare che la pagina risponda
aprendo **Aurora** e tornando con **← Portfolio**.

## Primo giro

- Cerca **Aurora** nella casella **Cerca nome o repository**. Seleziona
  il nome del progetto per vedere i dettagli e usa **← Portfolio** per tornare.
- Svuota la ricerca per ritrovare **Beacon**. Con **Avanzamento ↓** puoi
  confrontare i progetti in ordine di avanzamento.
- Apri **Consumi** per esplorare gli esempi di utilizzo oppure **Console**
  per leggere gli eventi. Usa la freccia indietro del browser per tornare.
- **Team demo** e **Approvazioni demo** simulano le decisioni. Non
  autorizzano incarichi reali.

## Ferma e riapri

Seleziona la finestra del Terminale con la scritta **AI Command Center**.
Tieni premuto **Control** e premi **C**. Quando leggi **Demo terminata**
puoi chiudere la scheda e la finestra. Chiudere solo la scheda lascia la
demo in esecuzione. Per riaprirla fai di nuovo doppio clic sul file.

## Se qualcosa non funziona

- **Il browser non si apre.** Copia dal Terminale l’indirizzo completo che
  inizia con `http://127.0.0.1:` e incollalo nella barra degli indirizzi.
  Il numero cambia a ogni avvio. Evita i segnalibri e non condividere la porta.
- **La pagina non risponde.** Verifica che il Terminale sia aperto e che
  l’indirizzo corrisponda a quello della sessione attuale.
- **macOS blocca il file o richiede un’installazione.** Fermati e verifica la
  provenienza del progetto. Mantieni attive le protezioni del Mac.
- **Mancano dei file.** Tieni il comando nella cartella originale, insieme
  ad `acc`, `contracts` e `scripts`. Il comando usa Python 3.9 o successivo
  nel percorso di sistema del Mac. Non installa programmi o servizi.

Per controllare l’avvio senza aprire il browser, dal Terminale nella cartella
del progetto puoi eseguire `./"Avvia AI Command Center.command" --check`.
Il messaggio atteso è **Demo pronta. Nessun server avviato.**
