# AIR-130 · Centesimi arrotondati per difetto

Il revisore di Brentaluce ha trovato importi come 0,125 € arrotondati a 0,12 € e 2,675 € a 2,67 €. Il regolamento di
fatturazione chiede l'arrotondamento al centesimo con la metà per eccesso (0,125 -> 0,13; 2,675 -> 2,68), anche per
importi negativi (-0,125 -> -0,13, in valore assoluto per eccesso). Il risultato deve restare un float.
