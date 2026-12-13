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

