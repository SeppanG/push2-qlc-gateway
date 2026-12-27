# Suggerimenti e problemi risolti

Quello che abbiamo imparato costruendo il gateway, per non doverlo riscoprire.

## I LED non si accendono

La porta `Push2 Gateway Feedback` è quasi sempre finita in *Output*. In QLC+
*Feedback* è una colonna separata: spunta quella.

## Girando un encoder a sinistra non succede nulla

Un encoder girato di un passo a sinistra manda **127**, lo stesso valore di un
pulsante premuto. Encoder e pulsanti si distinguono dal **numero** di CC, mai dal
valore. Gli encoder sono 14, 15 e da 71 a 79.

## Il colore in QLC+ non è quello atteso

QLC+ lavora da 0 a 255 e dimezza i valori prima di inviarli in MIDI. Serve quindi
il **doppio** dell'indice del colore: per l'indice 60 scrivi 120.

## Un tasto non prende il colore

Molti tasti hanno un LED solo bianco: l'indice regola la luminosità e 127 è il
massimo. Sono RGB i pad, le due file sopra e sotto il display, i tasti da 1/4 a
1/32t, Mute, Solo, Stop Clip, Automate, Record e Play.

## Rosso e blu scambiati sul display

I pixel del display hanno il **blu nei bit alti** e il rosso in quelli bassi, al
contrario del consueto RGB565. Con testo bianco e barre verdi l'errore non si
nota. Verificalo con `--tool display-test`: la prima barra deve essere rossa.

## Il display si spegne da solo

Il Push lo spegne se non riceve immagini per 2 secondi. Bisogna continuare a
inviarle anche quando non cambia nulla.

## Il rilevamento automatico di QLC+ sceglie il canale sbagliato

Premendo un pad, il Push manda anche la pressione continua (aftertouch), che QLC+
può scambiare per un altro controllo. Il gateway la scarta. Attenzione anche agli
encoder: il solo tocco manda una nota, quindi tienilo e **giralo** durante il
rilevamento, poi controlla che il canale sia quello con il CC.

## Pad e profilo non corrispondono

I numeri giusti sono CC = *n* e nota = 128 + *n*. La prima versione del nostro
profilo li aveva invertiti. Se ne hai una copia vecchia, sostituiscila.

## Il Push è lento o "occupato"

Ogni porta MIDI può essere usata da un solo programma alla volta. Se è aperto
Ableton Live, disattiva Track, Sync e Remote per la porta User nelle sue
preferenze MIDI. Ferma il gateway prima di usare gli strumenti.

## I LED sono poco luminosi

Con la sola alimentazione USB il Push limita la luminosità. Collega il suo
alimentatore.

## Prima di uno spettacolo

- Avvia nell'ordine: Push, (loopMIDI su Windows), gateway, QLC+.
- Salva il progetto QLC+ con un nome nuovo a ogni modifica: `Lavoro01`,
  `Lavoro02`, e così via. Tornare indietro diventa immediato.
- Se il cavo USB si stacca, il display si ricollega da solo ma il MIDI no:
  riavvia il gateway.
- Tieni sempre un comando di emergenza (blackout) raggiungibile anche dal
  computer.
