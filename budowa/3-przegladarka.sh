#!/bin/bash
# przeglądarka, dźwięk i filmy
set -e; export DEBIAN_FRONTEND=noninteractive LC_ALL=C
apt-get install -y -q --no-install-recommends gir1.2-webkit2-4.1 gir1.2-wnck-3.0 python3-gi python3-gi-cairo unclutter-xfixes onboard adwaita-icon-theme gstreamer1.0-alsa gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-libav alsa-utils alsa-ucm-conf firmware-sof-signed glib-networking x11-utils
apt-get clean; rm -rf /var/lib/apt/lists/*
