#!/usr/bin/env python3
"""
Push2 - Esploratore palette colori (interattivo)
====================================================
Due pagine di colori sui 64 pad:
  Pagina 1: indici colore 0-63  (un indice per pad)
  Pagina 2: indici colore 64-127

Cambio pagina:
  Octave Up   (freccia su nella croce di navigazione)   -> Pagina 2
  Octave Down (freccia giu' nella croce di navigazione) -> Pagina 1

Premendo un pad, il display mostra:
  - il numero della nota MIDI del pad
  - l'indice colore acceso in quel momento
  - il valore da mettere in QLC+ come "Valore superiore" (indice x2)

Uso: python3 run_gateway.py --tool color-explorer
     Ctrl+C per spegnere tutto e uscire.
"""

import sys
import time

import mido
from PIL import Image, ImageDraw

from push2_common import (HEIGHT, WIDTH, close_display, find_push2_ports, load_font,
                          open_display, show_image, user_mode_message)

OCTAVE_UP_CC = 55
OCTAVE_DOWN_CC = 54
PAD_NOTE_MIN, PAD_NOTE_MAX = 36, 99


def draw_text(display_dev, lines):
    if not display_dev:
        return
    img = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = load_font(20)
    for i, line in enumerate(lines):
        draw.text((20, 20 + i * 35), line, fill=(255, 255, 255), font=font)
    show_image(display_dev, img)


def pad_notes():
    return list(range(PAD_NOTE_MIN, PAD_NOTE_MAX + 1))  # 64 note, in ordine fisico


def draw_pads(outport, page):
    for i, note in enumerate(pad_notes()):
        color_index = i + page * 64
        outport.send(mido.Message('note_on', note=note, velocity=color_index))
        time.sleep(0.005)


def main():
    in_name, out_name = find_push2_ports()
    if not in_name or not out_name:
        sys.exit(f"Push2 non trovato. Input: {mido.get_input_names()} - Output: {mido.get_output_names()}")
    print(f"Apro input:  {in_name}")
    print(f"Apro output: {out_name}")
    inport = mido.open_input(in_name)
    outport = mido.open_output(out_name)

    outport.send(user_mode_message())
    time.sleep(0.2)

    display_dev, reason = open_display()
    if display_dev is None:
        print(f"Proseguo senza testo a schermo: {reason}.")

    page = 0
    draw_pads(outport, page)
    draw_text(display_dev, [
        "Pagina 1: indici colore 0-63",
        "Octave Up/Down per cambiare pagina",
        "Premi un pad per vedere il suo indice",
    ])

    print("\nEsploratore attivo.")
    print("- Premi un pad: il display mostra nota, indice colore e valore QLC+")
    print("- Octave Up (CC55) / Octave Down (CC54): cambia pagina")
    print("- Ctrl+C per uscire\n")

    try:
        for msg in inport:
            if msg.type == 'control_change' and msg.value == 127:
                if msg.control == OCTAVE_UP_CC and page == 0:
                    page = 1
                    draw_pads(outport, page)
                    draw_text(display_dev, [
                        "Pagina 2: indici colore 64-127",
                        "Octave Up/Down per cambiare pagina",
                        "Premi un pad per vedere il suo indice",
                    ])
                    print("-> Pagina 2 (indici 64-127)")
                elif msg.control == OCTAVE_DOWN_CC and page == 1:
                    page = 0
                    draw_pads(outport, page)
                    draw_text(display_dev, [
                        "Pagina 1: indici colore 0-63",
                        "Octave Up/Down per cambiare pagina",
                        "Premi un pad per vedere il suo indice",
                    ])
                    print("-> Pagina 1 (indici 0-63)")

            elif msg.type == 'note_on' and msg.velocity > 0 and PAD_NOTE_MIN <= msg.note <= PAD_NOTE_MAX:
                i = msg.note - PAD_NOTE_MIN
                color_index = i + page * 64
                qlc_value = color_index * 2
                print(f"Pad note={msg.note}  indice colore={color_index}  valore QLC+ (Upper)={qlc_value}")
                draw_text(display_dev, [
                    f"Pad nota={msg.note}",
                    f"Indice colore = {color_index}",
                    f"QLC+ Valore superiore = {qlc_value}",
                ])

    except KeyboardInterrupt:
        print("\nSpengo tutti i pad...")
        for note in pad_notes():
            outport.send(mido.Message('note_on', note=note, velocity=0))
        inport.close()
        outport.close()
        close_display(display_dev)
        print("Fatto.")


if __name__ == "__main__":
    main()
