"""
Thin ctypes bindings for the bits of the Win32 API this app needs.

Nothing here has app logic; it only declares structures, constants and
function signatures (argtypes/restype) so calls are 64-bit safe.
"""
import ctypes
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
HICON = wintypes.HANDLE
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

# ---------------------------------------------------------------- constants
WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_QUERYENDSESSION = 0x0011
WM_ENDSESSION = 0x0016
WM_SETTINGCHANGE = 0x001A
WM_DISPLAYCHANGE = 0x007E
WM_HOTKEY = 0x0312
WM_TIMER = 0x0113
WM_COMMAND = 0x0111
WM_POWERBROADCAST = 0x0218
WM_DEVICECHANGE = 0x0219
WM_WTSSESSION_CHANGE = 0x02B1
WM_LBUTTONUP = 0x0202
WM_RBUTTONUP = 0x0205
WM_APP = 0x8000

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
VK_UP = 0x26
VK_DOWN = 0x28
VK_0 = 0x30
VK_T = 0x54

NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x1, 0x2, 0x4, 0x10
NIIF_INFO = 0x1

MF_STRING = 0x0000
MF_GRAYED = 0x0001
MF_CHECKED = 0x0008
MF_POPUP = 0x0010
MF_SEPARATOR = 0x0800
MFT_RADIOCHECK = 0x0200
TPM_RIGHTBUTTON = 0x0002
TPM_RETURNCMD = 0x0100
TPM_NONOTIFY = 0x0080

DISPLAY_DEVICE_ATTACHED_TO_DESKTOP = 0x1
SM_CXSMICON = 49
ERROR_ALREADY_EXISTS = 183
SYNCHRONIZE = 0x00100000
INFINITE = 0xFFFFFFFF
MB_ICONINFORMATION = 0x40
MB_ICONWARNING = 0x30
NOTIFY_FOR_THIS_SESSION = 0
PBT_APMRESUMEAUTOMATIC = 0x12
DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = ctypes.c_void_p(-4)


# --------------------------------------------------------------- structures
class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", wintypes.HINSTANCE), ("hIcon", HICON),
                ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
                ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT),
                ("hIcon", HICON), ("szTip", wintypes.WCHAR * 128),
                ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD),
                ("szInfo", wintypes.WCHAR * 256), ("uVersion", wintypes.UINT),
                ("szInfoTitle", wintypes.WCHAR * 64), ("dwInfoFlags", wintypes.DWORD),
                ("guidItem", GUID), ("hBalloonIcon", HICON)]


class DISPLAY_DEVICEW(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("DeviceName", wintypes.WCHAR * 32),
                ("DeviceString", wintypes.WCHAR * 128), ("StateFlags", wintypes.DWORD),
                ("DeviceID", wintypes.WCHAR * 128), ("DeviceKey", wintypes.WCHAR * 128)]


# One gamma ramp = 3 channels (R, G, B) x 256 entries of 16-bit values.
GammaRamp = (wintypes.WORD * 256) * 3


# ---------------------------------------------------------- function types
def _sig(func, restype, *argtypes):
    func.restype = restype
    func.argtypes = argtypes


