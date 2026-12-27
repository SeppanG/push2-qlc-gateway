#!/usr/bin/env python3
"""
Push 2 - Test Display (interfaccia USB bulk, NON e' MIDI)
===========================================================
Il display del Push 2 e' pilotato da un'interfaccia USB bulk separata
dalle porte MIDI. Questo script apre il device via libusb (pyusb),
manda l'header di frame e un pattern di test (barre colorate + testo)
seguendo il protocollo ufficiale Ableton:
  - 160 righe x 960 pixel, 16 bit little-endian (blu alto, rosso basso)
  - ogni riga XORata col pattern 0xFFE7F3E7 prima dell'invio
  - refresh continuo, altrimenti dopo 2s lo schermo torna nero

Le barre devono apparire, da sinistra: rosso, verde, blu, giallo, ciano.

Uso: python3 run_gateway.py --tool display-test
"""

import sys
import time

from PIL import Image, ImageDraw

from push2_common import HEIGHT, WIDTH, close_display, load_font, open_display, show_image


def make_test_image(frame_number=0):
    img = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Barre colorate di test
    bar_colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (0, 255, 255)]
    bar_w = WIDTH // len(bar_colors)
    for i, color in enumerate(bar_colors):
        draw.rectangle([i * bar_w, 0, (i + 1) * bar_w, 60], fill=color)

    # Testo di stato, cosi' vedi subito se il refresh funziona
    font = load_font(16)
    draw.text((10, 80), f"Push 2 display test - frame {frame_number}", fill=(255, 255, 255), font=font)
    draw.text((10, 100), "Se vedi questo, il protocollo USB funziona.", fill=(200, 200, 200), font=font)

    return img


def main():
    dev, reason = open_display()
    if dev is None:
        sys.exit(f"Impossibile usare il display: {reason}.")
    print("Display aperto. Invio 5 secondi di frame di test (Ctrl+C per fermare prima)...")

    # Il display si spegne se non arriva un frame ogni 2s: mandiamo un loop
    # continuo, anche con la stessa immagine, per tenerlo acceso e stabile.
    start = time.time()
    frame_number = 0
    try:
        while time.time() - start < 5:
            img = make_test_image(frame_number)
            show_image(dev, img)
            frame_number += 1
            time.sleep(1 / 30)  # ~30fps, sufficiente per un test
    except KeyboardInterrupt:
        pass
    finally:
        close_display(dev)

    print("Fatto. Lo schermo tornera' nero dopo ~2s senza altri frame.")


if __name__ == "__main__":
    main()
