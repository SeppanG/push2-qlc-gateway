# Il protocollo del Push 2 in breve

Riassunto di ciò che usa questo progetto. Il riferimento completo è il
[manuale ufficiale di Ableton](https://github.com/Ableton/push-interface/blob/main/doc/AbletonPush2MIDIDisplayInterface.asc).

## Due collegamenti in un solo cavo

- **MIDI**: due porte, *Live* (per Ableton Live) e *User* (per gli altri
  programmi). Il gateway usa la porta User.
- **Display**: un canale USB separato, produttore `0x2982`, prodotto `0x1967`,
  endpoint `0x01`.

| Sistema | Nome tipico della porta User |
|---|---|
| macOS | `Ableton Push 2 User Port` |
| Windows | `MIDIIN2 (Ableton Push 2)` e `MIDIOUT2 (Ableton Push 2)` |
| Linux | `Ableton Push 2 …:1` |

## MIDI

| Cosa | Messaggio |
|---|---|
| Attivare la modalità User | SysEx `F0 00 21 1D 01 01 0A 01 F7` |
| Leggere un colore della palette | SysEx `F0 00 21 1D 01 01 04 <indice> F7` |
| Pad | note da 36 (in basso a sinistra) a 99 (in alto a destra) |
| Pulsanti | Control Change, 127 premuto, 0 rilasciato |
| Encoder | CC 14, 15, 71–79: da 1 a 63 verso destra, da 64 a 127 verso sinistra (valore − 128) |
| Tocco degli encoder | note 0–10 |
| Touch strip | Pitch Bend, tocco sulla nota 12 |
| Accendere un LED | lo stesso messaggio, con l'indice del colore come valore |

Il canale MIDI sceglie l'animazione del LED: 0 fisso, 1–5 dissolvenza, 6–10
pulsante, 11–15 lampeggiante. Per ora il gateway usa solo il colore fisso.

I numeri di ogni tasto sono in [`config.json`](../config.json) e i colori letti da
un Push 2 vero in [`palette.json`](../palette.json), nel formato
`[rosso, verde, blu, bianco]`.

## Display

- 960 × 160 pixel, 16 bit per pixel, byte meno significativo per primo.
- Bit di ogni pixel: `bbbbbggg gggrrrrr`.
- Ogni riga: 1920 byte di pixel più 128 di riempimento.
- Tutta la riga va in XOR con la sequenza `E7 F3 E7 FF`.
- Prima di ogni immagine si invia l'intestazione `FF CC AA 88` seguita da 12 zeri.
- Senza nuove immagini per 2 secondi lo schermo si spegne.

**Attenzione**: Ableton avverte che intestazioni o lunghezze diverse sono
riservate e possono rendere il Push inutilizzabile. Se modifichi
`push2_common.py`, non cambiare il formato dei messaggi.
