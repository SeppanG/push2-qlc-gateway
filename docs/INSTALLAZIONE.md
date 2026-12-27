# Installazione

Il launcher `run_gateway.py` è uguale su tutti i sistemi: cerca un ambiente
`.venv` nella cartella del progetto o in quella superiore, altrimenti lo crea;
installa le librerie mancanti; avvia il gateway. I file `start_gateway.*` fanno
solo questo.

## macOS

1. Installa Python 3.9 o successivo.
2. Doppio clic su `start_gateway.command`. Se macOS lo blocca perché scaricato
   da internet, apri il Terminale nella cartella e scrivi `python3 run_gateway.py`.

Le porte MIDI virtuali nascono da sole. La libreria per il display arriva con il
pacchetto `libusb-package`; se hai già la libusb di Homebrew, viene usata quella.

Con Python 3.13 o successivo `python-rtmidi` va compilata: servono gli strumenti
di Apple (`xcode-select --install`). Con Python 3.12 non serve nulla.

## Windows

1. Installa Python **3.12**: `winget install Python.Python.3.12`. Per il 3.13 e
   successivi `python-rtmidi` 1.5.8 non ha un pacchetto pronto.
2. Installa [loopMIDI](https://www.tobias-erichsen.de/software/loopmidi.html) e
   crea due porte con questi nomi esatti:
   - `Push2 Gateway`
   - `Push2 Gateway Feedback`
3. Lascia loopMIDI aperto e fai doppio clic su `start_gateway.bat`.

Se su Windows 11 le porte di loopMIDI non si vedono, aggiorna Windows: è un
[problema noto](https://devblogs.microsoft.com/windows-music-dev/windows-midi-services-rollout-known-issues-and-workarounds)
di Windows MIDI Services.

## Linux e Raspberry Pi

1. Solo se l'installazione di `python-rtmidi` fallisce, perché manca un
   pacchetto pronto per la tua versione di Python:

   ```bash
   sudo apt install build-essential python3-dev python3-venv libasound2-dev
   ```

2. Per usare il display senza `sudo`, crea `/etc/udev/rules.d/50-push2.rules`:

   ```
   SUBSYSTEM=="usb", ATTR{idVendor}=="2982", ATTR{idProduct}=="1967", MODE="0660", TAG+="uaccess"
   ```

   poi ricarica le regole e ricollega il Push:

   ```bash
   sudo udevadm control --reload-rules && sudo udevadm trigger
   ```

   `uaccess` dà l'accesso a chi è seduto davanti al computer. Su un Raspberry Pi
   senza schermo, usa invece `MODE="0666"`.

3. Avvia con `./start_gateway.sh`.

## Opzioni

```bash
python3 run_gateway.py --list-ports                        # elenca le porte MIDI
python3 run_gateway.py --push-in "NOME" --push-out "NOME"  # sceglie le porte a mano
python3 run_gateway.py --verbose                           # registro dettagliato
python3 run_gateway.py --reinstall                         # reinstalla le librerie
python3 run_gateway.py --venv PERCORSO                     # usa un altro ambiente
```

Il gateway scrive il registro in `push2_gateway.log`.
