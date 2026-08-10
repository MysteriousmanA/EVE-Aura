"""
DWM (Desktop Window Manager) Thumbnail API wrappers.

Provides access to the Windows DWM API for creating real-time thumbnail
clones of windows, via ctypes calls to dwmapi.dll.
"""

import ctypes
from ctypes import wintypes

# ``ctypes.wintypes`` does not expose HRESULT on every supported Python
# version.  The Windows SDK defines HRESULT as a signed 32-bit LONG.
HRESULT = ctypes.c_long

# Load dwmapi.dll
_dwmapi = ctypes.windll.dwmapi


# === Additional Windows structures not in wintypes ===

class MARGINS(ctypes.Structure):
    """MARGINS structure for DWM frame extension."""
    _fields_ = [
        ("cxLeftWidth", ctypes.c_int),
        ("cxRightWidth", ctypes.c_int),
        ("cyTopHeight", ctypes.c_int),
        ("cyBottomHeight", ctypes.c_int),
    ]


# === DWM Thumbnail structures ===

class DWM_THUMBNAIL_PROPERTIES(ctypes.Structure):
    """Properties for DWM thumbnail updates."""
    _fields_ = [
        ("dwFlags", wintypes.DWORD),
        ("rcDestination", wintypes.RECT),
        ("rcSource", wintypes.RECT),
        ("opacity", wintypes.BYTE),
        ("fVisible", wintypes.BOOL),
        ("fSourceClientAreaOnly", wintypes.BOOL),
    ]

# DWM thumbnail property flags
DWM_TNP_VISIBLE = 0x8
DWM_TNP_OPACITY = 0x4
DWM_TNP_RECTDESTINATION = 0x1
DWM_TNP_RECTSOURCE = 0x2
DWM_TNP_SOURCECLIENTAREAONLY = 0x10

# DWM window attributes
DWMWA_NCRENDERING_ENABLED = 1
DWMWA_NCRENDERING_POLICY = 2
DWMWA_TRANSITIONS_FORCEDISABLED = 3
DWMWA_ALLOW_NCPAINT = 4
DWMWA_CAPTION_BUTTON_BOUNDS = 5
DWMWA_NONCLIENT_RTL_LAYOUT = 6
DWMWA_FORCE_ICONIC_REPRESENTATION = 7
DWMWA_FLIP3D_POLICY = 8
DWMWA_EXTENDED_FRAME_BOUNDS = 9
DWMWA_HAS_ICONIC_BITMAP = 10
DWMWA_DISALLOW_PEEK = 11
DWMWA_EXCLUDED_FROM_PEEK = 12
DWMWA_CLOAK = 13
DWMWA_CLOAKED = 14
DWMWA_FREEZE_REPRESENTATION = 15

DWM_CLOAKED_APP = 1
DWM_CLOAKED_SHELL = 2
DWM_CLOAKED_INHERITED = 4

# DWM NCRendering policy
DWMNCRP_USEWINDOWSTYLE = 0
DWMNCRP_DISABLED = 1
DWMNCRP_ENABLED = 2

# === API function definitions ===

# HRESULT DwmRegisterThumbnail(HWND hwndDestination, HWND hwndSource, PHTHUMBNAIL phThumbnailId)
_DwmRegisterThumbnail = _dwmapi.DwmRegisterThumbnail
_DwmRegisterThumbnail.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.POINTER(wintypes.HANDLE)]
_DwmRegisterThumbnail.restype = HRESULT

# HRESULT DwmUnregisterThumbnail(HTHUMBNAIL hThumbnailId)
_DwmUnregisterThumbnail = _dwmapi.DwmUnregisterThumbnail
_DwmUnregisterThumbnail.argtypes = [wintypes.HANDLE]
_DwmUnregisterThumbnail.restype = HRESULT

# HRESULT DwmUpdateThumbnailProperties(HTHUMBNAIL hThumbnailId, const DWM_THUMBNAIL_PROPERTIES *ptnProperties)
_DwmUpdateThumbnailProperties = _dwmapi.DwmUpdateThumbnailProperties
_DwmUpdateThumbnailProperties.argtypes = [wintypes.HANDLE, ctypes.POINTER(DWM_THUMBNAIL_PROPERTIES)]
_DwmUpdateThumbnailProperties.restype = HRESULT

# HRESULT DwmQueryThumbnailSourceSize(HTHUMBNAIL hThumbnail, PSIZE pSize)
_DwmQueryThumbnailSourceSize = _dwmapi.DwmQueryThumbnailSourceSize
_DwmQueryThumbnailSourceSize.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.SIZE)]
_DwmQueryThumbnailSourceSize.restype = HRESULT

# HRESULT DwmIsCompositionEnabled(BOOL *pfEnabled)
_DwmIsCompositionEnabled = _dwmapi.DwmIsCompositionEnabled
_DwmIsCompositionEnabled.argtypes = [ctypes.POINTER(wintypes.BOOL)]
_DwmIsCompositionEnabled.restype = HRESULT

