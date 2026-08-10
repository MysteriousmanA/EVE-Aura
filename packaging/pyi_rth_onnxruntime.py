"""Make bundled ONNX Runtime native libraries discoverable on Windows.

Pre-load ONNX Runtime DLLs from the bundle with absolute paths *before*
the Python import machinery touches ``onnxruntime_pybind11_state.pyd``.
This prevents the Windows loader from picking up an incompatible
``onnxruntime.dll`` that may be present in ``C:\\Windows\\System32``
(installed by another application) instead of the version shipped with
the application.
"""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
import sys


if sys.platform == "win32" and getattr(sys, "frozen", False):
    capi_dir = Path(sys._MEIPASS) / "onnxruntime" / "capi"
    if capi_dir.is_dir():
        # Load onnxruntime.dll with its full path first.  Once a DLL is
        # loaded by absolute path the Windows loader will reuse that
        # instance for any subsequent dependent loads, keeping the
        # bundled version and ignoring a stale copy in System32.
        _ort_dll = capi_dir / "onnxruntime.dll"
        if _ort_dll.is_file():
            ctypes.CDLL(str(_ort_dll))

        _ort_providers_dll = capi_dir / "onnxruntime_providers_shared.dll"
        if _ort_providers_dll.is_file():
            ctypes.CDLL(str(_ort_providers_dll))

        # Also keep the DLL search directory registered as a fallback for
        # MSVC runtime DLLs that we bundle alongside the ONNX Runtime
        # binaries (see the .spec file).
        sys._eve_aura_onnx_dll_directory = os.add_dll_directory(str(capi_dir))
