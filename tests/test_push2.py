"""Test senza hardware: girano uguali su macOS, Windows e Linux."""

import json
import logging
import sys
from pathlib import Path

import mido
import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import genera_profilo  # noqa: E402
import push2_common as push2  # noqa: E402
import push2_gateway  # noqa: E402
import run_gateway  # noqa: E402


class FakePort:
    def __init__(self):
        self.sent = []

    def send(self, msg):
        self.sent.append(msg)


@pytest.fixture
def gateway():
    gw = push2_gateway.Push2Gateway("Push2 Gateway", "Push2 Gateway Feedback",
                                    str(ROOT / "config.json"), logging.getLogger("test"))
    gw.virtual_out, gw.push_outport = FakePort(), FakePort()
    gw.font_normal, gw.font_big = push2.load_font(16), push2.load_font(36)
    return gw


@pytest.mark.parametrize("names, expected", [
    (["Ableton Push 2 Live Port", "Ableton Push 2 User Port"], "Ableton Push 2 User Port"),
    (["Ableton Push 2 3", "MIDIIN2 (Ableton Push 2) 4"], "MIDIIN2 (Ableton Push 2) 4"),
    (["Ableton Push 2 3", "MIDIOUT2 (Ableton Push 2) 4"], "MIDIOUT2 (Ableton Push 2) 4"),
    (["Midi Through:Midi Through Port-0 14:0", "Ableton Push 2:Ableton Push 2 MIDI 1 24:0",
      "Ableton Push 2:Ableton Push 2 MIDI 2 24:1"], "Ableton Push 2:Ableton Push 2 MIDI 2 24:1"),
    (["Push2 Gateway 1", "Push2 Gateway Feedback 2"], None),
    ([], None),
])
def test_porta_user(names, expected):
    assert push2.pick_user_port(names) == expected


def test_nome_loopmidi_non_confonde_le_due_porte():
    names = ["Push2 Gateway Feedback 5", "Push2 Gateway 6"]
    assert push2_gateway.resolve_port_name("Push2 Gateway", names) == "Push2 Gateway 6"
    assert push2_gateway.resolve_port_name("Push2 Gateway Feedback", names) == "Push2 Gateway Feedback 5"


@pytest.mark.parametrize("color, word", [
    ((255, 0, 0), 0x001F), ((0, 255, 0), 0x07E0), ((0, 0, 255), 0xF800)])
def test_colori_display(color, word):
    payload = push2.build_frame_payload(Image.new("RGB", (960, 160), color))
    assert len(payload) == 640 * 512
    raw = np.frombuffer(payload, dtype=np.uint8) ^ np.tile(
        np.frombuffer(push2.XOR_PATTERN, dtype=np.uint8), len(payload) // 4)
    lines = raw.reshape(160, 2048)
    assert (lines[:, :1920].copy().view("<u2") == word).all()
    assert not lines[:, 1920:].any()


def test_encoder(gateway):
    gateway.handle_from_push(mido.Message("control_change", control=71, value=3))
    gateway.handle_from_push(mido.Message("control_change", control=71, value=127))
    assert [m.value for m in gateway.virtual_out.sent] == [67, 66]


def test_pulsanti_e_pad_inoltrati_aftertouch_no(gateway):
    button = mido.Message("control_change", control=85, value=127)
    pad = mido.Message("note_on", note=36, velocity=90)
    for msg in (button, pad, mido.Message("polytouch", note=36, value=50)):
        gateway.handle_from_push(msg)
    assert gateway.virtual_out.sent == [button, pad]


def test_feedback_su_led_e_display(gateway):
    gateway.handle_feedback(mido.Message("note_on", note=36, velocity=126))
    gateway.handle_feedback(mido.Message("control_change", control=71, value=100))
    assert gateway.push_outport.sent[0].velocity == 126
    assert gateway.channel_state[71] == 100
    assert gateway.render_display().getbbox() is not None


def test_setup_apre_la_palette_e_blocca_l_inoltro(gateway):
    setup = mido.Message("control_change", control=30, value=127)
    gateway.handle_from_push(setup)
    gateway.handle_from_push(mido.Message("note_on", note=36, velocity=90))
    assert gateway.mode == "palette" and gateway.virtual_out.sent == []
    gateway.handle_from_push(setup)
    assert gateway.mode == "gateway"


def test_profilo_aggiornato_e_senza_doppioni():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    numbers = [c[0] for c in genera_profilo.channels(cfg)]
    assert len(numbers) == len(set(numbers))
    profile = (ROOT / "qlc-profile" / "Push2-Gateway.qxi").read_text(encoding="utf-8")
    assert profile == genera_profilo.build_profile(cfg)


def test_strumenti_del_launcher_esistono():
    for script in run_gateway.TOOLS.values():
        assert (ROOT / script).exists()
