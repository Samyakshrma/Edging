# proctor_app.spec

# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

# 1. Define the main executable script and its dependencies
a = Analysis(
    ['main.py'],
    pathex=['.'], # Look for files in the current directory
    binaries=[],
    # --- UPDATED DATAS LINE ---
    datas=[
        ('proctor_logic.py', '.'), 
        ('haarcascade_frontalface_default.xml', '.')
    ], 
    # --------------------------
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False
)

pyz = PYZ(a.pure, a.zipped_data,
             cipher=block_cipher)

# 2. Collect resources for OpenCV/Data files
# This section is now unnecessary because the files are in the Analysis block above.

# 3. Define the Executable (EXE) settings
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='EdgeProctor',  # The name of the final executable file
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # Set to False for a clean desktop app
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None  # You can add a path to a custom icon file here (e.g., 'icon.ico')
)