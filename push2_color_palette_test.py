#!/usr/bin/env python3
"""
Push2 - Visualizzatore palette colori
=======================================
Accende tutti i 64 pad, ciascuno con un indice colore diverso (0-127,
distribuiti sulla griglia), cosi' puoi vedere l'intera palette a colpo
d'occhio sul Push fisico e annotarti gli indici dei colori che ti
interessano.

La griglia stampata a terminale rispecchia la disposizione fisica dei
pad (riga 8 = in alto, riga 1 = in basso), con l'indice colore usato
per ciascuno.

Uso:
    python3 run_gateway.py --tool color-palette            (indici pari)
    python3 run_gateway.py --tool color-palette --dispari  (indici dispari)
    Ctrl+C per spegnere tutto e uscire.
"""

import sys
import time
import mido

from push2_common import find_push2_ports, user_mode_message


def main():
    _, out_name = find_push2_ports()
    if not out_name:
        sys.exit(f"Push2 non trovato. Output disponibili: {mido.get_output_names()}")
    print(f"Apro output: {out_name}")
    outport = mido.open_output(out_name)

    outport.send(user_mode_message())
    time.sleep(0.2)

    # Distribuisce 64 indici colore sulla griglia 8x8 (Note 36-99).
    # 64 pad per 128 colori: prima gli indici pari, con --dispari gli altri.
    offset = 1 if "--dispari" in sys.argv[1:] else 0
    print("\nGriglia pad (riga 8 = in alto) -> indice colore acceso:\n")
    note = 36
    grid_colors = {}
    for row in range(1, 9):
        row_colors = []
        for col in range(1, 9):
            color_index = (offset + (row - 1) * 16 + (col - 1) * 2) % 128
            grid_colors[note] = color_index
            row_colors.append(f"{color_index:3d}")
            note += 1
        print(f"Riga {row}: " + " ".join(row_colors))

    print("\nAccendo i pad... (Ctrl+C per spegnere e uscire)")
    for note_num, color in grid_colors.items():
        outport.send(mido.Message('note_on', note=note_num, velocity=color))
        time.sleep(0.01)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nSpengo tutti i pad...")
        for note_num in grid_colors:
            outport.send(mido.Message('note_on', note=note_num, velocity=0))
        outport.close()
        print("Fatto.")


if __name__ == "__main__":
    main()
