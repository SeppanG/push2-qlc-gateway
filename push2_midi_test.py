#!/usr/bin/env python3
"""
Push 2 - Test MIDI (User Mode)
==============================
Si collega alla porta MIDI "User" del Push 2, forza il dispositivo in
User Mode via sysex, e stampa a schermo gli eventi di encoder, pad e
pulsanti cosi' come arrivano.

Uso: python3 run_gateway.py --tool midi-test
"""

import time
import mido

from push2_common import ENCODER_CCS, decode_encoder_delta, find_push2_ports, user_mode_message

def main():
    in_name, out_name = find_push2_ports()
    if not in_name or not out_name:
        print("Push 2 non trovato. Porte MIDI visibili:")
        print("  input: ", mido.get_input_names())
        print("  output:", mido.get_output_names())
        return

    print(f"Apro input:  {in_name}")
    print(f"Apro output: {out_name}\n")

    with mido.open_input(in_name) as inport, mido.open_output(out_name) as outport:
        outport.send(user_mode_message())
        time.sleep(0.2)  # lascia il tempo al device di cambiare modalita'

        print("In ascolto... (Ctrl+C per uscire)\n")
        try:
            for msg in inport:
                if msg.type == 'control_change':
                    # Puo' essere un encoder ruotato o un pulsante premuto:
                    # si distingue dal NUMERO di CC (noto), non dal valore
                    # (un encoder puo' legittimamente mandare 0 o 127).
                    if msg.control in ENCODER_CCS:
                        delta = decode_encoder_delta(msg.value)
                        direction = "destra" if delta > 0 else "sinistra"
                        print(f"[ENCODER] cc={msg.control:3d}  delta={delta:+3d}  ({direction})")
                    else:
                        state = "premuto" if msg.value == 127 else "rilasciato"
                        print(f"[BOTTONE] cc={msg.control:3d}  {state}")

                elif msg.type == 'note_on':
                    if msg.velocity > 0:
                        print(f"[NOTE ON ] note={msg.note:3d}  vel={msg.velocity:3d}  "
                              f"(pad colpito o encoder/touchstrip toccato)")
                    else:
                        print(f"[NOTE OFF] note={msg.note:3d}  (rilascio)")

                elif msg.type == 'note_off':
                    print(f"[NOTE OFF] note={msg.note:3d}")

                elif msg.type == 'polytouch':
                    print(f"[AFTERTOUCH] note={msg.note:3d}  value={msg.value:3d}")

                elif msg.type == 'aftertouch':
                    print(f"[AFTERTOUCH GLOBALE] value={msg.value:3d}")

                elif msg.type == 'pitchwheel':
                    print(f"[TOUCH STRIP / PITCH] value={msg.pitch}")

                elif msg.type == 'sysex':
                    print(f"[SYSEX RICEVUTO] {list(msg.data)}")

        except KeyboardInterrupt:
            print("\nUscita.")


if __name__ == "__main__":
    main()
