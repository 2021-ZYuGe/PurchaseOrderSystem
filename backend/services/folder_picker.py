# -*- coding: utf-8 -*-
"""系统原生“选择文件夹”对话框（不依赖 tkinter / PowerShell）。

- Windows：ctypes 直接调系统 API；独立线程调用时先 CoInitializeEx(STA)，finally 中 CoUninitialize；
- macOS：调用系统自带的 osascript（AppleScript choose folder），取消返回 None；
- 当前前台窗口作为 hwndOwner（Windows），避免对话框弹到浏览器后面；
- 取消返回 None；无法弹出抛 FolderPickerError（带可读中文消息与 HTTP 状态语义）。
"""
import ctypes
import logging
import os
import subprocess
import sys
import threading

COINIT_APARTMENTTHREADED = 0x2
COINIT_DISABLE_OLE1DDE = 0x4
BIF_RETURNONLYFSDIRS = 0x0001
BIF_NEWDIALOGSTYLE = 0x0040
BFFM_INITIALIZED = 1
BFFM_SETSELECTIONW = 0x0400 + 103
MAX_PATH = 32768

_LOCK = threading.Lock()


class FolderPickerError(Exception):
    def __init__(self, message, code='folder_picker_unavailable', status=503):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


def _browse_windows(initial_path=None):
    from ctypes import wintypes

    ole32 = ctypes.windll.ole32
    shell32 = ctypes.windll.shell32
    user32 = ctypes.windll.user32

    BFFCALLBACK = ctypes.WINFUNCTYPE(
        ctypes.c_int, wintypes.HWND, wintypes.UINT, wintypes.LPARAM, wintypes.LPARAM)

    class BROWSEINFOW(ctypes.Structure):
        _fields_ = [
            ('hwndOwner', wintypes.HWND),
            ('pidlRoot', ctypes.c_void_p),
            ('pszDisplayName', wintypes.LPWSTR),
            ('lpszTitle', wintypes.LPCWSTR),
            ('ulFlags', wintypes.UINT),
            ('lpfn', BFFCALLBACK),
            ('lParam', wintypes.LPARAM),
            ('iImage', ctypes.c_int),
        ]

    def _callback(hwnd, msg, _lparam, _data):
        if msg == BFFM_INITIALIZED and initial_path:
            buf = ctypes.create_unicode_buffer(initial_path)
            cb = ctypes.cast(buf, ctypes.c_void_p).value
            user32.SendMessageW.argtypes = [
                wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            user32.SendMessageW(hwnd, BFFM_SETSELECTIONW, 1, cb)
        return 0

    ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    ole32.CoInitializeEx.restype = ctypes.c_long
    ole32.CoUninitialize.argtypes = []
    ole32.CoUninitialize.restype = None
    shell32.SHBrowseForFolderW.argtypes = [ctypes.POINTER(BROWSEINFOW)]
    shell32.SHBrowseForFolderW.restype = ctypes.c_void_p
    shell32.SHGetPathFromIDListW.argtypes = [ctypes.c_void_p, wintypes.LPWSTR]
    shell32.SHGetPathFromIDListW.restype = wintypes.BOOL
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    ole32.CoTaskMemFree.restype = None

    hr = ole32.CoInitializeEx(None, COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE)
    # S_OK(0) / S_FALSE(1) / RPC_E_CHANGED_MODE(0x80010106，c_long 下为负数)：后一种仍尝试弹窗
    initialized = hr in (0, 1)
    try:
        if hr not in (0, 1) and (hr & 0xFFFFFFFF) != 0x80010106:
            raise FolderPickerError('无法初始化系统文件夹选择框，请直接输入或粘贴路径')
        callback = BFFCALLBACK(_callback) if initial_path else BFFCALLBACK()
        owner = user32.GetForegroundWindow()
        display = ctypes.create_unicode_buffer(260)
        title = ctypes.c_wchar_p('选择合同来源目录')
        bi = BROWSEINFOW()
        bi.hwndOwner = owner
        bi.pidlRoot = None
        bi.pszDisplayName = ctypes.cast(display, wintypes.LPWSTR)
        bi.lpszTitle = ctypes.cast(title, wintypes.LPCWSTR)
        bi.ulFlags = BIF_RETURNONLYFSDIRS | BIF_NEWDIALOGSTYLE
        bi.lpfn = callback
        bi.lParam = 0
        bi.iImage = 0
        pidl = shell32.SHBrowseForFolderW(ctypes.byref(bi))
        if not pidl:
            return None
        try:
            buf = ctypes.create_unicode_buffer(MAX_PATH)
            if not shell32.SHGetPathFromIDListW(pidl, buf):
                raise FolderPickerError('无法读取所选文件夹路径，请直接输入或粘贴路径')
            return buf.value
        finally:
            ole32.CoTaskMemFree(pidl)
    finally:
        if initialized:
            ole32.CoUninitialize()


_MAC_CHOOSE_SCRIPT = (
    'set promptText to "选择合同来源目录"\n'
    'set startPath to system attribute "CAIGOU_PICK_START"\n'
    'try\n'
    '  if startPath is not "" then\n'
    '    set chosen to choose folder with prompt promptText default location (POSIX file startPath)\n'
    '  else\n'
    '    set chosen to choose folder with prompt promptText\n'
    '  end if\n'
    'on error number -128\n'
    '  return ""\n'
    'end try\n'
    'return POSIX path of chosen\n'
)


def _browse_macos(initial_path=None):
    """macOS 选择文件夹：osascript 弹出系统对话框，取消返回 None。"""
    env = dict(os.environ)
    env['CAIGOU_PICK_START'] = str(initial_path or '')
    try:
        proc = subprocess.run(['osascript', '-e', _MAC_CHOOSE_SCRIPT], env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True, encoding='utf-8', errors='replace')
    except FileNotFoundError:
        raise FolderPickerError('找不到 osascript，无法打开系统文件夹选择框，请直接输入或粘贴路径')
    except Exception:
        raise FolderPickerError('无法打开系统文件夹选择框，请直接输入或粘贴路径')
    if proc.returncode != 0:
        raise FolderPickerError('无法打开系统文件夹选择框，请直接输入或粘贴路径')
    path = (proc.stdout or '').strip()
    if not path:
        return None
    if len(path) > 1 and path.endswith('/'):
        path = path.rstrip('/') or '/'
    return path


def browse(initial_path=None):
    """弹系统文件夹选择框；取消返回 None，异常抛 FolderPickerError。"""
    if not _LOCK.acquire(blocking=False):
        raise FolderPickerError('已有文件夹选择框正在打开，请先完成当前选择',
                                code='folder_picker_busy', status=409)
    try:
        if sys.platform == 'win32':
            target = _browse_windows
        elif sys.platform == 'darwin':
            target = _browse_macos
        else:
            raise FolderPickerError('系统文件夹选择框仅支持 Windows 和 macOS，请直接输入或粘贴路径')
        try:
            picked = target(initial_path)
        except FolderPickerError:
            raise
        except Exception as exc:
            logging.getLogger('backend').warning('打开系统文件夹选择框失败：%r', exc)
            raise FolderPickerError('无法打开系统文件夹选择框，请直接输入或粘贴路径')
        return picked or None
    finally:
        _LOCK.release()