# HRESULT DwmSetWindowAttribute(HWND hwnd, DWORD dwAttribute, LPCVOID pvAttribute, DWORD cbAttribute)
_DwmSetWindowAttribute = _dwmapi.DwmSetWindowAttribute
_DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
_DwmSetWindowAttribute.restype = HRESULT

# HRESULT DwmExtendFrameIntoClientArea(HWND hwnd, const MARGINS *pMarInset)
_DwmExtendFrameIntoClientArea = _dwmapi.DwmExtendFrameIntoClientArea
_DwmExtendFrameIntoClientArea.argtypes = [wintypes.HWND, ctypes.POINTER(MARGINS)]
_DwmExtendFrameIntoClientArea.restype = HRESULT


class DwmThumbnail:
    """
    Manages a single DWM thumbnail for a window clone.

    Usage:
        thumb = DwmThumbnail()
        thumb.register(dest_hwnd, source_hwnd)
        thumb.update(dest_rect, source_rect, opacity=255, visible=True)
        thumb.unregister()
    """

    def __init__(self):
        self._handle = None

    @property
    def handle(self) -> int:
        return self._handle.value if self._handle else 0

    @property
    def is_valid(self) -> bool:
        return self._handle is not None and self._handle.value != 0

    def register(self, dest_hwnd: int, source_hwnd: int) -> bool:
        """Register a DWM thumbnail of source_hwnd onto dest_hwnd."""
        if self.is_valid:
            self.unregister()

        self._handle = wintypes.HANDLE(0)
        hr = _DwmRegisterThumbnail(dest_hwnd, source_hwnd, ctypes.byref(self._handle))
        if hr != 0:
            self._handle = None
            raise OSError(f"DwmRegisterThumbnail failed: HRESULT 0x{hr:08X}")
        return True

    def unregister(self) -> bool:
        """Unregister and destroy the thumbnail."""
        if not self.is_valid:
            return False
        hr = _DwmUnregisterThumbnail(self._handle)
        self._handle = None
        return hr == 0

    def get_source_size(self):
        """Get the source window's size in pixels."""
        if not self.is_valid:
            raise ValueError("Thumbnail not registered")
        size = wintypes.SIZE(0, 0)
        hr = _DwmQueryThumbnailSourceSize(self._handle, ctypes.byref(size))
        if hr != 0:
            raise OSError(f"DwmQueryThumbnailSourceSize failed: HRESULT 0x{hr:08X}")
        return (size.cx, size.cy)

    def update(self, dest_rect, source_rect, opacity: int = 255, visible: bool = True,
               source_client_area_only: bool = True) -> bool:
        """
        Update thumbnail properties: destination rectangle, source rectangle,
        opacity (0-255), and visibility.
        """
        if not self.is_valid:
            return False

        props = DWM_THUMBNAIL_PROPERTIES()
        props.dwFlags = (DWM_TNP_VISIBLE | DWM_TNP_OPACITY |
                         DWM_TNP_RECTDESTINATION | DWM_TNP_RECTSOURCE |
                         DWM_TNP_SOURCECLIENTAREAONLY)
        props.fVisible = visible
        props.opacity = max(0, min(255, opacity))
        props.fSourceClientAreaOnly = source_client_area_only

        # Set destination rect
        if dest_rect:
            props.rcDestination = wintypes.RECT(
                dest_rect[0], dest_rect[1],
                dest_rect[0] + dest_rect[2],
                dest_rect[1] + dest_rect[3]
            )

        # Set source rect
        if source_rect:
            props.rcSource = wintypes.RECT(
                source_rect[0], source_rect[1],
                source_rect[0] + source_rect[2],
                source_rect[1] + source_rect[3]
            )

        hr = _DwmUpdateThumbnailProperties(self._handle, ctypes.byref(props))
        if hr != 0:
            raise OSError(f"DwmUpdateThumbnailProperties failed: HRESULT 0x{hr:08X}")
        return True

    def close(self):
        """Alias for unregister."""
        return self.unregister()


def is_composition_enabled() -> bool:
    """Check if DWM desktop composition (Aero) is enabled."""
    enabled = wintypes.BOOL(False)
    hr = _DwmIsCompositionEnabled(ctypes.byref(enabled))
    if hr != 0:
        return False
    return bool(enabled.value)


def set_window_attribute(hwnd: int, attribute: int, value: int) -> bool:
    """Set a DWM window attribute."""
    v = wintypes.DWORD(value)
    hr = _DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(v), ctypes.sizeof(v))
    return hr == 0


def extend_frame_into_client_area(hwnd: int, left: int, right: int, top: int, bottom: int) -> bool:
    """Extend the glass frame into the client area (Aero Glass effect)."""
    margins = MARGINS(left, right, top, bottom)
    hr = _DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))
    return hr == 0
