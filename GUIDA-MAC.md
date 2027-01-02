# AI Command Center sul Mac

## Scegli la finestra

Nel Finder apri **Projects → AI-Command-Center**. I due comandi sono separati.

| Doppio clic su | Cosa si apre |
| --- | --- |
| **I miei progetti.command** | Dashboard personale con stato, priorità, prossima azione e scadenza |
| **Avvia AI Command Center.command** | Portfolio nel browser con dati di esempio |

## I miei progetti e le schede locali

1. Fai doppio clic su **I miei progetti.command**. Lascia aperto il Terminale
   durante l'avvio. Al primo avvio Swift può impiegare qualche secondo.
2. Nella finestra **AI Command Center · Personale**, durante **Caricamento schede**,
   la barra indica quanti progetti sono stati esaminati. Puoi già scrivere in
   **Cerca per nome**. Al termine compaiono **Cartelle in sola lettura**, le
   schede e i conteggi. La ricerca rimane attiva.
   Il contatore indica quante cartelle corrispondono sul totale.
3. Fai clic su un nome. Sotto l’elenco compare la **Scheda progetto** con
   il nome completo della cartella. Per i nomi lunghi puoi scorrere la scheda.
   Seleziona un’altra riga per cambiare progetto oppure premi **Chiudi scheda**.
   Se un filtro nasconde la riga selezionata, la scheda si chiude.
4. Compila **Descrizione** e scegli **Stato** e **Priorità**. I menu partono
   da **Da definire**. Se vuoi, aggiungi la **Prossima azione** e una
   **Scadenza** nel formato **gg/mm/aaaa**, per esempio 09/04/2027.
   Premi **Salva sul Mac** per aggiornare la riga e i contatori.
   Durante **Salvataggio in corso…** puoi continuare a cercare e cambiare
   progetto. Il Mac ricontrolla tutte le versioni della scheda anche per
   le azioni rapide. Attendi la fine prima di salvare di nuovo, consultare
   lo storico della scheda o chiudere la finestra. Se compare un errore,
   conserva la bozza e controlla la segnalazione prima di riprovare.
   Il limite è di 4096 byte per la descrizione e 512 per l’azione. In UTF-8 accenti ed emoji
   possono occupare più byte per carattere.
5. Le modifiche non salvate sono indicate da una matita e restano in memoria
   anche se cambi riga o chiudi la scheda. Prima di uscire, riapri le righe
   con la matita e salva le bozze che vuoi conservare.
6. Premi **Reimposta** per rivedere tutto. Chiudi la finestra con il pulsante
   rosso per terminare. Per aggiornare i nomi, riapri il comando.

### Da dove iniziare oggi

Premi **Oggi** in alto a destra. La vista usa tutte le schede disponibili,
anche se nella dashboard avevi impostato una ricerca o dei filtri.

1. Prima trovi gli **scaduti**, dalla scadenza più vecchia.
2. Seguono i progetti **in scadenza** da oggi ai prossimi sei giorni.
   La scritta **Scade oggi** distingue quelli in scadenza nella giornata.
3. Infine trovi gli altri progetti ad **alta priorità**, prima quelli con
   una data e poi quelli senza.

A parità di data vengono prima le priorità più alte, poi vale l’ordine
alfabetico. Ogni progetto compare una sola volta. I completati sono esclusi.
Un avviso segnala se alcune schede non sono disponibili.

La freccia indica la **prossima azione** salvata. Se leggi **Prossima azione
da definire**, seleziona la riga, compila il campo e premi **Salva sul Mac**.
Le bozze rimangono in memoria. Se salvi un progetto come completato, esce
da **Oggi** e resta nella dashboard. Premi **Dashboard** per tornare alla
ricerca, ai filtri e all’ordinamento precedenti.

### Azioni rapide e storico

In **Oggi**, seleziona un progetto. Se hai una bozza su quella scheda,
premi prima **Salva sul Mac**. I tre comandi salvano una nuova versione locale.

- **Azione completata** registra l’azione corrente nello storico e libera il
  campo per quella successiva. Lo stato e la scadenza del progetto restano
  invariati. Il progetto può quindi rimanere tra gli scaduti. Il pulsante
  è disattivato se manca l’azione.
