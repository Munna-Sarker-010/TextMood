# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('logo_badge_48.png', '.'), ('logo.ico', '.'), ('sentiment_engine.py', '.'), ('mood_engine.py', '.'), ('mood_lexicon.py', '.'), ('mood_aspects.py', '.'), ('storage.py', '.'), ('batch_processor.py', '.'), ('aspect_analyzer.py', '.'), ('link_fetcher.py', '.'), ('mood_charts.py', '.'), ('vaderSentiment', 'vaderSentiment'), ('vaderSentiment/vader_lexicon.txt', '.'), ('vaderSentiment/emoji_utf8_lexicon.txt', '.'), ('vaderSentiment/vaderSentiment.py', '.')]
binaries = []
hiddenimports = []
tmp_ret = collect_all('vaderSentiment')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('yt_dlp')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['app_gui.py'],
    pathex=['.', 'venv/Lib/site-packages'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='TextMood',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['logo.ico'],
)
