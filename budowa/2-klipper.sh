#!/bin/bash
set -e
# Klipper, Moonraker i KlipperScreen (jako użytkownik drukarka)
export LC_ALL=C.UTF-8 HOME=/home/drukarka PIP_DISABLE_PIP_VERSION_CHECK=1
cd ~
python3 -m venv klippy-env;  klippy-env/bin/pip -q install -r klipper/scripts/klippy-requirements.txt numpy
python3 -m venv moonraker-env; (cd moonraker/scripts; ~/moonraker-env/bin/pip -q install -r moonraker-requirements.txt; ~/moonraker-env/bin/pip -q install "msgspec>=0.18" uvloop || true)
python3 -m venv KlipperScreen-env; KlipperScreen-env/bin/pip -q install -r KlipperScreen/scripts/KlipperScreen-requirements.txt
klippy-env/bin/python -c 'import sys; sys.path.insert(0,"klipper/klippy"); import chelper; chelper.get_ffi(); print("chelper ok")'
klippy-env/bin/python -m compileall -q klipper/klippy
mkdir -p mainsail printer_data/{config,logs,gcodes,comms,certs,systemd,database}; unzip -q -o /tmp/mainsail.zip -d mainsail
ln -sf ~/mainsail-config/mainsail.cfg printer_data/config/mainsail.cfg
