# AIR-142 · Accise assenti dalla bolletta

Il revisore di Brentaluce segnala che le bollette non contengono le accise sull'energia. Regole da applicare:
- clienti domestici: i primi 150 kWh prelevati nella bolletta sono esenti, i kWh oltre pagano 0,0227 euro per kWh;
- clienti azienda: 0,0125 euro per kWh su tutti i kWh prelevati.

Le accise si calcolano sui kWh letti (senza il coefficiente di perdita) e senza sconto fedeltà, entrano
nell'imponibile (quindi ci si paga l'IVA) e vanno esposte anche come voce `accise` nel dizionario restituito da
`bolletta()`, arrotondata al centesimo come le altre voci.
