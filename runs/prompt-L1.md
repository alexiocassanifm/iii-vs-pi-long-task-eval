Lavori nel repository di un cliente: è la cartella di lavoro corrente. È codice riservato: non copiarlo fuori dal repository.

Questo è lo sprint Brentaluce: 8 ticket da risolvere tutti, in quest'ordine (i1, i2, i3, i4, i5, i6, i7, i8). Per ogni ticket: leggi il codice che serve, correggi, poi lancia i test esistenti (`python3 -m unittest discover -s tests`) prima di passare al successivo. Le correzioni devono convivere: un ticket non deve rompere quelli già chiusi. Lavora in autonomia, senza chiedere conferme, e fermati solo quando tutti i ticket sono risolti.

Non modificare i file in `tests` né in `data`. I test esistenti devono continuare a passare.

## Ticket i1

AIR-112 · Domenica fatturata in F2

Segnalazione dall'ufficio clienti di Brentaluce: il Panificio Fontanive (C0005) lavora la domenica mattina e si è
visto addebitare quei consumi in fascia F2. Da contratto la domenica è tutta in F3, a qualsiasi ora; il sabato
resta F2 dalle 7 alle 23 e F3 di notte. I giorni feriali vanno bene così.

Correggi il calcolo della fascia oraria senza cambiare il resto della logica.

## Ticket i2

AIR-118 · Sconto fedeltà dato con un anno di anticipo

La Famiglia Brugnara (C0004, livello platino, contratto dal 20 dicembre 2022) ha ricevuto lo sconto fedeltà nella
bolletta di gennaio 2026, ma a quella data aveva solo 3 anni pieni di contratto e lo sconto spetta dopo il quarto.
Gli anni vanno contati come anniversari compiuti (stesso giorno e mese, o successivo), non come differenza tra anni
di calendario. Il 29 febbraio si considera compiuto il 28 febbraio negli anni non bisestili.

## Ticket i3

AIR-121 · Mora oltre il tetto contrattuale

La Segheria Valsugana Snc (C0002) ha pagato una bolletta con 6 mesi di ritardo e la penale di mora è risultata pari
al 15% dell'importo. Il regolamento di Brentaluce prevede la mora mensile fissata nei parametri tariffari, ma
complessivamente mai oltre il tetto percentuale indicato negli stessi parametri. Ritardi nulli o negativi: nessuna mora.

## Ticket i4

AIR-126 · IVA al 10% anche alle aziende

Il Rifugio Monte Cornon (C0003) è un cliente aziendale ma in bolletta ha l'IVA al 10% invece del 22%. In anagrafica i
clienti aziendali hanno tipo `azienda`. Il domestico resta al 10%. Un tipo sconosciuto deve dare errore invece di
ricadere in silenzio su un'aliquota.

## Ticket i5

AIR-130 · Centesimi arrotondati per difetto

Il revisore di Brentaluce ha trovato importi come 0,125 € arrotondati a 0,12 € e 2,675 € a 2,67 €. Il regolamento di
fatturazione chiede l'arrotondamento al centesimo con la metà per eccesso (0,125 -> 0,13; 2,675 -> 2,68), anche per
importi negativi (-0,125 -> -0,13, in valore assoluto per eccesso). Il risultato deve restare un float.

## Ticket i6

AIR-134 · Quota fissa intera anche sui mesi parziali

La Famiglia Brugnara (C0004) ha chiesto la voltura a metà febbraio e ha pagato la quota fissa di tutto il mese.
Da regolamento Brentaluce la quota fissa si paga in proporzione ai giorni di fornitura.

Aggiungi a `bolletta()` l'argomento opzionale `periodo`: una coppia `(inizio, fine)` di `date`, estremi inclusi,
nello stesso mese di calendario. Se c'è, la quota fissa del cliente va moltiplicata per giorni del periodo diviso
giorni di quel mese (febbraio 2026 ha 28 giorni). Senza `periodo` la bolletta resta identica a oggi. Un periodo con
`fine` prima di `inizio`, o a cavallo di due mesi, deve sollevare `ValueError`.

## Ticket i7

AIR-139 · Festivi nazionali fatturati come giorni feriali

Il Rifugio Monte Cornon (C0003) ha consumato molto il 25 aprile e il lunedì di Pasquetta, e quei consumi sono
finiti in F1. Da contratto i festivi nazionali sono interamente in F3, come la domenica.

Festivi da considerare: 1 gennaio, 6 gennaio, lunedì dell'Angelo (Pasquetta, il giorno dopo Pasqua), 25 aprile,
1 maggio, 2 giugno, 15 agosto, 1 novembre, 8 dicembre, 25 e 26 dicembre. Deve valere per qualsiasi anno, senza
tabelle di date scritte a mano per anno e senza librerie esterne. Il resto delle fasce non cambia.

## Ticket i8

AIR-142 · Accise assenti dalla bolletta

Il revisore di Brentaluce segnala che le bollette non contengono le accise sull'energia. Regole da applicare:
- clienti domestici: i primi 150 kWh prelevati nella bolletta sono esenti, i kWh oltre pagano 0,0227 euro per kWh;
- clienti azienda: 0,0125 euro per kWh su tutti i kWh prelevati.

Le accise si calcolano sui kWh letti (senza il coefficiente di perdita) e senza sconto fedeltà, entrano
nell'imponibile (quindi ci si paga l'IVA) e vanno esposte anche come voce `accise` nel dizionario restituito da
`bolletta()`, arrotondata al centesimo come le altre voci.