- **Rimanda a domani** imposta la scadenza del progetto al giorno successivo
  alla data di oggi sul Mac. Funziona se la data è già passata, è oggi o
  manca. Con una data futura il pulsante è disattivato.
- **Nuova prossima azione** apre una finestra. Scrivi il nuovo passo e premi
  **Salva azione**. Se sostituisci un’azione esistente, la ritroverai nello
  storico senza il segno di completamento. La scadenza rimane invariata.

Premi **Storico** dalla scheda in **Oggi** o nella dashboard per consultare
le versioni dalla più recente. Per le nuove versioni trovi il tipo di modifica,
la data e l’ora, l’azione e l’eventuale scadenza. Le versioni precedenti
prive di data di registrazione restano consultabili con il loro numero.
Premi **Torna alla scheda** per riprendere la modifica. Lo storico è locale
e non cifrato. Evita dati sensibili o credenziali.

### Come consultare Attività

Premi **Attività** dalla dashboard o da **Oggi**. Trovi le modifiche salvate
per tutti i progetti presenti nell’elenco all’apertura, anche se li avevi
nascosti con un filtro. Le più recenti sono in alto. Le revisioni senza data
di registrazione sono in fondo e puoi trovarle con **Senza data**.

- La barra conta i progetti esaminati, anche quelli senza attività. Una cartella
  con molte revisioni può richiedere più tempo. Nel frattempo puoi tornare
  alla dashboard o a **Oggi** per interrompere la lettura.
- Oltre 120 risultati, usa **Precedente**, **Successiva** o il menu **Pagina**
  per saltare direttamente a un intervallo. La ricerca e i filtri agiscono
  sull’intero storico e riportano alla prima pagina.
- Cerca il nome del progetto o una parte del testo dell’azione.
- Combina **Periodo** e **Tipo** per vedere, ad esempio, le azioni completate
  negli ultimi sette giorni. Il periodo riguarda la data di registrazione
  della modifica. La scadenza del progetto è indicata separatamente.
- Premi **Completate oggi** o **Completate negli ultimi 7 giorni** per vedere
  le azioni corrispondenti. I contatori includono tutti i progetti disponibili,
  indipendentemente dai filtri. Ogni uso riuscito di **Azione completata** vale
  uno. Salvataggi manuali, rinvii e modifiche allo stato del progetto non contano.
  I sette giorni includono oggi e i sei giorni precedenti sul Mac.
- **Reimposta** ripristina lo storico completo. **Aggiorna** rilegge l’archivio
  delle schede locali mantenendo i filtri. Durante l’aggiornamento restano
  visibili i dati precedenti. Attendi che la barra scompaia per consultare i
  nuovi dati. Per aggiornare l’elenco delle cartelle, riapri la finestra.

La vista è in sola lettura. Non include cartelle rinominate sotto il vecchio
nome o cartelle assenti. Se una scheda non si può leggere, compare un avviso
e i conteggi riguardano solo le schede disponibili. Per tornare alla vista
precedente premi **Dashboard** o **Torna a Oggi**.

### Se compare «Lettura parziale»

1. Nella dashboard, in **Oggi** o in **Attività**, apri il menu accanto al
   triangolo arancione. Mostra sul Mac i progetti con problemi, anche quando
   i filtri nascondono le loro righe.
2. Scegli un nome e leggi il motivo. Una revisione può essere incompleta,
   il formato o l’accesso possono non essere sicuri oppure la lettura può
   essere fallita. Non cambiare permessi e non cancellare revisioni.
3. Premi **Riprova**. L’app rilegge soltanto il progetto scelto in background.
   Se torna leggibile, esce dall’elenco degli errori. Se leggi **Problema
   persistente**, la difficoltà rimane. Il pulsante non ripara né riscrive
   l’archivio. In **Attività**, **Aggiorna** rilegge invece tutti i progetti.

Lo storico di un progetto illeggibile resta escluso dai risultati e dai
conteggi di **Attività**. La dashboard può conservare l’ultima scheda letta.
Ricerca, filtri e ordinamento rimangono attivi. Se la pagina aperta scompare,
la vista mostra l’ultima pagina disponibile.

