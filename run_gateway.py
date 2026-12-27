#!/usr/bin/env python3
"""
Avvio del solo Push2 Gateway - macOS / Windows / Linux
=========================================================
Un unico comando, uguale su tutti i sistemi:

    python3 run_gateway.py            (macOS / Linux)
    py -3 run_gateway.py              (Windows)

Cosa fa, nell'ordine:
  1. Trova l'ambiente virtuale del progetto (.venv in questa cartella o
     in quella superiore); se non esiste lo crea in ./.venv
  2. Controlla le dipendenze Python e, se mancano, le installa da
     requirements.txt
  3. Su macOS, se c'e' la libusb di Homebrew, la rende visibile a Python
     (altrimenti si usa quella del pacchetto libusb-package)
  4. Lancia push2_gateway.py dalla cartella del progetto, cosi'
     config.json e il file di log si trovano sempre

Tutti gli argomenti non riconosciuti vengono passati al gateway:

    python3 run_gateway.py --verbose
    python3 run_gateway.py --list-ports
    python3 run_gateway.py --push-in "nome porta" --push-out "nome porta"

Opzioni del launcher:
    --tool NOME    lancia uno strumento invece del gateway:
                   midi-test, display-test, color-explorer, color-palette,
                   palette-dump, profilo
    --reinstall    reinstalla le dipendenze anche se sembrano presenti
    --venv PATH    usa questo ambiente virtuale invece di cercarlo

Richiede solo Python 3.9+ (usa soltanto la libreria standard).
"""

import os
import subprocess
import sys
import venv
from pathlib import Path

HERE = Path(__file__).resolve().parent
GATEWAY = HERE / "push2_gateway.py"
REQUIREMENTS = HERE / "requirements.txt"

IS_WINDOWS = os.name == "nt"
IS_MAC = sys.platform == "darwin"

DEPS_CHECK = "import mido, rtmidi, usb.core, PIL, numpy, libusb_package"

TOOLS = {
    "midi-test": "push2_midi_test.py",
    "display-test": "push2_display_test.py",
    "color-explorer": "push2_color_explorer.py",
    "color-palette": "push2_color_palette_test.py",
    "palette-dump": "push2_palette_dump.py",
    "profilo": "genera_profilo.py",
}


# python-rtmidi pubblica pacchetti precompilati per Windows solo fino a
# Python 3.12. Con 3.13+ pip proverebbe a compilarlo e fallirebbe senza
# Visual Studio: per questo su Windows si preferisce un Python <= 3.12.
WIN_WHEEL_MAX = (3, 12)


def find_windows_python():
    """Cerca (tramite il launcher 'py') un Python 3.12/3.11/3.10."""
    for ver in ("3.12", "3.11", "3.10"):
        try:
            r = subprocess.run(["py", f"-{ver}", "-c", "import sys; print(sys.executable)"],
                               capture_output=True, text=True)
        except FileNotFoundError:
            return None
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    return None


def python_version(py: Path):
    r = subprocess.run([str(py), "-c", "import sys; print(sys.version_info[0], sys.version_info[1])"],
                       capture_output=True, text=True)
    try:
        major, minor = r.stdout.split()
        return int(major), int(minor)
    except ValueError:
        return None


WIN_PYTHON_HELP = """
[launcher] PROBLEMA: su Windows serve Python 3.12 (o 3.11 / 3.10).
  Il pacchetto python-rtmidi non ha versioni precompilate per Python 3.13 o
  piu' recente, e compilarlo richiede Visual Studio.

  Cosa fare:
    1. Installa Python 3.12:   winget install Python.Python.3.12
       (oppure scaricalo da https://www.python.org/downloads/windows/ )
    2. Cancella la cartella .venv del progetto:   rmdir /s /q .venv
    3. Rilancia start_gateway.bat: usera' da solo Python 3.12.
"""


def venv_python(venv_dir: Path) -> Path:
    return venv_dir / ("Scripts/python.exe" if IS_WINDOWS else "bin/python")


