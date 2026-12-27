# Collegare QLC+

Avvia sempre il gateway **prima** di QLC+, così le porte esistono già.

## 1. Installa il profilo

Il profilo dà un nome leggibile a ogni controllo. Copia
`qlc-profile/Push2-Gateway.qxi` nella cartella dei profili utente e riavvia QLC+:

| Sistema | Cartella |
|---|---|
| macOS | `~/Library/Application Support/QLC+/InputProfiles/` |
| Windows | `%USERPROFILE%\QLC+\InputProfiles\` |
| Linux | `~/.qlcplus/inputprofiles/` |

Il Push è una **sorgente di input**: non va aggiunto come fixture.

## 2. Assegna le porte

In *Ingressi/Uscite* scegli un universo e spunta:

| Porta | Colonna |
|---|---|
| `Push2 Gateway` | **Input** |
| `Push2 Gateway Feedback` | **Feedback** (non Output) |

Poi, nella scheda *Profilo*, seleziona `Push2 Gateway`.

Muovi un encoder: accanto all'universo deve comparire l'icona di un segnale in
arrivo.

## 3. Assegna i controlli

Nelle proprietà di un widget della Virtual Console, sezione dell'ingresso
esterno, attiva il rilevamento automatico e muovi il controllo sul Push. Puoi
anche scegliere il canale dall'elenco del profilo.

## 4. Scegli i colori dei LED

Nel feedback personalizzato del widget:

- **Valore superiore** (acceso) = indice del colore × 2
- **Valore inferiore** (spento) = 0, oppure un colore tenue × 2 per vedere anche
  i pad a riposo

| Colore | Indice sul Push | Valore in QLC+ |
|---|---|---|
| rosso | 127 | 254 |
| verde | 126 | 252 |
| blu | 125 | 250 |
| bianco | 122 | 244 |
| grigio tenue | 124 | 248 |

Per tutti gli altri premi **Setup** sul Push: ogni pad mostra un colore e, quando
lo tocchi, il display scrive il valore da copiare in QLC+. *Octave Up/Down*
cambia pagina, di nuovo **Setup** torna al gateway.

## Numeri dei canali

| Messaggio MIDI | Canale interno di QLC+ |
|---|---|
| Control Change *n* | *n* |
| Nota *n* | 128 + *n* |
| Pitch Bend (touch strip) | 513 |

A schermo QLC+ conta da 1. Il pad in basso a sinistra (nota 36) ha quindi numero
interno 164 e appare come 165.