Le bozze restano in memoria. Se compare **Versioni mancanti o cambiate**
nella dashboard, la scheda su disco non coincide più con quella aperta.
L’app protegge le modifiche bloccando il salvataggio e le azioni rapide
sulla scheda interessata. Se c’è una bozza, apri **Risolvi**.
Se decidi di chiudere la finestra senza salvarla, prima copia le modifiche.

### Risolvere un conflitto tra due finestre

1. Apri la scheda con la bozza e premi **Risolvi**. L’app verifica lo
   storico e cerca una versione più recente. **Confronta** resta disponibile
   per la sola lettura.
2. Per ogni campo diverso scegli **Bozza** o **Sul Mac**. I campi uguali
   restano invariati. Per esempio, puoi tenere la tua descrizione e lo stato
   scelto nell’altra finestra.
3. Premi **Anteprima** dopo aver scelto tutti i valori. Controlla i cinque
   campi, compresi quelli vuoti. **Indietro** permette di rivedere le scelte.
   **Annulla** lascia intatte sia la bozza sia la scheda salvata.
4. **Conferma e salva** aggiunge una versione allo storico. Se il risultato
   coincide con quello già salvato, **Conferma versione sul Mac** sostituisce
   la bozza in memoria con quella versione senza crearne un’altra. Prima di
   confermare, copia le parti della bozza che vuoi conservare separatamente.

Se nel frattempo è stata salvata un’altra versione, la conferma si ferma.
Torna alla scheda e riapri **Risolvi** per scegliere sui dati aggiornati.
Se manca una revisione o la versione di partenza è stata alterata, la bozza
resta in memoria e il salvataggio rimane bloccato. Non riempire i vuoti
dello storico con file creati a mano.

### Raggiungere le differenze nei testi

Se **Descrizione** o **Prossima azione** cambiano, premi **Differenze**
in **Confronta**, **Risolvi** o **Anteprima**. Anche dall’anteprima il
confronto riguarda la bozza originale e la versione sul Mac già letta.
Il pannello è in sola lettura.

- **Precedente** e **Successiva** scorrono i passaggi modificati. Per
  saltare, ad esempio, alla terza differenza scrivi **3** e premi **Vai**.
- A sinistra trovi la bozza, a destra il testo sul Mac. Ogni colonna indica
  la riga di inizio. Le parti diverse sono sottolineate su fondo giallo.
  **⟨vuoto⟩** indica un punto senza testo. I puntini indicano che l’estratto
  mostra solo una parte del testo circostante.
- **Chiudi** o **Esc** torna al passaggio precedente mantenendo le scelte.
  Per rileggere il disco torna a **Confronta** e premi **Aggiorna**.

Se una bozza supera il limite di 4096 byte per un campo, il pannello mostra
quel campo come un unico blocco. Restano validi i limiti di salvataggio
di 4096 byte per la descrizione e 512 per la prossima azione.

### Confrontare una bozza con la scheda salvata

Quando hai modifiche non salvate, premi **Confronta** nella scheda.
A sinistra trovi la **Bozza locale**, a destra la versione letta dal Mac
con il suo numero. **Valori diversi** segnala i campi che cambiano.
La scritta *Campo vuoto* indica un valore assente. Puoi selezionare il testo
per copiarlo. I nomi delle colonne restano visibili mentre scorri.

| Tasti | Effetto |
| --- | --- |
| **⌘ Maiuscole D** | Apre il confronto dalla scheda con una bozza |
| **Pagina giù / Pagina su** | Scorre i campi del confronto |
| **Fine / Inizio** | Raggiunge l’ultimo campo o torna al primo |
| **⌘ R** | Rilegge la versione salvata sul Mac |
| **Esc** | Torna alla scheda senza salvare |

Se qualcuno salva mentre il confronto è aperto, premi **Aggiorna** per
rileggere la versione su disco. Se lo storico è incompleto, il confronto
lascia spazio all’avviso. **Torna alla scheda** riporta alla tua bozza.
Nessuno di questi comandi salva, unisce o sostituisce le modifiche.

La bozza rimane in memoria. Se c’è un conflitto, copiala prima di chiudere
la finestra. Il confronto non sblocca il salvataggio su una versione superata.

### Prova facoltativa con VoiceOver

