# push2-qlc-gateway

> **Diamo al mondo nuove idee**, per ricevere dal mondo nuovo divertimento.

*[English version](README.en.md)*

Trasforma un **Ableton Push 2** in una console luci per
[QLC+](https://www.qlcplus.org/). Il gateway è un programma Python che lavora
nelle due direzioni:

- **dal Push a QLC+**: encoder, pulsanti e pad comandano la Virtual Console;
- **da QLC+ al Push**: i LED seguono lo stato delle luci e il display mostra
  nomi, barre di livello e valori, anche quando a muoverli è una scena.

![Il display del Push 2 con otto canali](docs/display.png)

## Avvio rapido

Serve [Python](https://www.python.org/downloads/) 3.9 o successivo (su Windows
fino al 3.12). Scarica il progetto con **Code → Download ZIP**, oppure con
`git clone`, poi avvialo:

| Sistema | Prima volta | Avvio |
|---|---|---|
| **macOS** | niente da installare | doppio clic su `start_gateway.command` |
| **Windows** | crea due porte con [loopMIDI](https://www.tobias-erichsen.de/software/loopmidi.html): `Push2 Gateway` e `Push2 Gateway Feedback` | doppio clic su `start_gateway.bat` |
| **Linux** | regola udev per il display | `./start_gateway.sh` |

Al primo avvio il programma crea il proprio ambiente e scarica le librerie. I
dettagli per ogni sistema sono in [docs/INSTALLAZIONE.md](docs/INSTALLAZIONE.md).

Poi collega QLC+ seguendo [docs/QLC-SETUP.md](docs/QLC-SETUP.md). Il punto che
blocca quasi tutti: `Push2 Gateway Feedback` va spuntata nella colonna
**Feedback**, non in Output.

## Cosa è stato provato

| Sistema | Installazione e test automatici | Con un Push 2 vero |
|---|---|---|
| macOS | a ogni modifica, su GitHub Actions | sì, su Mac Intel (vedi nota) |
| Windows | a ogni modifica, su GitHub Actions | **non ancora** |
| Linux | a ogni modifica, su GitHub Actions | **non ancora** |

Nota: la prova su Mac riguarda la versione da cui nasce questo repository. Le
correzioni fatte per la pubblicazione (colori del display, riconoscimento delle
porte, ricollegamento del display) hanno superato solo i test automatici.

Se lo provi su Windows o Linux, apri una *Issue* e racconta com'è andata.

## Strumenti

Si lanciano tutti con `python3 run_gateway.py --tool NOME` (su Windows
`py -3 run_gateway.py --tool NOME`), a gateway fermo.

| Nome | A cosa serve |
|---|---|
| `midi-test` | mostra i messaggi MIDI di ogni controllo che tocchi |
| `display-test` | disegna barre colorate sul display |
| `color-explorer` | premi un pad e leggi l'indice del colore e il valore per QLC+ |
| `color-palette` | accende 64 colori insieme (`--dispari` per gli altri 64) |
| `palette-dump` | legge dal Push i valori RGB dei 128 colori e li salva in `palette.json` |
| `profilo` | rigenera il profilo QLC+ dopo aver cambiato i nomi in `config.json` |

I colori si possono scegliere anche senza fermare il gateway: il tasto
**Setup** del Push apre e chiude la palette.

## Personalizzare

Cambia i nomi in `config.json`: quelli in `encoders` compaiono sul display,
tutti gli altri finiscono nel profilo di QLC+. Poi rigenera il profilo con
`--tool profilo`.

## Documentazione

- [Installazione su macOS, Windows e Linux](docs/INSTALLAZIONE.md)
- [Collegare QLC+](docs/QLC-SETUP.md)
- [Suggerimenti e problemi risolti](docs/SUGGERIMENTI.md)
- [Il protocollo del Push 2 in breve](docs/PROTOCOLLO.md)
- [Fonti dei dati](docs/FONTI.md)

## Partecipare

Idee, correzioni e foto dei vostri spettacoli sono benvenute nelle *Issue*. Per
lanciare i test:

```bash
python3 run_gateway.py --help                # crea l'ambiente la prima volta
.venv/bin/python -m pip install pytest       # Windows: .venv\Scripts\python
.venv/bin/python -m pytest
```

## Licenza

[MIT](LICENSE): puoi usare, modificare e ridistribuire il codice liberamente.

Progetto indipendente, non affiliato ad Ableton né a QLC+. "Ableton" e "Push"
sono marchi di Ableton AG.
