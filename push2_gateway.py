#!/usr/bin/env python3
"""
Push2 Gateway v2 - ponte BIDIREZIONALE Push2 <-> QLC+
========================================================
Rispetto alla v1, aggiunge il percorso di ritorno:

    Push2 -> [porta virtuale OUT "Push2 Gateway"] -> QLC+ (input)
    QLC+ (output) -> [porta virtuale IN "Push2 Gateway Feedback"] -> Push2

Quando QLC+ manda un messaggio di feedback (fader/pulsante), il gateway:
  - se e' un pad/tasto: accende/spegne/colora il LED corrispondente sul
    Push2 mandando un Note On con velocity = indice colore (0=spento)
  - se e' un encoder/canale mappato in config.json: aggiorna lo stato
    interno e ridisegna il display con etichetta + valore corrente

Avvio consigliato (crea l'ambiente e installa le dipendenze da solo):
    python3 run_gateway.py          (Windows: py -3 run_gateway.py)

Setup QLC+: vedi docs/QLC-SETUP.md. In breve, "Push2 Gateway" va spuntata
nella colonna Input e "Push2 Gateway Feedback" nella colonna Feedback
(NON in Output) dello stesso universo.

Etichette: config.json. La sezione "encoders" da' i nomi mostrati sul
display; "buttons" e "pads" servono a generare il profilo per QLC+ con
genera_profilo.py. Se il file manca, il gateway parte con nomi generici.
"""

import argparse
import json
import logging
import logging.handlers
import re
import sys
import threading
import time

import mido
import usb.core
from PIL import Image, ImageDraw, ImageFont

import push2_common as push2
from push2_common import ENCODER_CCS, HEIGHT, WIDTH

ENCODER_MIN, ENCODER_MAX = 0, 127
DISPLAY_RETRY_SECONDS = 5

# Su Windows rtmidi non crea porte virtuali: servono due porte loopMIDI
# con i nomi sotto. Su macOS/Linux le porte virtuali nascono da sole.
USE_LOOPMIDI_ON_WINDOWS = sys.platform.startswith("win")
LOOPMIDI_OUT_NAME = "Push2 Gateway"
LOOPMIDI_FEEDBACK_NAME = "Push2 Gateway Feedback"

# --------------------------------------------------------------------------
# Modalita' PALETTE (selettore colori con il tasto Setup)
# --------------------------------------------------------------------------
SETUP_CC = 30                # tasto "Setup" (vedi mappa ufficiale)
PALETTE_PAGE_UP_CC = 55      # Octave Up: pagina 2 (indici 64-127)
PALETTE_PAGE_DOWN_CC = 54    # Octave Down: pagina 1 (indici 0-63)

# Indici "colore" da mandare al LED del tasto Setup per indicare la
# modalita' attiva. Setup ha LED bianco/monocromatico secondo la mappa
# ufficiale (non RGB) -- questi valori potrebbero quindi apparire solo
# come acceso/spento o intensita' diversa invece di verde/rosso veri.
# Se sul tuo Push appare comunque un colore, ottimo; se no, e' un
# limite hardware del tasto, non un bug del gateway.
SETUP_LED_GATEWAY_MODE = 20   # tentativo "verde"
SETUP_LED_PALETTE_MODE = 5    # tentativo "rosso"

# I 3 encoder "esterni" (non allineati sopra il display): Tempo, Swing,
# Master Volume. Per questi si usa il popup orizzontale a scomparsa
# invece di una colonna fissa.
ENCODER_OUTER_CCS = {14, 15, 79}

# Mappa CC -> colonna fisica (0-7), per allineare le 8 barre verticali
# esattamente sotto l'encoder corrispondente sul dispositivo.
ENCODER_COLUMN = {71: 0, 72: 1, 73: 2, 74: 3, 75: 4, 76: 5, 77: 6, 78: 7}


