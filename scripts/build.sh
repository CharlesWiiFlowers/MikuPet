#!/usr/bin/env sh
# Linux build. Copy assets/ next to dist/MikuPet/MikuPet before distributing.
pyinstaller \
    --onedir \
    --windowed \
    --name MikuPet \
    source/main.py \
    -y
