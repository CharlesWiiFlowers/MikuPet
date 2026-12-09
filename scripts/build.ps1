pyinstaller `
    --onedir `
    --windowed `
    --clean `
    --icon assets/icons/miku.ico `
    --runtime-hook scripts/pyi_rth_install_check.py `
    --name MikuPet `
    source/main.py `
    -y
