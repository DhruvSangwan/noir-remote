"""Shared DDC/CI hardware access."""
import os

def monitor_brightness(value=None):
    import win32event
    import win32api
    import screen_brightness_control as sbc
    mutex = win32event.CreateMutex(None, False, 'Local\\NoirRemotePublicHardware')
    monitor = os.environ.get("NOIR_MONITOR") or 0
    if isinstance(monitor, str) and monitor.isdecimal(): monitor = int(monitor)
    acquired = False
    try:
        result = win32event.WaitForSingleObject(mutex, 5000)
        if result not in (0, 128):
            raise TimeoutError('Monitor is busy')
        acquired = True
        if value is None:
            return int(sbc.get_brightness(display=monitor, method='vcp')[0])
        if type(value) is not int or not 0 <= value <= 100:
            raise ValueError('Brightness must be an integer from 0 to 100')
        sbc.set_brightness(value, display=monitor, method='vcp')
        return value
    finally:
        if acquired: win32event.ReleaseMutex(mutex)
        win32api.CloseHandle(mutex)



def monitor_power(on):
    """Set DDC/CI VCP D6: standby (2) or on (1), without Windows display sleep."""
    import ctypes
    import time
    from ctypes import wintypes
    import win32event
    import win32api
    from screen_brightness_control.windows import VCP
    monitor = int(os.environ.get('NOIR_POWER_MONITOR') or os.environ.get('NOIR_MONITOR') or '0')
    mutex = win32event.CreateMutex(None, False, 'Local\\NoirRemotePublicHardware')
    acquired = False
    try:
        if win32event.WaitForSingleObject(mutex, 5000) not in (0, 128):
            raise TimeoutError('Monitor is busy')
        acquired = True
        set_vcp = ctypes.WinDLL('Dxva2', use_last_error=True).SetVCPFeature
        set_vcp.argtypes = [wintypes.HANDLE, ctypes.c_ubyte, wintypes.DWORD]
        set_vcp.restype = wintypes.BOOL
        handles = VCP.iter_physical_monitors()
        try:
            for i, handle in enumerate(handles):
                if i != monitor:
                    continue
                for attempt in range(3 if on else 1):
                    if set_vcp(handle, 0xD6, 1 if on else 2):
                        return
                    error = ctypes.get_last_error()
                    if on and attempt < 2:
                        time.sleep(.5)
                raise OSError(f'DDC/CI power command failed ({error}); use the monitor power button if needed')
            raise RuntimeError('DDC/CI monitor not found')
        finally:
            handles.close()
    finally:
        if acquired: win32event.ReleaseMutex(mutex)
        win32api.CloseHandle(mutex)