# --------------------------------------------------------------------------
# Logging
# --------------------------------------------------------------------------
def setup_logging(log_path: str, verbose: bool) -> logging.Logger:
    logger = logging.getLogger("push2gateway")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

    fh = logging.handlers.RotatingFileHandler(log_path, maxBytes=2 * 1024 * 1024, backupCount=5, encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(fmt)
    logger.addHandler(ch)
    return logger


def resolve_port_name(wanted, names):
    """Nome esatto se presente, altrimenti il nome voluto seguito SOLO da un
    indice numerico (Windows aggiunge ' 6': 'Push2 Gateway 6'). Il confronto
    e' stretto apposta: 'Push2 Gateway' NON deve combaciare con
    'Push2 Gateway Feedback 5'. Ritorna None se non trovato."""
    if wanted in names:
        return wanted
    pattern = re.compile(r"^" + re.escape(wanted) + r"(\s+\d+)?$", re.IGNORECASE)
    for n in names:
        if pattern.match(n):
            return n
    return None


# --------------------------------------------------------------------------
# Gateway
# --------------------------------------------------------------------------
class Push2Gateway:
    def __init__(self, virtual_out_name, virtual_feedback_name, config_path, logger,
                 push_in_name=None, push_out_name=None):
        self.push_in_override = push_in_name     # nomi porta forzati da CLI (opzionali)
        self.push_out_override = push_out_name
        self.virtual_out_name = virtual_out_name
        self.virtual_feedback_name = virtual_feedback_name
        self.log = logger

        self.inport = None          # Push2 -> noi (eventi hardware)
        self.push_outport = None    # noi -> Push2 (sysex, LED)
        self.virtual_out = None     # noi -> QLC+ (eventi tradotti)
        self.feedback_in = None     # QLC+ -> noi (valori/stati da riflettere)
        self.display_dev = None     # noi -> display Push2 (USB bulk)

        self.encoder_values = {}
        self.channel_state = {}     # cc/note -> ultimo valore ricevuto da QLC+
        self.labels = {}            # cc/note -> etichetta leggibile
        self.pad_note_range = (36, 99)

        self.stop_event = threading.Event()
        self.display_dirty = threading.Event()

        self.mode = 'gateway'       # 'gateway' oppure 'palette'
        self.palette_page = 0       # 0 = indici 0-63, 1 = indici 64-127
        self.font_normal = None
        self.font_big = None

        # Popup a scomparsa per i 3 encoder "esterni" (Tempo=14, Swing=15,
        # Master Volume=79), che non hanno una posizione fissa sopra il
        # display come gli 8 principali.
        self.overlay_channel = None
        self.overlay_expire_time = 0
        self.OVERLAY_DURATION = 2.5  # secondi prima che sparisca

        self.load_config(config_path)

    # ---- config -------------------------------------------------------
    def load_config(self, path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            self.labels = {int(k): v for k, v in cfg.get("encoders", {}).items()}
            rng = cfg.get("pads_note_range")
            if rng and len(rng) == 2:
                self.pad_note_range = tuple(rng)
            self.log.info(f"Config caricata da {path}: {len(self.labels)} etichette")
        except FileNotFoundError:
            self.log.warning(f"Config {path} non trovata, uso etichette generiche.")
        except Exception:
            self.log.exception(f"Errore caricando config {path}, uso etichette generiche.")

    # ---- connessione ----------------------------------------------------
    def find_push2_ports(self):
        auto_in, auto_out = push2.find_push2_ports()
        in_name = self.push_in_override or auto_in
        out_name = self.push_out_override or auto_out
        for name, forced, option in ((in_name, self.push_in_override, "--push-in"),
                                     (out_name, self.push_out_override, "--push-out")):
            if name and not forced and not push2.is_user_port(name):
                self.log.warning(f"Porta User del Push non riconosciuta con certezza (scelta: {name}). "
                                 f"Se non risponde guarda --list-ports e usa {option}.")
        return in_name, out_name

    def connect(self):
        in_name, out_name = self.find_push2_ports()
        if not in_name or not out_name:
            raise RuntimeError(
                f"Push2 non trovato. Input: {mido.get_input_names()} - Output: {mido.get_output_names()}"
            )

        self.log.info(f"Apro Push2 input:  {in_name}")
        self.log.info(f"Apro Push2 output: {out_name}")
        self.inport = mido.open_input(in_name)
        self.push_outport = mido.open_output(out_name)
        self.push_outport.send(push2.user_mode_message())
        self.log.info("Push2 in User Mode")
        time.sleep(0.2)

        if USE_LOOPMIDI_ON_WINDOWS:
            outs, ins = mido.get_output_names(), mido.get_input_names()
            lm_out = resolve_port_name(LOOPMIDI_OUT_NAME, outs)
            lm_fb = resolve_port_name(LOOPMIDI_FEEDBACK_NAME, ins)
            if not lm_out or not lm_fb:
                raise RuntimeError(
                    "Porte loopMIDI non trovate. Apri loopMIDI e crea due porte chiamate ESATTAMENTE "
                    f"'{LOOPMIDI_OUT_NAME}' e '{LOOPMIDI_FEEDBACK_NAME}' (loopMIDI deve restare aperto). "
                    f"Mancanti: {[n for n, f in ((LOOPMIDI_OUT_NAME, lm_out), (LOOPMIDI_FEEDBACK_NAME, lm_fb)) if not f]}. "
                    f"Output visibili: {outs} - Input visibili: {ins}")
            self.log.info(f"Porte loopMIDI: OUT='{lm_out}' (verso QLC+), IN='{lm_fb}' (feedback da QLC+)")
            self.virtual_out = mido.open_output(lm_out)
            self.feedback_in = mido.open_input(lm_fb)
        else:
            self.log.info(f"Creo porta virtuale OUT (letta da QLC+): {self.virtual_out_name}")
            self.virtual_out = mido.open_output(self.virtual_out_name, virtual=True)
            self.log.info(f"Creo porta virtuale IN (feedback da QLC+): {self.virtual_feedback_name}")
            self.feedback_in = mido.open_input(self.virtual_feedback_name, virtual=True)

        self.display_dev, reason = push2.open_display()
        if self.display_dev is None:
            self.log.warning(f"Proseguo SENZA display: {reason}.")
        self.font_normal = push2.load_font(16)
        self.font_big = push2.load_font(36)

        # LED Setup acceso in modalita' gateway all'avvio
        self.push_outport.send(mido.Message('control_change', control=SETUP_CC, value=SETUP_LED_GATEWAY_MODE))

    def close(self):
        for p in (self.inport, self.push_outport, self.virtual_out, self.feedback_in):
            try:
                if p:
                    p.close()
            except Exception:
                self.log.exception("Errore chiudendo una porta")
        push2.close_display(self.display_dev)
        self.display_dev = None

    # ---- Push2 -> QLC+ ----------------------------------------------------
    def handle_from_push(self, msg):
        try:
            # Tasto Setup: toggle modalita' palette colori (intercettato
            # PRIMA di tutto, non va mai inoltrato a QLC+)
            if msg.type == 'control_change' and msg.control == SETUP_CC and msg.value == 127:
                self.toggle_palette_mode()
                return

            # In modalita' palette, tutto il resto degli input viene
            # gestito qui (scelta colore/pagina) e NON inoltrato a QLC+.
            if self.mode == 'palette':
                self.handle_palette_input(msg)
                return

            if msg.type == 'control_change':
                if msg.control not in ENCODER_CCS:
                    self.virtual_out.send(msg)
                    self.log.info(f"PULSANTE cc={msg.control} val={msg.value}")
                else:
                    delta = push2.decode_encoder_delta(msg.value)
                    current = self.encoder_values.get(msg.control, 64)
                    new_val = max(ENCODER_MIN, min(ENCODER_MAX, current + delta))
                    self.encoder_values[msg.control] = new_val
                    self.virtual_out.send(mido.Message('control_change', control=msg.control, value=new_val))
                    self.log.info(f"ENCODER cc={msg.control} delta={delta:+d} -> {new_val}")

            elif msg.type in ('note_on', 'note_off'):
                self.virtual_out.send(msg)
                self.log.info(f"PAD/TASTO note={msg.note} type={msg.type} vel={getattr(msg, 'velocity', '')}")

            elif msg.type in ('polytouch', 'aftertouch'):
                # Pressione continua dei pad: NON inoltrata a QLC+ (confondeva
                # il rilevamento automatico: nota 92 -> canale 221).
                self.log.debug(f"AFTERTOUCH ignorato: {msg}")

            elif msg.type == 'pitchwheel':
                self.virtual_out.send(msg)
                self.log.debug(f"ALTRO: {msg}")

            elif msg.type == 'sysex':
                self.log.debug(f"SYSEX da Push2 ignorato: {list(msg.data)}")

        except Exception:
            self.log.exception(f"Errore gestendo messaggio da Push2: {msg}")

    # ---- Modalita' PALETTE (selezione colore col tasto Setup) --------------
    def toggle_palette_mode(self):
        if self.mode == 'gateway':
            self.mode = 'palette'
            self.palette_page = 0
            self.log.info("Modalita' PALETTE attivata (tasto Setup)")
            self.push_outport.send(mido.Message('control_change', control=SETUP_CC, value=SETUP_LED_PALETTE_MODE))
            self.draw_palette_pads()
            self.draw_palette_intro()
        else:
            self.mode = 'gateway'
            self.log.info("Modalita' GATEWAY ripristinata (tasto Setup)")
            self.push_outport.send(mido.Message('control_change', control=SETUP_CC, value=SETUP_LED_GATEWAY_MODE))
            self.clear_pads()
            self.display_dirty.set()  # richiede al thread display di ridisegnare lo stato normale

    def draw_palette_pads(self):
        note_lo, note_hi = self.pad_note_range
        note = note_lo
        for i in range(note_hi - note_lo + 1):
            color_index = i + self.palette_page * 64
            self.push_outport.send(mido.Message('note_on', note=note, velocity=color_index))
            note += 1
            time.sleep(0.003)

    def clear_pads(self):
        note_lo, note_hi = self.pad_note_range
        for note in range(note_lo, note_hi + 1):
            self.push_outport.send(mido.Message('note_on', note=note, velocity=0))

    def draw_palette_intro(self):
        if not self.display_dev:
            return
        img = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
        draw = ImageDraw.Draw(img)
        page_label = "0-63" if self.palette_page == 0 else "64-127"
        draw.text((20, 20), f"MODALITA' PALETTE - pagina indici {page_label}", fill=(255, 255, 255), font=self.font_normal)
        draw.text((20, 55), "Premi un pad per vedere il colore", fill=(180, 180, 180), font=self.font_normal)
        draw.text((20, 85), "Octave Up/Down = cambia pagina", fill=(180, 180, 180), font=self.font_normal)
        draw.text((20, 115), "Setup = torna alla modalita' gateway", fill=(180, 180, 180), font=self.font_normal)
        push2.show_image(self.display_dev, img)

    def draw_palette_color(self, note, color_index):
        if not self.display_dev:
            return
        qlc_value = color_index * 2
        img = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
        draw = ImageDraw.Draw(img)
        # Testo grande (font_big, almeno il doppio del default) con il
        # numero dell'indice colore scelto
        draw.text((20, 15), f"Colore: {color_index}", fill=(255, 255, 255), font=self.font_big)
        draw.text((20, 75), f"Pad nota: {note}", fill=(180, 180, 180), font=self.font_normal)
        draw.text((20, 100), f"QLC+ Valore superiore: {qlc_value}", fill=(0, 255, 150), font=self.font_normal)
        push2.show_image(self.display_dev, img)

    def handle_palette_input(self, msg):
        note_lo, note_hi = self.pad_note_range
        try:
            if msg.type == 'control_change' and msg.value == 127:
                if msg.control == PALETTE_PAGE_UP_CC and self.palette_page == 0:
                    self.palette_page = 1
                    self.draw_palette_pads()
                    self.draw_palette_intro()
                    self.log.info("Palette: pagina 2 (indici 64-127)")
                elif msg.control == PALETTE_PAGE_DOWN_CC and self.palette_page == 1:
                    self.palette_page = 0
                    self.draw_palette_pads()
                    self.draw_palette_intro()
                    self.log.info("Palette: pagina 1 (indici 0-63)")

            elif msg.type == 'note_on' and msg.velocity > 0 and note_lo <= msg.note <= note_hi:
                color_index = (msg.note - note_lo) + self.palette_page * 64
                self.log.info(f"Palette: pad note={msg.note} -> indice colore={color_index}")
                self.draw_palette_color(msg.note, color_index)

        except Exception:
            self.log.exception(f"Errore in modalita' palette: {msg}")

    # ---- QLC+ -> Push2 (LED + display) ------------------------------------
    def handle_feedback(self, msg):
        try:
            note_lo, note_hi = self.pad_note_range

            # Mentre siamo in modalita' palette, non scriviamo LED sul Push
            # (lasciamo la palette visibile), ma continuiamo a registrare lo
            # stato canale per quando si torna in modalita' gateway.
            suppress_led_write = (self.mode == 'palette')

            if msg.type in ('note_on', 'note_off'):
                velocity = getattr(msg, 'velocity', 0) if msg.type == 'note_on' else 0
                if not suppress_led_write:
                    if note_lo <= msg.note <= note_hi:
                        # Pad: Note On con velocity = indice colore (0 = spento)
                        self.push_outport.send(mido.Message('note_on', note=msg.note, velocity=velocity))
                        self.log.info(f"LED PAD note={msg.note} -> colore/velocity={velocity}")
                    else:
                        # Molti pulsanti Push2 sono anch'essi Note-based:
                        # stesso meccanismo, velocity=0 spento, >0 acceso/colore.
                        self.push_outport.send(mido.Message('note_on', note=msg.note, velocity=velocity))
                        self.log.info(f"LED TASTO note={msg.note} -> velocity={velocity}")

            elif msg.type == 'control_change':
                # Alcuni pulsanti Push2 (i piu' semplici, non RGB) si accendono
                # via CC anziche' Note. Inoltradiamo il valore come brightness.
                if not suppress_led_write:
                    self.push_outport.send(msg)
                    self.log.info(f"LED/CC cc={msg.control} -> valore={msg.value}")

                # Se il CC e' mappato in config, e' un "canale" da mostrare a
                # display (es. dimmer, pan/tilt) piuttosto che un pulsante.
                if msg.control in self.labels:
                    self.channel_state[msg.control] = msg.value
                    if msg.control in ENCODER_OUTER_CCS:
                        # Encoder "esterno" (Tempo/Swing/Master): popup a
                        # scomparsa invece della colonna fissa.
                        self.overlay_channel = msg.control
                        self.overlay_expire_time = time.time() + self.OVERLAY_DURATION
                    self.display_dirty.set()

        except Exception:
            self.log.exception(f"Errore gestendo feedback da QLC+: {msg}")

        # --- DIAGNOSTICA: log grezzo di TUTTO cio' che arriva da QLC+ ---
        # Utile per capire esattamente che identificativi (note/cc/channel/
        # value) sta mandando QLC+ come feedback, cosi' da costruire la
        # mappatura corretta verso i comandi nativi Push2. Puoi rimuovere
        # o silenziare (usa --verbose per vederlo, altrimenti resta solo
        # nel file di log a livello DEBUG).
        self.log.debug(
            f"RAW FEEDBACK QLC+ -> type={msg.type} "
            f"note={getattr(msg, 'note', None)} "
            f"control={getattr(msg, 'control', None)} "
            f"channel={getattr(msg, 'channel', None)} "
            f"value={getattr(msg, 'value', getattr(msg, 'velocity', None))}"
        )

    # ---- display: rendering testo -----------------------------------------
    def render_display(self):
        img = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
        draw = ImageDraw.Draw(img)
        font = self.font_normal or ImageFont.load_default()

        if not self.channel_state:
            draw.text((10, 70), "In attesa di feedback da QLC+...", fill=(150, 150, 150), font=font)
            return img

        # 8 colonne FISSE, allineate alla posizione fisica reale degli
        # encoder 71-78 sopra il display (non "i primi 8 canali").
        col_width = WIDTH // 8
        bar_top, bar_bottom = 35, 140
        bar_height = bar_bottom - bar_top
        bar_width = min(28, col_width - 20)

        for cc, col in ENCODER_COLUMN.items():
            if cc not in self.channel_state:
                continue
            value = self.channel_state[cc]
            label = self.labels.get(cc, f"CC {cc}")
            cx = col * col_width + col_width // 2

            label_short = label[:12]
            text_w = draw.textlength(label_short, font=font) if hasattr(draw, "textlength") else len(label_short) * 8
            draw.text((cx - text_w / 2, 5), label_short, fill=(255, 255, 255), font=font)

            bx0 = cx - bar_width // 2
            bx1 = cx + bar_width // 2
            draw.rectangle([bx0, bar_top, bx1, bar_bottom], outline=(90, 90, 90))

            filled_h = int(bar_height * (value / 127))
            fy0 = bar_bottom - filled_h
            if filled_h > 0:
                draw.rectangle([bx0 + 2, fy0, bx1 - 2, bar_bottom - 1], fill=(0, 200, 120))

            value_text = f"{value}"
            vt_w = draw.textlength(value_text, font=font) if hasattr(draw, "textlength") else len(value_text) * 8
            draw.text((cx - vt_w / 2, bar_bottom + 5), value_text, fill=(0, 255, 150), font=font)

        # Popup a scomparsa per Tempo/Swing/Master Volume, disegnato
        # SOPRA le barre (le copre, sfondo nero) al centro del display.
        if self.overlay_channel is not None:
            if time.time() < self.overlay_expire_time:
                self._draw_overlay(draw, self.overlay_channel)
            else:
                self.overlay_channel = None

        return img

    def _draw_overlay(self, draw, cc):
        value = self.channel_state.get(cc, 0)
        label = self.labels.get(cc, f"CC {cc}")

        # ~56mm di larghezza (conversione approssimata sulla base della
        # risoluzione 960x160 del display Push2, circa 5.7 px/mm).
        box_w, box_h = 320, 90
        box_x0 = (WIDTH - box_w) // 2
        box_y0 = (HEIGHT - box_h) // 2
        box_x1 = box_x0 + box_w
        box_y1 = box_y0 + box_h

        # Sfondo nero pieno + bordo sottile: copre le barre sottostanti.
        draw.rectangle([box_x0, box_y0, box_x1, box_y1], fill=(0, 0, 0), outline=(130, 130, 130), width=1)

        font = self.font_normal or ImageFont.load_default()
        label_short = label[:22]
        lw = draw.textlength(label_short, font=font) if hasattr(draw, "textlength") else len(label_short) * 8
        draw.text((box_x0 + box_w / 2 - lw / 2, box_y0 + 8), label_short, fill=(255, 255, 255), font=font)

        # Livello orizzontale, sotto il nome
        margin = 16
        lbx0 = box_x0 + margin
        lbx1 = box_x1 - margin
        lby0 = box_y0 + 34
        lby1 = box_y0 + 52
        draw.rectangle([lbx0, lby0, lbx1, lby1], outline=(100, 100, 100))
        filled_w = int((lbx1 - lbx0) * (value / 127))
        if filled_w > 0:
            draw.rectangle([lbx0 + 1, lby0 + 1, lbx0 + filled_w - 1, lby1 - 1], fill=(0, 200, 120))

        # Valore numerico, sotto il livello
        value_text = f"{value}"
        vw = draw.textlength(value_text, font=font) if hasattr(draw, "textlength") else len(value_text) * 8
        draw.text((box_x0 + box_w / 2 - vw / 2, lby1 + 8), value_text, fill=(0, 255, 150), font=font)

    def display_loop(self):
        """Ridisegna il display (che si spegne dopo 2 s senza frame). Se il
        cavo viene staccato, avvisa una volta sola e ritenta ogni 5 s."""
        self.log.info("Thread display avviato.")
        last_draw = 0
        next_retry = time.time() + DISPLAY_RETRY_SECONDS
        while not self.stop_event.is_set():
            if self.display_dev is None:
                if time.time() >= next_retry:
                    next_retry = time.time() + DISPLAY_RETRY_SECONDS
                    self.display_dev, _ = push2.open_display()
                    if self.display_dev is not None:
                        self.log.info("Display del Push 2 collegato.")
                        self.display_dirty.set()
                time.sleep(0.1)
                continue
            if self.mode != 'gateway':
                time.sleep(0.1)
                continue
            overlay_active = (self.overlay_channel is not None and time.time() < self.overlay_expire_time)
            redraw_interval = 0.2 if overlay_active else 1.5
            if self.display_dirty.is_set() or (time.time() - last_draw > redraw_interval):
                self.display_dirty.clear()
                last_draw = time.time()
                try:
                    push2.show_image(self.display_dev, self.render_display())
                except usb.core.USBError as exc:
                    self.log.warning(f"Display scollegato ({exc}): ritento ogni {DISPLAY_RETRY_SECONDS}s.")
                    push2.close_display(self.display_dev)
                    self.display_dev = None
                    next_retry = time.time() + DISPLAY_RETRY_SECONDS
                except Exception:
                    self.log.exception("Errore aggiornando il display")
            time.sleep(0.1)

    # ---- loops principali ---------------------------------------------------
    def push_loop(self):
        self.log.info("Thread Push2 -> QLC+ avviato.")
        for msg in self.inport:
            if self.stop_event.is_set():
                break
            self.handle_from_push(msg)

    def feedback_loop(self):
        self.log.info("Thread QLC+ -> Push2 (feedback) avviato.")
        for msg in self.feedback_in:
            if self.stop_event.is_set():
                break
            self.handle_feedback(msg)

    def run(self):
        threads = [
            threading.Thread(target=self.push_loop, daemon=True, name="push"),
            threading.Thread(target=self.feedback_loop, daemon=True, name="feedback"),
            threading.Thread(target=self.display_loop, daemon=True, name="display"),
        ]
        for t in threads:
            t.start()

        self.log.info("Gateway attivo su entrambe le direzioni. Ctrl+C per uscire.")
        core_threads = [t for t in threads if t.name != "display"]
        try:
            while all(t.is_alive() for t in core_threads):
                time.sleep(0.5)
        except KeyboardInterrupt:
            self.log.info("Interruzione richiesta dall'utente.")
        finally:
            self.stop_event.set()


# --------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Push2 <-> QLC+ Gateway bidirezionale")
    parser.add_argument("--virtual-name", default="Push2 Gateway", help="Porta virtuale Push2->QLC+")
    parser.add_argument("--feedback-name", default="Push2 Gateway Feedback", help="Porta virtuale QLC+->Push2")
    parser.add_argument("--config", default="config.json", help="File di mappatura CC -> etichette")
    parser.add_argument("--log", default="push2_gateway.log")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--retry-seconds", type=int, default=5)
    parser.add_argument("--push-in", default=None, help="Nome esatto porta MIDI IN del Push (se l'auto-rilevamento sbaglia)")
    parser.add_argument("--push-out", default=None, help="Nome esatto porta MIDI OUT del Push")
    parser.add_argument("--list-ports", action="store_true", help="Elenca le porte MIDI visibili ed esce")
    args = parser.parse_args()

    if args.list_ports:
        try:
            print("Porte MIDI di input: ", mido.get_input_names())
            print("Porte MIDI di output:", mido.get_output_names())
        except Exception as exc:
            print(f"Impossibile leggere le porte MIDI: {exc}")
        return

    logger = setup_logging(args.log, args.verbose)
    logger.info("=" * 60)
    logger.info("Avvio Push2 Gateway v2 (bidirezionale)")
    logger.info("=" * 60)

    while True:
        gw = Push2Gateway(args.virtual_name, args.feedback_name, args.config, logger,
                          push_in_name=args.push_in, push_out_name=args.push_out)
        try:
            gw.connect()
            gw.run()
            break
        except KeyboardInterrupt:
            break
        except Exception as exc:
            logger.error(f"Connessione persa o fallita: {exc}")
            logger.info(f"Riprovo tra {args.retry_seconds}s...")
            time.sleep(args.retry_seconds)
        finally:
            gw.close()

    logger.info("Gateway terminato.")


if __name__ == "__main__":
    main()