def find_or_create_venv(explicit=None) -> Path:
    if explicit:
        py = venv_python(Path(explicit).expanduser().resolve())
        if not py.exists():
            sys.exit(f"Ambiente virtuale non valido: {py} non esiste.")
        return py

    for candidate in (HERE / ".venv", HERE.parent / ".venv"):
        py = venv_python(candidate)
        if py.exists():
            print(f"[launcher] Ambiente virtuale: {candidate}")
            return py

    target = HERE / ".venv"
    print(f"[launcher] Nessun ambiente virtuale trovato: lo creo in {target}")
    if IS_WINDOWS and sys.version_info[:2] > WIN_WHEEL_MAX:
        interpreter = find_windows_python()
        if not interpreter:
            print(WIN_PYTHON_HELP)
            sys.exit(1)
        print(f"[launcher] Uso Python compatibile: {interpreter}")
        subprocess.check_call([interpreter, "-m", "venv", str(target)])
    else:
        venv.EnvBuilder(with_pip=True).create(target)
    return venv_python(target)


def deps_ok(py: Path) -> bool:
    result = subprocess.run([str(py), "-c", DEPS_CHECK], capture_output=True)
    return result.returncode == 0


def install_deps(py: Path):
    if not REQUIREMENTS.exists():
        sys.exit(f"requirements.txt non trovato in {HERE}")
    print("[launcher] Installo le dipendenze (puo' richiedere un minuto)...")
    cmd = [str(py), "-m", "pip", "install", "-r", str(REQUIREMENTS)]
    if IS_WINDOWS:
        cmd.append("--only-binary=:all:")   # niente compilazioni: o c'e' il pacchetto pronto o si ferma subito
    code = subprocess.call(cmd)
    if code != 0:
        if sys.platform.startswith("linux"):
            print("[launcher] Su Linux, se manca il pacchetto pronto di python-rtmidi, servono gli strumenti\n"
                  "           di compilazione:  sudo apt install build-essential python3-dev libasound2-dev")
        ver = python_version(py)
        if IS_WINDOWS and ver and ver > WIN_WHEEL_MAX:
            print(WIN_PYTHON_HELP)
            print(f"  (il tuo ambiente usa Python {ver[0]}.{ver[1]})")
        sys.exit("Installazione dipendenze fallita: controlla la connessione e riprova.")


def build_env() -> dict:
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"

    if IS_MAC:
        # Percorsi Homebrew di libusb: Intel e Apple Silicon.
        lib_dirs = [p for p in ("/opt/homebrew/opt/libusb/lib", "/usr/local/opt/libusb/lib")
                    if Path(p).exists()]
        if lib_dirs:
            existing = env.get("DYLD_LIBRARY_PATH")
            env["DYLD_LIBRARY_PATH"] = ":".join(lib_dirs + ([existing] if existing else []))
    return env


def main():
    args = sys.argv[1:]

    reinstall = "--reinstall" in args
    args = [a for a in args if a != "--reinstall"]

    explicit_venv = None
    if "--venv" in args:
        i = args.index("--venv")
        try:
            explicit_venv = args[i + 1]
        except IndexError:
            sys.exit("--venv richiede un percorso.")
        del args[i:i + 2]

    script = GATEWAY
    if "--tool" in args:
        i = args.index("--tool")
        name = args[i + 1] if i + 1 < len(args) else None
        if name not in TOOLS:
            sys.exit(f"--tool richiede uno di questi nomi: {', '.join(TOOLS)}")
        script = HERE / TOOLS[name]
        del args[i:i + 2]

    if not script.exists():
        sys.exit(f"{script.name} non trovato in {HERE}")

    py = find_or_create_venv(explicit_venv)

    if reinstall or not deps_ok(py):
        install_deps(py)
        if not deps_ok(py):
            sys.exit("Le dipendenze risultano ancora mancanti dopo l'installazione.")

    cmd = [str(py), str(script), *args]
    print(f"[launcher] Avvio {script.name} (Ctrl+C per fermarlo)\n", flush=True)

    proc = subprocess.Popen(cmd, cwd=str(HERE), env=build_env())
    try:
        code = proc.wait()
    except KeyboardInterrupt:
        # Il Ctrl+C arriva anche al gateway, che si chiude in modo pulito.
        code = proc.wait()
    sys.exit(code)


if __name__ == "__main__":
    main()