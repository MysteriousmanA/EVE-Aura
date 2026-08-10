# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

import onnxruntime
from PyInstaller.depend.bindepend import get_imports
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs


rapidocr_datas = collect_data_files('rapidocr')
onnxruntime_binaries = collect_dynamic_libs('onnxruntime')

# ONNX Runtime's native extension (*.pyd / *.dll) depends on several
# Visual C++ runtime DLLs (VCRUNTIME / MSVCP families).  PyInstaller's
# standard dependency analysis may classify some of them as "system" DLLs
# and omit them from the bundle.  When that happens the extension can
# silently load an incompatible copy from another Python distribution on
# PATH (e.g. Anaconda), or fail outright on a machine without any MSVC
# redistributable installed.
#
# We bundle the exact binaries that the extension was built against.  The
# resolution prefers sources that match the Python interpreter's own
# runtime (same directory as python3xx.dll), then falls back to what the
# Windows loader would find on the build machine.
onnxruntime_capi = Path(onnxruntime.__file__).resolve().parent / 'capi'
onnxruntime_pyd = next(onnxruntime_capi.glob('onnxruntime_pybind11_state*.pyd'))

_MSVC_NAMES = {
    name.upper()
    for name in (
        "concrt140.dll",
        "msvcp140.dll",
        "msvcp140_1.dll",
        "msvcp140_2.dll",
        "msvcp140_atomic_wait.dll",
        "msvcp140_codecvt_ids.dll",
        "vccorlib140.dll",
        "vcruntime140.dll",
        "vcruntime140_1.dll",
        "vcruntime140_threads.dll",
    )
}

# --- preferred resolution order ------------------------------------------
# 1. Same directory as python3xx.dll — the canonical copy used by the
#    interpreter at runtime.
# 2. PyQt5\\Qt5\\bin — redistributable shipped with a wheel built for this
#    Python version (PyQt5 is a mandatory dependency).
# 3. Whatever path the Windows loader resolves via the standard search
#    order (captured by get_imports).
def _build_preferred_map():
    import sys
    from pathlib import Path as _Path

    mapping: dict[str, str] = {}
    base = _Path(sys.base_prefix)

    # Tier 1 – Python base directory
    for dll in base.glob("*.dll"):
        mapping[dll.name.upper()] = str(dll)

    # Tier 2 – PyQt5 redistributable tree
    pyqt5_bin = base / "Lib" / "site-packages" / "PyQt5" / "Qt5" / "bin"
    if pyqt5_bin.is_dir():
        for dll in pyqt5_bin.glob("*.dll"):
            mapping.setdefault(dll.name.upper(), str(dll))

    return mapping

_PREFERRED = _build_preferred_map()
_MSVC_DEST = "onnxruntime\\capi"
_SYSTEM32 = Path("C:\\Windows\\System32").resolve()

def _resolve_msvc_source(name: str, get_imports_fallback: str | None) -> str | None:
    """Pick the best available path for an MSVC runtime dependency."""
    # Prefer the DLL that matches the Python interpreter's linkage.
    if name in _PREFERRED:
        return _PREFERRED[name]
    # Fall back to the build-machine resolution.
    if get_imports_fallback is not None:
        return get_imports_fallback
    return None

def _iter_msvc_binaries(dll_path):
    """Yield ``(src, dest)`` for each VC++ dependency of *dll_path*."""
    for name, path in get_imports(str(dll_path)):
        if path is None:
            continue
        name_upper = name.upper()
        if name_upper not in _MSVC_NAMES:
            continue
        resolved = Path(path).resolve()
        # Skip DLLs that ship with Windows.
        try:
            resolved.relative_to(_SYSTEM32)
            continue
        except ValueError:
            pass
        src = _resolve_msvc_source(name_upper, str(path))
        if src is not None:
            yield src, _MSVC_DEST

onnxruntime_vc_binaries = list(_iter_msvc_binaries(onnxruntime_pyd))
for src, dest in _iter_msvc_binaries(onnxruntime_capi / "onnxruntime.dll"):
    if (src, dest) not in onnxruntime_vc_binaries:
        onnxruntime_vc_binaries.append((src, dest))

a = Analysis(
    ['src\\eve_aura\\main.py'],
    pathex=[],
    binaries=onnxruntime_binaries + onnxruntime_vc_binaries,
    datas=[('src\\eve_aura\\assets', 'assets')] + rapidocr_datas,
    hiddenimports=[
        'onnxruntime',
        'rapidocr.inference_engine.onnxruntime',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=['packaging\\pyi_rth_onnxruntime.py'],
    # RapidOCR exposes several optional inference backends from conditional
    # imports.  This application only uses ONNX Runtime; excluding the others
    # prevents PyInstaller from recursively analysing locally installed ML
    # stacks such as PyTorch/OpenVINO during packaging.
    excludes=[
        'MNN',
        'openvino',
        'paddle',
        'paddleocr',
        'tensorrt',
        'torch',
        'torchvision',
        'rapidocr.inference_engine.mnn',
        'rapidocr.inference_engine.openvino',
        'rapidocr.inference_engine.paddle',
        'rapidocr.inference_engine.pytorch',
        'rapidocr.inference_engine.tensorrt',
        # Not used by EVE-Aura; these can be pulled in by broad third-party
        # hooks when they happen to be installed in the build environment.
        'aiohttp',
        'fsspec',
        'matplotlib',
        'pandas',
        'pyarrow',
        'pydantic',
        'pytest',
        'scipy',
        'sqlalchemy',
    ],
    noarchive=False,
    optimize=0,
)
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
