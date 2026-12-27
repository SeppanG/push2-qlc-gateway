# Fonti dei dati

| Dato | Fonte |
|---|---|
| Numeri MIDI, SysEx, colori, animazioni e formato del display | [Ableton Push 2 MIDI and Display Interface Manual](https://github.com/Ableton/push-interface) |
| Mappa dei controlli | la figura *MIDI Mapping* dello stesso manuale; una seconda mappa consultata è di [keyzuz.com](https://www.keyzuz.com) |
| Numerazione dei canali e scala 0–255 / 0–127 | codice di QLC+, [`midiprotocol.h`](https://github.com/mcallegari/qlcplus/blob/master/plugins/midi/src/common/midiprotocol.h) e [`midiprotocol.cpp`](https://github.com/mcallegari/qlcplus/blob/master/plugins/midi/src/common/midiprotocol.cpp) |
| Cartelle dei profili | codice di QLC+, [`variables.cmake`](https://github.com/mcallegari/qlcplus/blob/master/variables.cmake) |
| Profili, feedback e colori personalizzati | documentazione di QLC+: [profili di input](https://qlcplus.org/docs/html_en_EN/howto-input-profiles.html), [plugin MIDI](https://github.com/mcallegari/qlcplus/blob/master/resources/docs/html_en_EN/midiplugin.html) |
| Porte virtuali su Windows | [loopMIDI](https://www.tobias-erichsen.de/software/loopmidi.html) di Tobias Erichsen |
| Versioni di Python supportate su Windows | [python-rtmidi su PyPI](https://pypi.org/project/python-rtmidi/) |
| `palette.json` | letto da un Push 2 vero con `--tool palette-dump` |
| Suggerimenti pratici | prove fatte su questo progetto |

Le mappe disegnate da Ableton e da keyzuz.com non sono copiate qui, perché
appartengono ai loro autori: si trovano ai link indicati.

## Librerie usate

[mido](https://github.com/mido/mido),
[python-rtmidi](https://github.com/SpotlightKid/python-rtmidi),
[PyUSB](https://github.com/pyusb/pyusb),
[libusb-package](https://github.com/pyocd/libusb-package),
[Pillow](https://github.com/python-pillow/Pillow),
[NumPy](https://github.com/numpy/numpy).

## Altri progetti per il Push 2

[push2-python](https://github.com/ffont/push2-python),
[Wayang](https://github.com/Deep-Symmetry/wayang) e gli altri elencati nella
[pagina di Ableton](https://github.com/Ableton/push-interface#see-also).
