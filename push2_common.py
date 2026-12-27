"""
push2_common.py - parti condivise da tutti gli script
=====================================================
Riconoscimento delle porte MIDI e display USB del Push 2, uguali su
macOS, Windows e Linux.

Fonte dei dati di protocollo: "Ableton Push 2 MIDI and Display Interface
Manual", https://github.com/Ableton/push-interface
"""

import re

import mido
import numpy as np
import usb.core
import usb.util
from PIL import Image, ImageFont

# --- MIDI -------------------------------------------------------------------
SYSEX_HEADER = [0x00, 0x21, 0x1D, 0x01, 0x01]
SET_MIDI_MODE = 0x0A
MODE_USER = 1

# Encoder: si riconoscono dal NUMERO di CC, mai dal valore (127 e' sia
# "pulsante premuto" sia "encoder, un passo a sinistra").
ENCODER_CCS = {14, 15, 71, 72, 73, 74, 75, 76, 77, 78, 79}

# --- Display (USB bulk, separato dal MIDI) ----------------------------------
VENDOR_ID = 0x2982
PRODUCT_ID = 0x1967
BULK_EP_OUT = 0x01
WIDTH, HEIGHT = 960, 160
LINE_PADDING_BYTES = 128
FRAME_HEADER = bytes([0xFF, 0xCC, 0xAA, 0x88] + [0x00] * 12)
XOR_PATTERN = bytes([0xE7, 0xF3, 0xE7, 0xFF])
USB_CHUNK = 16 * 1024


# --------------------------------------------------------------------------
# MIDI
# --------------------------------------------------------------------------
def decode_encoder_delta(value):
    """Complemento a 2 su 7 bit: 1..63 = destra, 64..127 = sinistra."""
    return value if value < 64 else value - 128


def push2_ports(names):
    return [n for n in names if "push 2" in n.lower() or "push2" in n.lower()]


def is_user_port(name):
    """Nomi tipici della porta User (tabella "MIDI Port Names" del manuale):
      macOS    Ableton Push 2 User Port
      Windows  MIDIIN2 (Ableton Push 2) / MIDIOUT2 (Ableton Push 2)
      Linux    Ableton Push 2:Ableton Push 2 MIDI 2 24:1   (finisce con ':1')
    """
    low = name.lower()
    return ("user" in low or "midiin2" in low or "midiout2" in low
            or re.search(r"\d+:1$", low) is not None)


def pick_user_port(names):
    """Porta User del Push 2, o la prima porta Push 2 se non e'
    riconoscibile (potrebbe essere la Live), o None se il Push non c'e'."""
    # Le nostre porte virtuali si chiamano "Push2 Gateway...": non sono il Push.
    candidates = [n for n in push2_ports(names) if "gateway" not in n.lower()]
    for name in candidates:
        if is_user_port(name):
            return name
    return candidates[0] if candidates else None


def find_push2_ports():
    """(nome input, nome output), None dove il Push 2 non e' stato trovato."""
    return pick_user_port(mido.get_input_names()), pick_user_port(mido.get_output_names())


def user_mode_message():
    return mido.Message("sysex", data=SYSEX_HEADER + [SET_MIDI_MODE, MODE_USER])


# --------------------------------------------------------------------------
# Display
# --------------------------------------------------------------------------
def find_display():
    """Cerca il display con la libusb di sistema; se manca usa quella del
    pacchetto Python 'libusb-package' (Windows, macOS e Linux).
    Solleva usb.core.NoBackendError se non c'e' nessuna libusb."""
    try:
        return usb.core.find(idVendor=VENDOR_ID, idProduct=PRODUCT_ID)
    except usb.core.NoBackendError:
        try:
            import libusb_package
        except ImportError:
            libusb_package = None
        if libusb_package is None:
            raise
        return libusb_package.find(idVendor=VENDOR_ID, idProduct=PRODUCT_ID)


def open_display():
    """Apre il display. Ritorna (device, None) oppure (None, motivo)."""
    try:
        dev = find_display()
    except usb.core.NoBackendError:
        return None, "libusb non trovata (vedi docs/INSTALLAZIONE.md)"
    if dev is None:
        return None, "display del Push 2 non trovato via USB"
    try:
        try:
            if dev.is_kernel_driver_active(0):
                dev.detach_kernel_driver(0)
        except (usb.core.USBError, NotImplementedError):
            pass
        dev.set_configuration()
        usb.util.claim_interface(dev, 0)
    except (usb.core.USBError, NotImplementedError) as exc:
        return None, f"display trovato ma non apribile: {exc} (su Linux serve la regola udev)"
    return dev, None


def close_display(dev):
    if dev is None:
        return
    try:
        usb.util.release_interface(dev, 0)
        usb.util.dispose_resources(dev)
    except usb.core.USBError:
        pass


def build_frame_payload(image):
    """Immagine PIL 960x160 -> byte pronti per il display.

    Ogni pixel e' 16 bit little-endian con il BLU nei bit alti e il ROSSO in
    quelli bassi (b5 g6 r5); ogni riga ha 128 byte di riempimento ed e'
    in XOR con E7 F3 E7 FF."""
    if image.size != (WIDTH, HEIGHT):
        raise ValueError(f"L'immagine deve essere {WIDTH}x{HEIGHT}, non {image.size}")
    rgb = np.asarray(image.convert("RGB")).astype(np.uint16)
    pixels = ((rgb[:, :, 2] >> 3) << 11) | ((rgb[:, :, 1] >> 2) << 5) | (rgb[:, :, 0] >> 3)
    line_bytes = WIDTH * 2 + LINE_PADDING_BYTES
    frame = np.zeros((HEIGHT, line_bytes), dtype=np.uint8)
    frame[:, :WIDTH * 2] = pixels.astype("<u2").view(np.uint8).reshape(HEIGHT, WIDTH * 2)
    frame ^= np.tile(np.frombuffer(XOR_PATTERN, dtype=np.uint8), line_bytes // 4)
    return frame.tobytes()


def send_frame(dev, payload):
    dev.write(BULK_EP_OUT, FRAME_HEADER, timeout=1000)
    for i in range(0, len(payload), USB_CHUNK):
        dev.write(BULK_EP_OUT, payload[i:i + USB_CHUNK], timeout=1000)


def show_image(dev, image: Image.Image):
    send_frame(dev, build_frame_payload(image))


def load_font(size):
    """Font di sistema alla dimensione richiesta, o quello di Pillow."""
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)
