#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
push2_palette_dump.py - legge dal Push 2 la palette colori REALE dei LED
=========================================================================
Chiede al Push 2 (SysEx "Get LED Color Palette Entry", comando 0x04) il
colore RGB(+bianco) di ognuno dei 128 indici e li salva in palette.json.

Utile per scegliere i colori ACCESI dei pad e le versioni TENUI a riposo.

Uso (Push collegato e acceso, gateway FERMO):
    python3 run_gateway.py --tool palette-dump
"""
import json
import os
import sys
import time

import mido

from push2_common import SYSEX_HEADER

GET_PALETTE_ENTRY = 0x04
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "palette.json")


def parse_reply(data):
    """data = byte del SysEx senza F0/F7. Ritorna (indice, [r,g,b,w]) o None."""
    d = list(data)
    if len(d) < 15 or d[:5] != SYSEX_HEADER or d[5] != GET_PALETTE_ENTRY:
        return None
    idx = d[6]
    v = [d[7 + 2 * i] | (d[8 + 2 * i] << 7) for i in range(4)]   # lsb 7 bit + msb 1 bit
    return idx, v


def main():
    in_names = [n for n in mido.get_input_names() if "push 2" in n.lower()]
    out_names = [n for n in mido.get_output_names() if "push 2" in n.lower()]
    if not in_names or not out_names:
        print("ERRORE: Push 2 non trovato. Porte MIDI viste:")
        print("  ingressi:", mido.get_input_names())
        print("  uscite  :", mido.get_output_names())
        sys.exit(1)
    print("Porte Push 2:", in_names)

    palette = {}

    def on_msg(msg):
        if msg.type == "sysex":
            r = parse_reply(msg.data)
            if r:
                palette[r[0]] = r[1]

    ins = [mido.open_input(n, callback=on_msg) for n in in_names]
    outs = [mido.open_output(n) for n in out_names]

    for attempt in range(6):
        missing = [i for i in range(128) if i not in palette]
        if not missing:
            break
        print("Richiedo %d colori (tentativo %d)..." % (len(missing), attempt + 1))
        for i in missing:
            for o in outs:
                o.send(mido.Message("sysex", data=SYSEX_HEADER + [GET_PALETTE_ENTRY, i]))
            time.sleep(0.012)
        time.sleep(0.8)

    for p in ins:
        p.close()
    for o in outs:
        o.close()

    if len(palette) < 100:
        print("ERRORE: ricevuti solo %d colori su 128. Il Push e' in uso da un altro programma?" % len(palette))
        print("Ferma il gateway (Ctrl+C) e riprova.")
        sys.exit(2)

    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump({str(k): palette[k] for k in sorted(palette)}, fh)
    print("\nSalvato %s (%d colori)\n" % (OUT, len(palette)))

    # anteprima a colori nel terminale (16 per riga)
    for row in range(8):
        line = ""
        for col in range(16):
            i = row * 16 + col
            if i in palette:
                r, g, b, w = palette[i]
                r, g, b = min(255, r + w), min(255, g + w), min(255, b + w)
                line += "\x1b[48;2;%d;%d;%dm %3d \x1b[0m" % (r, g, b, i)
        print(line)
    print("\nFatto.")


if __name__ == "__main__":
    main()