Dal Terminale nella cartella di AI Command Center esegui
`python3 -m scripts.check_mac_scale --voiceover`. Si apre **ACC · Prova
VoiceOver** con una scheda fittizia. La prova non apre progetti personali,
non registra audio e non modifica le impostazioni del Mac.

1. Porta in primo piano la prova. Se VoiceOver è già attivo, lascialo attivo.
   Altrimenti premi **⌘ F5** (su alcune tastiere anche **Fn**).
2. Avanza con **Ctrl ⌥ →**. Per entrare in un gruppo premi **Ctrl ⌥ ⇧ ↓**.
   Verifica che la voce distingua il nome del campo e la colonna di ogni valore.
   Controlla prima la bozza, poi la versione salvata per ogni riga.

   | Campo | Bozza locale | Versione salvata |
   | --- | --- | --- |
   | Descrizione | Luna | Sole |
   | Stato | In corso | In pausa |
   | Priorità | Alta | Bassa |
   | Prossima azione | Telefonare | Campo vuoto |
   | Scadenza | Campo vuoto | 10/04/2027 |

3. Se hai attivato VoiceOver per la prova, disattivalo con gli stessi tasti.
   Torna alla finestra di prova e premi **Esc** o **Torna alla scheda**.
   La prova termina controllando che le versioni siano rimaste intatte.

Il rilevamento di VoiceOver non conferma cosa hai sentito. Per segnalare
un problema indica solo la riga fittizia e l’eventuale parola mancante.
Non inviare registrazioni o nomi di progetti personali.

### Aggiornamenti vocali del confronto

Con VoiceOver attivo, premi **⌘ R** o **Aggiorna** nel confronto in primo
piano. Al termine della lettura l’app comunica il numero della versione
o il problema rilevato. Dopo un errore, un aggiornamento riuscito annuncia
il ripristino del confronto. Questi avvisi non includono il nome del progetto
o i testi della scheda. VoiceOver può leggere i contenuti quando li esplori.

Per provare i tre casi con soli dati fittizi, esegui
`python3 -m scripts.check_mac_scale --voiceover-events` dalla cartella
dell’app. Attiva VoiceOver se necessario e premi **⌘ R** tre volte,
aspettando che ogni annuncio finisca prima di proseguire.

| Passaggio | Annuncio atteso | Risultato sullo schermo |
| --- | --- | --- |
| 1 | Confronto aggiornato. Versione 3. | Luna e Stella |
| 2 | Storico incompleto. Manca la revisione 4. | Avviso al posto delle colonne |
| 3 | Confronto ripristinato. Versione 5. | Luna e Terra |

Ogni avviso termina con **Bozza invariata**. Ripristina lo stato iniziale
di VoiceOver e premi **Torna alla scheda** per concludere il controllo.
Soltanto la prova simulata crea le versioni di esempio. Nell’uso normale
**Aggiorna** legge i dati e non ripara lo storico.

### Se compare «Storico incompleto»

Il messaggio indica la prima revisione mancante. Per esempio, se la scheda
contiene le versioni 1 e 3, l’app segnala la 2. Le revisioni del progetto
vengono escluse da **Attività** finché la sequenza resta incompleta.
Le altre schede continuano a funzionare.

Prima di salvare o applicare un’azione rapida, l’app ricontrolla lo storico
e la versione da cui sei partito. Se il controllo fallisce, conserva la
bozza in memoria e blocca la scrittura. Copia le modifiche prima di chiudere.
Dopo il ripristino della versione originale, usa **Riprova**. Se nel frattempo
è cambiata la base della bozza, confronta le modifiche prima di reinserirle.
Non creare revisioni vuote per riempire i numeri mancanti.

L’app può riconoscere una versione finale assente se la scheda aperta
ne conosce già il numero. Alla riapertura, senza una versione successiva
o un riferimento precedente, la perdita dell’ultima versione può passare
inosservata.

### Come seguire le scadenze

Azione e data sono facoltative e indipendenti. Le schede precedenti si aprono
con entrambi i campi vuoti. Una data non valida impedisce il salvataggio.
Dopo il salvataggio trovi la data e l’azione sotto il nome del progetto.

