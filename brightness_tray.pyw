"""Noir brightness tray utility (Windows, Python 3).
Requires screen-brightness-control and pywin32. No HTTP server or polling.
"""
import ctypes
import math
import os
import struct
import threading
import time
import traceback
from pathlib import Path

import win32api
import win32con as C
import win32gui as G
import pythoncom

APP = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'NoirRemotePublicTray'
APP.mkdir(parents=True, exist_ok=True)
LOG = APP / 'error.log'
WM_TRAY = C.WM_APP + 1
WM_RESULT = C.WM_APP + 2
W, H = 340, 166
LEFT, RIGHT, SY = 24, 316, 88
RGB = win32api.RGB


def log_error():
    with LOG.open('a', encoding='utf-8') as f:
        f.write(time.strftime('%Y-%m-%d %H:%M:%S') + '\n' + traceback.format_exc() + '\n')


def make_icon():
    # Standard 32-bit ICO with a transparent background and white sun.
    n = 32
    pixels = bytearray()
    for y in range(n-1, -1, -1):
        for x in range(n):
            dx, dy = x-15.5, y-15.5
            r = math.hypot(dx, dy)
            a = math.atan2(dy, dx)
            ray = abs(math.sin(a*4)) < .22 and 10 <= r <= 14
            alpha = 255 if 5.3 <= r <= 7.5 or ray else 0
            pixels.extend((255, 255, 255, alpha))
    dib = struct.pack('<IiiHHIIiiII', 40, n, n*2, 1, 32, 0, len(pixels), 0, 0, 0, 0)
    mask = bytearray()
    for y in range(n):
        row = bytearray(4)
        for x in range(n):
            if not pixels[(y*n+x)*4+3]: row[x//8] |= 128 >> (x%8)
        mask.extend(row)
    data = dib + pixels + mask
    path = APP / 'sun.ico'
    path.write_bytes(struct.pack('<HHH',0,1,1) + struct.pack('<BBBBHHII',n,n,0,0,1,32,len(data),22) + data)
    return str(path)


from noir.display import monitor_brightness

class BrightnessWorker:
    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.cv = threading.Condition()
        self.pending = None
        self.read_requested = False
        self.generation = 0
        self.result = None
        self.closed = False
        threading.Thread(target=self.run, daemon=True).start()

    def read(self):
        with self.cv:
            self.read_requested = True
            self.cv.notify()

    def set(self, value):
        with self.cv:
            self.generation += 1
            self.pending = (self.generation, value)
            self.read_requested = False
            self.cv.notify()

    def run(self):
        pythoncom.CoInitialize()
        try:
            import screen_brightness_control as sbc
            while True:
                with self.cv:
                    self.cv.wait_for(lambda: self.closed or self.pending is not None or self.read_requested)
                    if self.closed: return
                    job = self.pending
                    self.pending = None
                    self.read_requested = False
                    generation = self.generation
                try:
                    if job is not None:
                        generation, value = job
                        monitor_brightness(value)
                    else:
                        value = monitor_brightness()
                    result = (generation, int(value), '')
                except Exception:
                    log_error()
                    result = (generation, None, 'Monitor unavailable - click to retry')
                with self.cv:
                    self.result = result
                try: G.PostMessage(self.hwnd, WM_RESULT, 0, 0)
                except Exception: return
        except Exception:
            log_error()
            with self.cv: self.result = (self.generation, None, 'Brightness library failed to load')
            try: G.PostMessage(self.hwnd, WM_RESULT, 0, 0)
            except Exception: pass
        finally:
            pythoncom.CoUninitialize()

    def stop(self):
        with self.cv:
            self.closed = True
            self.cv.notify()


class Tray:
    def __init__(self):
        self.value = None
        self.drag = False
        self.status = 'Reading monitor...'
        self.hinst = win32api.GetModuleHandle(None)
        self.taskbar_created = G.RegisterWindowMessage('TaskbarCreated')
        self.icon = G.LoadImage(0, make_icon(), C.IMAGE_ICON, 32, 32, C.LR_LOADFROMFILE)
        wc = G.WNDCLASS()
        wc.hInstance = self.hinst
        wc.lpszClassName = 'NoirRemotePublicTrayPopupV1'
        wc.lpfnWndProc = self.proc
        wc.hCursor = G.LoadCursor(0, C.IDC_ARROW)
        wc.hbrBackground = 0
        atom = G.RegisterClass(wc)
        self.hwnd = G.CreateWindowEx(C.WS_EX_TOOLWINDOW | C.WS_EX_TOPMOST, atom, 'Noir brightness', C.WS_POPUP,
                                    0,0,W,H,0,0,self.hinst,None)
        self.worker = BrightnessWorker(self.hwnd)
        self.add_icon()

    def add_icon(self):
        G.Shell_NotifyIcon(G.NIM_ADD, (self.hwnd, 1, G.NIF_ICON|G.NIF_MESSAGE|G.NIF_TIP, WM_TRAY, self.icon, 'Noir brightness'))

    def show(self):
        x,y = G.GetCursorPos()
        mon = win32api.MonitorFromPoint((x,y), C.MONITOR_DEFAULTTONEAREST)
        l,t,r,b = win32api.GetMonitorInfo(mon)['Work']
        px = max(l, min(x-W//2,r-W-8))
        py = max(t, min(y-H-12,b-H-8))
        self.status = 'Reading monitor...'
        self.worker.read()
        G.SetWindowPos(self.hwnd, C.HWND_TOPMOST, px,py,W,H,C.SWP_SHOWWINDOW)
        try: G.SetForegroundWindow(self.hwnd)
        except Exception: pass
        G.InvalidateRect(self.hwnd,None,False)

    def hide(self):
        self.drag = False
        G.ShowWindow(self.hwnd,C.SW_HIDE)

    def change(self, value):
        value = max(0,min(100,int(value)))
        if self.value == value: return
        self.value = value
        self.status = 'Adjusting...'
        self.worker.set(value)
        G.InvalidateRect(self.hwnd,None,False)

    def from_x(self,x):
        self.change(round((x-LEFT)*100/(RIGHT-LEFT)))

    def paint(self, hwnd):
        dc, ps = G.BeginPaint(hwnd)
        try:
            def rect(coords,color):
                brush = G.CreateSolidBrush(RGB(*color))
                try: G.FillRect(dc, coords, brush)
                finally: G.DeleteObject(brush)
            def text(s, coords, color=(235,235,235), flags=C.DT_LEFT|C.DT_SINGLELINE|C.DT_VCENTER):
                G.SetTextColor(dc, RGB(*color))
                G.DrawText(dc,s,-1,coords,flags)
            def circle(x,y,r,color):
                brush = G.CreateSolidBrush(RGB(*color))
                oldb = G.SelectObject(dc,brush)
                oldp = G.SelectObject(dc,G.GetStockObject(C.NULL_PEN))
                try: G.Ellipse(dc,x-r,y-r,x+r+1,y+r+1)
                finally:
                    G.SelectObject(dc,oldp); G.SelectObject(dc,oldb); G.DeleteObject(brush)
            rect((0,0,W,H),(0,0,0))
            rect((0,0,W,1),(30,30,30))
            G.SetBkMode(dc,C.TRANSPARENT)
            G.SelectObject(dc,G.GetStockObject(17))
            text('D I S P L A Y',(24,14,316,37),(160,160,160))
            text('Monitor  ·  Brightness',(24,39,230,62))
            text('--' if self.value is None else f'{self.value}%',(235,39,316,62),flags=C.DT_RIGHT|C.DT_SINGLELINE|C.DT_VCENTER)
            rect((LEFT,SY-3,RIGHT,SY+3),(42,42,42))
            if self.value is not None:
                x = LEFT+round((RIGHT-LEFT)*self.value/100)
                rect((LEFT,SY-3,x,SY+3),(235,235,235))
                circle(x,SY,8,(245,245,245))
            for i,v in enumerate((10,25,50,75,100)):
                x=24+i*60
                rect((x,108,x+52,135),(55,55,55) if self.value==v else (15,15,15))
                text(f'{v}%',(x,108,x+52,135),flags=C.DT_CENTER|C.DT_SINGLELINE|C.DT_VCENTER)
            text(self.status,(24,140,316,160),(150,150,150))
        finally: G.EndPaint(hwnd,ps)

    def menu(self):
        menu=G.CreatePopupMenu()
        G.AppendMenu(menu,C.MF_STRING,1,'Open brightness')
        G.AppendMenu(menu,C.MF_STRING,2,'Exit')
        x,y=G.GetCursorPos()
        try: G.SetForegroundWindow(self.hwnd)
        except Exception: pass
        try:
            cmd=G.TrackPopupMenu(menu,C.TPM_RETURNCMD|C.TPM_RIGHTBUTTON,x,y,0,self.hwnd,None)
            if cmd==1: self.show()
            elif cmd==2: G.DestroyWindow(self.hwnd)
        finally:
            G.DestroyMenu(menu)

    def proc(self,hwnd,msg,w,l):
        try:
            if msg==self.taskbar_created:
                self.add_icon(); return 0
            if msg==WM_TRAY:
                if l==C.WM_LBUTTONUP:
                    if G.IsWindowVisible(hwnd): self.hide()
                    else: self.show()
                elif l==C.WM_RBUTTONUP: self.menu()
                return 0
            if msg==WM_RESULT:
                with self.worker.cv: result=self.worker.result; gen=self.worker.generation
                if result and result[0]==gen:
                    if result[1] is not None: self.value=result[1]
                    self.status=result[2] or 'DDC/CI  ·  Hardware control'
                    G.InvalidateRect(hwnd,None,False)
                return 0
            if msg==C.WM_PAINT: self.paint(hwnd); return 0
            if msg==C.WM_ERASEBKGND: return 1
            if msg==C.WM_ACTIVATE and (w&0xffff)==C.WA_INACTIVE:
                if not self.drag: self.hide()
                return 0
            if msg==C.WM_LBUTTONDOWN:
                x,y=win32api.LOWORD(l),win32api.HIWORD(l)
                if 68<=y<=104:
                    self.drag=True; G.SetCapture(hwnd); self.from_x(x)
                elif 108<=y<=135:
                    for i,v in enumerate((10,25,50,75,100)):
                        if 24+i*60<=x<=76+i*60: self.change(v); break
                elif y>=140: self.worker.read()
                return 0
            if msg==C.WM_MOUSEMOVE and self.drag:
                x=ctypes.c_short(l&0xffff).value; self.from_x(x); return 0
            if msg==C.WM_LBUTTONUP and self.drag:
                self.drag=False; self.from_x(ctypes.c_short(l&0xffff).value); G.ReleaseCapture(); return 0
            if msg==C.WM_CAPTURECHANGED: self.drag=False; return 0
            if msg==C.WM_KEYDOWN:
                if w==C.VK_ESCAPE: self.hide()
                elif w in (C.VK_LEFT,C.VK_DOWN,C.VK_RIGHT,C.VK_UP) and self.value is not None:
                    self.change(self.value+(-5 if w in (C.VK_LEFT,C.VK_DOWN) else 5))
                return 0
            if msg==C.WM_DESTROY:
                self.worker.stop()
                try: G.Shell_NotifyIcon(G.NIM_DELETE,(hwnd,1))
                except Exception: pass
                G.PostQuitMessage(0); return 0
        except Exception: log_error()
        return G.DefWindowProc(hwnd,msg,w,l)


def main():
    import win32event
    mutex=win32event.CreateMutex(None,False,'Local\\NoirRemotePublicTrayV1')
    if win32api.GetLastError()==183:
        win32api.CloseHandle(mutex)
        return
    try:
        try: ctypes.windll.user32.SetProcessDPIAware()
        except Exception: pass
        app=Tray()
        G.PumpMessages()
    finally:
        win32api.CloseHandle(mutex)


if __name__=='__main__':
    try: main()
    except Exception:
        log_error()
        ctypes.windll.user32.MessageBoxW(0,'Brightness tray could not start. See error.log in LocalAppData\\NoirRemotePublicTray.','Brightness tray',0x10)
