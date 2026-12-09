# -*- mode: python ; coding: utf-8 -*-
a = Analysis(
    ['radar.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('rarities.json', '.'),
        ('id2cn.json', '.'),
        ('id2ja.json', '.'),
        ('ja_terms.json', '.'),
        ('id2area.json', '.'),
        ('user_rarity.json', '.'),
        ('codex.json', '.'),
        ('icons', 'icons'),
        ('app.png', '.'),
    ],
    hiddenimports=['PIL.ImageTk', 'pystray._win32'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'scipy', 'pandas', 'IPython', 'pytest', 'setuptools',
              'numpy.f2py', 'numpy.distutils'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=None,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=None)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='ミグアシスタント',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='app.ico',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='ミグアシスタント',
)