- **In scadenza** mostra i progetti con scadenza oggi o nei sei giorni successivi.
- **Scaduti** mostra quelli con scadenza precedente a oggi sul Mac.

Entrambi escludono i progetti completati e quelli senza data. Le scadenze
non cambiano lo stato e non inviano notifiche. Dopo aver scelto uno dei due
contatori puoi restringere il gruppo con i menu o la ricerca. Premi **Totale**
per uscire dal gruppo.

### Come usare la dashboard

I nove contatori in alto si riferiscono a tutto l’elenco e usano i valori
salvati, anche durante una ricerca. Premi **In corso**, **Completati** o un
altro stato per vedere quel gruppo. **Alta priorità** comprende tutti gli
stati, quindi un progetto può comparire sia nel suo stato sia tra gli urgenti.
**Totale** include anche le schede non disponibili.

Un clic su un contatore sostituisce ricerca e filtri e mantiene l’ordinamento.
Il bordo evidenzia il gruppo attivo. **Totale** mostra di nuovo tutti i
progetti. Le bozze restano in memoria anche se la loro riga viene nascosta.

Per vedere i progetti urgenti già avviati, scegli **In corso** nel menu
**Tutti gli stati** e **Alta** in **Tutte le priorità**. Puoi anche cercare
parte del nome. Accanto alla ricerca vedi quanti progetti soddisfano tutti i criteri.

- **Ordina** propone il nome in ordine alfabetico o inverso, la priorità
  dalla più alta e lo stato a partire da **In corso**. A parità di stato
  o priorità vale l’ordine alfabetico.
- **Da definire** identifica un campo ancora vuoto. Una scheda non leggibile
  appare come **Scheda non disponibile** e resta fuori dai filtri specifici.
- La dashboard usa i valori salvati. Se salvi un progetto che non soddisfa
  più i filtri, la riga scompare e la scheda si chiude. **Reimposta** azzera
  ricerca e filtri e ripristina l’ordine alfabetico senza cambiare le bozze.

All’apertura la dashboard carica le schede corrispondenti dall’archivio locale.
Se lavori in due finestre, ciascuna conserva la propria copia in memoria.
Se modifichi la stessa scheda in entrambe, solo il primo salvataggio riesce.
Nell’altra finestra la bozza resta disponibile anche se cambi scheda.
**Riprova** aggiorna una scheda in conflitto se non hai modifiche in sospeso.
Se hai una bozza e una versione più recente, usa **Risolvi** prima di
chiudere la finestra. Nessuna scelta viene applicata automaticamente.

Se **Azione completata** viene bloccata perché l’azione è cambiata altrove,
premi **Riprova** e controlla la nuova azione prima di confermarla.

### Dove restano i dati

Il primo salvataggio crea la cartella privata `~/.ai-command-center-cards`
sul Mac, separata dai progetti. Per ogni salvataggio conserva una nuova
versione. Il testo è locale, non cifrato. Non inserire password o segreti.
Lo stato è una tua annotazione e non cambia le attività su GitHub.

La scheda è associata al nome esatto della cartella. Se cambi nome, vedrai
una scheda nuova. Riutilizzando il vecchio nome ritroverai le note precedenti.
Se l'archivio non è disponibile, lascia intatte le protezioni.

### Cosa viene letto

La sorgente è **Projects** nella cartella utente del Mac. Ogni sua
sottocartella diretta visibile è una voce, anche se non contiene un progetto
Git. Non vengono seguiti link simbolici. Sono esclusi file, elementi nascosti
e nomi con caratteri di controllo o di formattazione. Le cartelle annidate
non vengono esplorate. I nomi si vedono sullo schermo, quindi evita di
condividerlo mentre la finestra è aperta.

Questa vista non legge il contenuto dei progetti, non modifica il catalogo,
non mostra avanzamento o consumi e non sincronizza GitHub. Non richiede
account o password. Non apre un server e non salva l'elenco in un file.

Se l'elenco è vuoto, controlla il filtro e la posizione delle cartelle.
Se Projects manca, è un collegamento o non appartiene al tuo utente, il
comando si ferma senza creare cartelle. Servono Python 3 e Swift di sistema.
Se macOS chiede installazioni o permessi inattesi, fermati e lascia attive
le protezioni. La demo resta disponibile separatamente.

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
