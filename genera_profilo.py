#!/usr/bin/env python3
"""
genera_profilo.py - crea il profilo di input QLC+ da config.json
================================================================
Dopo aver cambiato i nomi in config.json, rigenera il profilo con:

    python3 run_gateway.py --tool profilo

poi copialo nella cartella dei profili di QLC+ (vedi docs/QLC-SETUP.md).

Numerazione dei canali, da QLC+ (plugins/midi/src/common/midiprotocol.h):
    Control Change = numero di CC            (0-127)
    Note           = 128 + numero di nota    (128-255)
    Pitch Bend     = 513
QLC+ mostra i canali contando da 1: il numero tra [parentesi] e' quello
che si legge a schermo.
"""

import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "config.json"
OUT = HERE / "qlc-profile" / "Push2-Gateway.qxi"

NOTE_OFFSET = 128
PITCH_BEND_CHANNEL = 513
# Note inviate quando si TOCCA (senza girare) un encoder o la touch strip.
TOUCH_NOTES = {10: 14, 9: 15, 0: 71, 1: 72, 2: 73, 3: 74, 4: 75, 5: 76, 6: 77, 7: 78, 8: 79}
TOUCH_STRIP_NOTE = 12


def channels(cfg):
    """Lista di (canale QLC+, nome, tipo)."""
    out = []
    for cc, name in cfg["encoders"].items():
        out.append((int(cc), f"{name} - CC{cc}", "Slider"))
    for cc, name in cfg["buttons"].items():
        out.append((int(cc), f"{name} - CC{cc}", "Button"))
    for note, cc in TOUCH_NOTES.items():
        name = cfg["encoders"].get(str(cc), f"CC{cc}")
        out.append((NOTE_OFFSET + note, f"Tocco {name} - Nota {note}", "Button"))
    out.append((NOTE_OFFSET + TOUCH_STRIP_NOTE, f"Tocco Touch Strip - Nota {TOUCH_STRIP_NOTE}", "Button"))
    for note, name in cfg["pads"].items():
        # Riga 1 = in alto, riga 8 = in basso; colonna 1 = a sinistra.
        n = int(note) - 36
        out.append((NOTE_OFFSET + int(note), f"{name} (R{8 - n // 8}C{n % 8 + 1}) - Nota {note}", "Button"))
    out.append((PITCH_BEND_CHANNEL, "Touch Strip - Pitch Bend", "Slider"))
    return sorted(out)


def build_profile(cfg):
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        "<!DOCTYPE InputProfile>",
        '<InputProfile xmlns="http://www.qlcplus.org/InputProfile">',
        " <Creator>",
        "  <Name>Q Light Controller Plus</Name>",
        "  <Version>4.13.1</Version>",
        "  <Author>push2-qlc-gateway</Author>",
        " </Creator>",
        " <Manufacturer>Ableton</Manufacturer>",
        " <Model>Push2 Gateway</Model>",
        " <Type>MIDI</Type>",
    ]
    for number, name, kind in channels(cfg):
        lines += [
            f' <Channel Number="{number}">',
            f"  <Name>{escape(f'[{number + 1}] {name}')}</Name>",
            f"  <Type>{kind}</Type>",
            " </Channel>",
        ]
    lines.append("</InputProfile>")
    return "\n".join(lines) + "\n"


def main():
    with open(CONFIG, encoding="utf-8") as fh:
        cfg = json.load(fh)
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(build_profile(cfg))
    print(f"Profilo scritto in {out} ({len(channels(cfg))} canali)")


if __name__ == "__main__":
    main()
