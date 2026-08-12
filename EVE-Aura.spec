# -*- mode: python ; coding: utf-8 -*-

import sys
from pathlib import Path


_PYTHON_BASE = Path(sys.base_prefix)
_TCL_ROOT = _PYTHON_BASE / 'tcl'
_DLL_ROOT = _PYTHON_BASE / 'DLLs'
_TKINTER_PACKAGE = _PYTHON_BASE / 'Lib' / 'tkinter'
_TK_BINARIES = [
    (str(_DLL_ROOT / '_tkinter.pyd'), '.'),
    (str(_DLL_ROOT / 'tcl86t.dll'), '.'),
    (str(_DLL_ROOT / 'tk86t.dll'), '.'),
]
_TK_DATA = [
    # PyInstaller's Tcl/Tk probe can report this Python 3.14 installation as
    # broken and exclude the Python package. Bundle it explicitly so imports
    # do not depend on that probe result.
    (str(_TKINTER_PACKAGE), 'tkinter'),
    (str(_TCL_ROOT / 'tcl8.6'), '_tcl_data'),
    (str(_TCL_ROOT / 'tk8.6'), '_tk_data'),
]

# Digit counting now uses the OpenCV row-band detector. The previous
# RapidOCR/ONNX Runtime data, models, native libraries, and runtime hook are
# intentionally absent from this build.
a = Analysis(
    ['src\\eve_aura\\main.py'],
    pathex=[],
    binaries=_TK_BINARIES,
    datas=[('src\\eve_aura\\assets', 'assets')] + _TK_DATA,
    hiddenimports=['tkinter', '_tkinter'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=['packaging\\pyi_rth_tkinter.py'],
    excludes=[
        # Optional ML/OCR stacks not used by EVE-Aura.
        'MNN',
        'onnxruntime',
        'openvino',
        'paddle',
        'paddleocr',
        'rapidocr',
        'tensorrt',
        'torch',
        'torchvision',
        # Optional libraries pulled in by broad third-party hooks when they
        # happen to be installed in the build environment.
        'aiohttp',
        'cryptography',
        'fsspec',
        'matplotlib',
        'pandas',
        'pyarrow',
        'pydantic',
        'pytest',
        'requests',
        'scipy',
        'shapely',
        'sqlalchemy',
        # Pillow plugins unused by the PNG/ICO assets in EVE-Aura.
        'PIL.AvifImagePlugin',
        'PIL._avif',
    ],
    noarchive=False,
    optimize=0,
)

# Drop optional native components pulled in by broad hooks. The application
# uses OpenCV for still-image processing only, and PyQt5 only for its
# Core/Gui/Widgets desktop window implementation.
_UNUSED_BINARY_PARTS = (
    'cv2/opencv_videoio_ffmpeg',
    'pil/_avif.',
    'pyqt5/qt5/bin/qt5dbus.dll',
    'pyqt5/qt5/bin/qt5network.dll',
    'pyqt5/qt5/bin/qt5qml.dll',
    'pyqt5/qt5/bin/qt5qmlmodels.dll',
    'pyqt5/qt5/bin/qt5quick.dll',
    'pyqt5/qt5/bin/qt5svg.dll',
    'pyqt5/qt5/bin/qt5websockets.dll',
    'pyqt5/qt5/plugins/generic/',
    'pyqt5/qt5/plugins/iconengines/',
    'pyqt5/qt5/plugins/platformthemes/',
    'pyqt5/qt5/plugins/platforms/qminimal.dll',
    'pyqt5/qt5/plugins/platforms/qoffscreen.dll',
    'pyqt5/qt5/plugins/platforms/qwebgl.dll',
    'pyqt5/qt5/plugins/imageformats/qicns.dll',
    'pyqt5/qt5/plugins/imageformats/qsvg.dll',
    'pyqt5/qt5/plugins/imageformats/qtga.dll',
    'pyqt5/qt5/plugins/imageformats/qtiff.dll',
    'pyqt5/qt5/plugins/imageformats/qwbmp.dll',
    'pyqt5/qt5/plugins/imageformats/qwebp.dll',
    'pyqt5/qt5/translations/',
)


def _keep_bundle_entry(entry):
    destination = str(entry[0]).replace('\\', '/').casefold()
    return not any(part in destination for part in _UNUSED_BINARY_PARTS)


a.binaries = [entry for entry in a.binaries if _keep_bundle_entry(entry)]
a.datas = [entry for entry in a.datas if _keep_bundle_entry(entry)]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='EVE-Aura',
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
    icon=['src\\eve_aura\\assets\\taskbar_icon.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='EVE-Aura',
)