_sig(user32.DefWindowProcW, LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
_sig(user32.RegisterClassW, wintypes.ATOM, ctypes.POINTER(WNDCLASSW))
_sig(user32.CreateWindowExW, wintypes.HWND, wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR,
     wintypes.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
     wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID)
_sig(user32.DestroyWindow, wintypes.BOOL, wintypes.HWND)
_sig(user32.GetMessageW, wintypes.BOOL, ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT)
_sig(user32.TranslateMessage, wintypes.BOOL, ctypes.POINTER(wintypes.MSG))
_sig(user32.DispatchMessageW, LRESULT, ctypes.POINTER(wintypes.MSG))
_sig(user32.PostQuitMessage, None, ctypes.c_int)
_sig(user32.PostMessageW, wintypes.BOOL, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
_sig(user32.RegisterWindowMessageW, wintypes.UINT, wintypes.LPCWSTR)
_sig(user32.RegisterHotKey, wintypes.BOOL, wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT)
_sig(user32.UnregisterHotKey, wintypes.BOOL, wintypes.HWND, ctypes.c_int)
_sig(user32.SetTimer, ctypes.c_size_t, wintypes.HWND, ctypes.c_size_t, wintypes.UINT, wintypes.LPVOID)
_sig(user32.KillTimer, wintypes.BOOL, wintypes.HWND, ctypes.c_size_t)
_sig(user32.CreatePopupMenu, wintypes.HMENU)
_sig(user32.AppendMenuW, wintypes.BOOL, wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR)
_sig(user32.TrackPopupMenu, wintypes.BOOL, wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
     ctypes.c_int, wintypes.HWND, wintypes.LPVOID)
_sig(user32.DestroyMenu, wintypes.BOOL, wintypes.HMENU)
_sig(user32.GetCursorPos, wintypes.BOOL, ctypes.POINTER(wintypes.POINT))
_sig(user32.SetForegroundWindow, wintypes.BOOL, wintypes.HWND)
_sig(user32.EnumDisplayDevicesW, wintypes.BOOL, wintypes.LPCWSTR, wintypes.DWORD,
     ctypes.POINTER(DISPLAY_DEVICEW), wintypes.DWORD)
_sig(user32.GetSystemMetrics, ctypes.c_int, ctypes.c_int)
_sig(user32.CreateIconFromResourceEx, HICON, ctypes.c_void_p, wintypes.DWORD, wintypes.BOOL,
     wintypes.DWORD, ctypes.c_int, ctypes.c_int, wintypes.UINT)
_sig(user32.DestroyIcon, wintypes.BOOL, HICON)
_sig(user32.MessageBoxW, ctypes.c_int, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT)
_sig(user32.SetProcessDpiAwarenessContext, wintypes.BOOL, ctypes.c_void_p)

_sig(gdi32.CreateDCW, wintypes.HDC, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPVOID)
_sig(gdi32.DeleteDC, wintypes.BOOL, wintypes.HDC)
_sig(gdi32.SetDeviceGammaRamp, wintypes.BOOL, wintypes.HDC, ctypes.c_void_p)
_sig(gdi32.GetDeviceGammaRamp, wintypes.BOOL, wintypes.HDC, ctypes.c_void_p)

_sig(kernel32.GetModuleHandleW, wintypes.HMODULE, wintypes.LPCWSTR)
_sig(kernel32.CreateMutexW, wintypes.HANDLE, wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
_sig(kernel32.OpenProcess, wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
_sig(kernel32.WaitForSingleObject, wintypes.DWORD, wintypes.HANDLE, wintypes.DWORD)
_sig(kernel32.CloseHandle, wintypes.BOOL, wintypes.HANDLE)

_sig(shell32.Shell_NotifyIconW, wintypes.BOOL, wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW))

try:  # session lock/unlock notifications (gamma is often reset on unlock)
    wtsapi32 = ctypes.WinDLL("wtsapi32")
    _sig(wtsapi32.WTSRegisterSessionNotification, wintypes.BOOL, wintypes.HWND, wintypes.DWORD)
    _sig(wtsapi32.WTSUnRegisterSessionNotification, wintypes.BOOL, wintypes.HWND)
except OSError:  # pragma: no cover - always present on Windows 11
    wtsapi32 = None


# ======================================================================
# Extra bindings for the slider popup (popup.py): window, painting, GDI+
# ======================================================================
WS_POPUP = 0x80000000
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
HWND_TOPMOST = wintypes.HWND(-1)
SWP_SHOWWINDOW = 0x0040
SW_HIDE = 0
WM_ACTIVATE = 0x0006
WM_PAINT = 0x000F
WM_ERASEBKGND = 0x0014
WM_KEYDOWN = 0x0100
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_MOUSEWHEEL = 0x020A
WM_CAPTURECHANGED = 0x0215
WM_MOUSELEAVE = 0x02A3
TME_LEAVE = 0x2
IDC_ARROW = 32512
IDC_HAND = 32649
MONITOR_DEFAULTTONEAREST = 2
SRCCOPY = 0x00CC0020
DT_CENTER, DT_RIGHT, DT_VCENTER, DT_SINGLELINE, DT_NOPREFIX = 0x1, 0x2, 0x4, 0x20, 0x800
DT_WORDBREAK, DT_END_ELLIPSIS = 0x10, 0x8000
CLEARTYPE_QUALITY = 5
TRANSPARENT = 1
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWCP_ROUND = 2
VK_ESCAPE, VK_PRIOR, VK_NEXT, VK_END, VK_HOME, VK_LEFT, VK_RIGHT = 0x1B, 0x21, 0x22, 0x23, 0x24, 0x25, 0x27


class PAINTSTRUCT(ctypes.Structure):
    _fields_ = [("hdc", wintypes.HDC), ("fErase", wintypes.BOOL), ("rcPaint", wintypes.RECT),
                ("fRestore", wintypes.BOOL), ("fIncUpdate", wintypes.BOOL), ("rgbReserved", ctypes.c_byte * 32)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


class TRACKMOUSEEVENT(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("hwndTrack", wintypes.HWND), ("dwHoverTime", wintypes.DWORD)]


class GdiplusStartupInput(ctypes.Structure):
    _fields_ = [("GdiplusVersion", ctypes.c_uint32), ("DebugEventCallback", ctypes.c_void_p),
                ("SuppressBackgroundThread", wintypes.BOOL), ("SuppressExternalCodecs", wintypes.BOOL)]


_sig(user32.ShowWindow, wintypes.BOOL, wintypes.HWND, ctypes.c_int)
_sig(user32.SetWindowPos, wintypes.BOOL, wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
     ctypes.c_int, ctypes.c_int, wintypes.UINT)
_sig(user32.InvalidateRect, wintypes.BOOL, wintypes.HWND, wintypes.LPVOID, wintypes.BOOL)
_sig(user32.BeginPaint, wintypes.HDC, wintypes.HWND, ctypes.POINTER(PAINTSTRUCT))
_sig(user32.EndPaint, wintypes.BOOL, wintypes.HWND, ctypes.POINTER(PAINTSTRUCT))
_sig(user32.GetClientRect, wintypes.BOOL, wintypes.HWND, ctypes.POINTER(wintypes.RECT))
_sig(user32.SetCapture, wintypes.HWND, wintypes.HWND)
_sig(user32.ReleaseCapture, wintypes.BOOL)
_sig(user32.GetCapture, wintypes.HWND)
_sig(user32.TrackMouseEvent, wintypes.BOOL, ctypes.POINTER(TRACKMOUSEEVENT))
_sig(user32.LoadCursorW, wintypes.HANDLE, wintypes.HINSTANCE, ctypes.c_void_p)
_sig(user32.SetCursor, wintypes.HANDLE, wintypes.HANDLE)
_sig(user32.MonitorFromPoint, wintypes.HANDLE, wintypes.POINT, wintypes.DWORD)
_sig(user32.GetMonitorInfoW, wintypes.BOOL, wintypes.HANDLE, ctypes.POINTER(MONITORINFO))
_sig(user32.DrawTextW, ctypes.c_int, wintypes.HDC, wintypes.LPCWSTR, ctypes.c_int,
     ctypes.POINTER(wintypes.RECT), wintypes.UINT)

_sig(gdi32.CreateCompatibleDC, wintypes.HDC, wintypes.HDC)
_sig(gdi32.CreateCompatibleBitmap, wintypes.HBITMAP, wintypes.HDC, ctypes.c_int, ctypes.c_int)
_sig(gdi32.SelectObject, wintypes.HGDIOBJ, wintypes.HDC, wintypes.HGDIOBJ)
_sig(gdi32.DeleteObject, wintypes.BOOL, wintypes.HGDIOBJ)
_sig(gdi32.BitBlt, wintypes.BOOL, wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
     wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD)
_sig(gdi32.SetBkMode, ctypes.c_int, wintypes.HDC, ctypes.c_int)
_sig(gdi32.SetTextColor, wintypes.COLORREF, wintypes.HDC, wintypes.COLORREF)
_sig(gdi32.CreateFontW, wintypes.HFONT, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
     wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
     wintypes.DWORD, wintypes.DWORD, wintypes.LPCWSTR)

shcore = ctypes.WinDLL("shcore")
_sig(shcore.GetDpiForMonitor, ctypes.c_long, wintypes.HANDLE, ctypes.c_int,
     ctypes.POINTER(wintypes.UINT), ctypes.POINTER(wintypes.UINT))

dwmapi = ctypes.WinDLL("dwmapi")
_sig(dwmapi.DwmSetWindowAttribute, ctypes.c_long, wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD)

# GDI+ is used only for smooth (anti-aliased) shapes; text is drawn with plain GDI.
gdiplus = ctypes.WinDLL("gdiplus")
_P = ctypes.c_void_p
_F = ctypes.c_float
_sig(gdiplus.GdiplusStartup, ctypes.c_int, ctypes.POINTER(ctypes.c_size_t),
     ctypes.POINTER(GdiplusStartupInput), _P)
_sig(gdiplus.GdipCreateFromHDC, ctypes.c_int, wintypes.HDC, ctypes.POINTER(_P))
_sig(gdiplus.GdipDeleteGraphics, ctypes.c_int, _P)
_sig(gdiplus.GdipSetSmoothingMode, ctypes.c_int, _P, ctypes.c_int)
_sig(gdiplus.GdipSetPixelOffsetMode, ctypes.c_int, _P, ctypes.c_int)
_sig(gdiplus.GdipCreateSolidFill, ctypes.c_int, ctypes.c_uint32, ctypes.POINTER(_P))
_sig(gdiplus.GdipDeleteBrush, ctypes.c_int, _P)
_sig(gdiplus.GdipCreatePen1, ctypes.c_int, ctypes.c_uint32, _F, ctypes.c_int, ctypes.POINTER(_P))
_sig(gdiplus.GdipDeletePen, ctypes.c_int, _P)
_sig(gdiplus.GdipFillRectangle, ctypes.c_int, _P, _P, _F, _F, _F, _F)
_sig(gdiplus.GdipFillEllipse, ctypes.c_int, _P, _P, _F, _F, _F, _F)
_sig(gdiplus.GdipDrawEllipse, ctypes.c_int, _P, _P, _F, _F, _F, _F)
_sig(gdiplus.GdipCreatePath, ctypes.c_int, ctypes.c_int, ctypes.POINTER(_P))
_sig(gdiplus.GdipDeletePath, ctypes.c_int, _P)
_sig(gdiplus.GdipAddPathArc, ctypes.c_int, _P, _F, _F, _F, _F, _F, _F)
_sig(gdiplus.GdipClosePathFigure, ctypes.c_int, _P)
_sig(gdiplus.GdipFillPath, ctypes.c_int, _P, _P, _P)
_sig(gdiplus.GdipDrawPath, ctypes.c_int, _P, _P, _P)

# message box buttons/results
MB_YESNO = 0x4
MB_ICONQUESTION = 0x20
IDYES = 6


# ======================================================================
# Extra bindings for "Scroll to dim" (traywheel.py): tray icon position and
# a low-level mouse hook that is installed only while the pointer is on the icon
# ======================================================================
WH_MOUSE_LL = 14
HC_ACTION = 0
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class NOTIFYICONIDENTIFIER(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
                ("guidItem", GUID)]


_sig(user32.SetWindowsHookExW, wintypes.HHOOK, ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD)
_sig(user32.UnhookWindowsHookEx, wintypes.BOOL, wintypes.HHOOK)
_sig(user32.CallNextHookEx, LRESULT, wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
_sig(shell32.Shell_NotifyIconGetRect, ctypes.c_long, ctypes.POINTER(NOTIFYICONIDENTIFIER),
     ctypes.POINTER(wintypes.RECT))


# ======================================================================
# Extra bindings for the Schedule panel (schedulepanel.py)
# ======================================================================
class SYSTEMTIME(ctypes.Structure):
    _fields_ = [("wYear", wintypes.WORD), ("wMonth", wintypes.WORD), ("wDayOfWeek", wintypes.WORD),
                ("wDay", wintypes.WORD), ("wHour", wintypes.WORD), ("wMinute", wintypes.WORD),
                ("wSecond", wintypes.WORD), ("wMilliseconds", wintypes.WORD)]


_sig(kernel32.GetTimeFormatEx, ctypes.c_int, wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(SYSTEMTIME),
     wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_int)
_sig(user32.ScreenToClient, wintypes.BOOL, wintypes.HWND, ctypes.POINTER(wintypes.POINT))
