# push2-qlc-gateway

> **Let's give the world new ideas**, and get new fun back from the world.

*[Versione italiana](README.md)*

Turn an **Ableton Push 2** into a lighting console for
[QLC+](https://www.qlcplus.org/). The gateway is a Python program that works
both ways:

- **Push to QLC+**: encoders, buttons and pads drive the Virtual Console;
- **QLC+ to Push**: LEDs follow the state of your lights, and the display shows
  names, level bars and values, even when a scene is moving them.

![The Push 2 display showing eight channels](docs/display.png)

## Quick start

You need [Python](https://www.python.org/downloads/) 3.9 or later (up to 3.12
on Windows). Get the project with **Code → Download ZIP** or `git clone`, then:

| System | First time | Start |
|---|---|---|
| **macOS** | nothing to install | double-click `start_gateway.command` |
| **Windows** | create two [loopMIDI](https://www.tobias-erichsen.de/software/loopmidi.html) ports: `Push2 Gateway` and `Push2 Gateway Feedback` | double-click `start_gateway.bat` |
| **Linux** | add the udev rule below for the display | `./start_gateway.sh` |

The first start creates a private environment and downloads the libraries.

Linux udev rule, in `/etc/udev/rules.d/50-push2.rules`:

```
SUBSYSTEM=="usb", ATTR{idVendor}=="2982", ATTR{idProduct}=="1967", MODE="0660", TAG+="uaccess"
```

Then run `sudo udevadm control --reload-rules && sudo udevadm trigger` and
reconnect the Push. If installing `python-rtmidi` fails, run
`sudo apt install build-essential python3-dev libasound2-dev` first.

## Connect QLC+

1. Start the gateway **before** QLC+.
2. Copy `qlc-profile/Push2-Gateway.qxi` to your user profile folder:
   - macOS: `~/Library/Application Support/QLC+/InputProfiles/`
   - Windows: `%USERPROFILE%\QLC+\InputProfiles\`
   - Linux: `~/.qlcplus/inputprofiles/`
3. In QLC+, open Inputs/Outputs and pick a universe. Tick **Input** for
   `Push2 Gateway` and **Feedback** for `Push2 Gateway Feedback`. Feedback is a
   separate column from Output, and mixing them up is the usual reason LEDs
   stay dark.
4. Select the `Push2 Gateway` profile in the Profile tab.
5. Assign a control to each Virtual Console widget with auto-detect.

For a coloured LED, set the widget's custom feedback **upper value** to twice
the Push colour index (red 127 → 254, green 126 → 252, blue 125 → 250).

## What has been tested

Installation and automated tests run on macOS, Windows and Linux through GitHub
Actions. With a real Push 2, only the version this repository came from has been
used, on an Intel Mac; the fixes made for publication have passed the automated
tests only. If you try it on Windows or Linux, please open an issue and tell us
how it went.

## Tools

Run `python3 run_gateway.py --tool NAME` (Windows: `py -3 run_gateway.py --tool
NAME`) with the gateway stopped. Names: `midi-test`, `display-test`,
`color-explorer`, `color-palette`, `palette-dump`, `profilo` (rebuilds the QLC+
profile after you edit the names in `config.json`).

The **Setup** button on the Push opens a colour picker while the gateway runs.

The detailed guides in [docs](docs) are in Italian. The data sources are listed
in [docs/FONTI.md](docs/FONTI.md).

## License

[MIT](LICENSE). Independent project, not affiliated with Ableton or QLC+.
"Ableton" and "Push" are trademarks of Ableton AG.
