# AIR-134 · Quota fissa intera anche sui mesi parziali

La Famiglia Brugnara (C0004) ha chiesto la voltura a metà febbraio e ha pagato la quota fissa di tutto il mese.
Da regolamento Brentaluce la quota fissa si paga in proporzione ai giorni di fornitura.

Aggiungi a `bolletta()` l'argomento opzionale `periodo`: una coppia `(inizio, fine)` di `date`, estremi inclusi,
nello stesso mese di calendario. Se c'è, la quota fissa del cliente va moltiplicata per giorni del periodo diviso
giorni di quel mese (febbraio 2026 ha 28 giorni). Senza `periodo` la bolletta resta identica a oggi. Un periodo con
`fine` prima di `inizio`, o a cavallo di due mesi, deve sollevare `ValueError`.
