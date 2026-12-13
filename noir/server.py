import ctypes, socket, struct, json, secrets, base64, hashlib, os, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from pathlib import Path
import subprocess, re
TOKEN_FILE=Path(os.environ.get('LOCALAPPDATA',str(Path.home()))) / 'NoirRemotePublic' / 'token.txt'
TOKEN_FILE.parent.mkdir(parents=True,exist_ok=True)
if not TOKEN_FILE.exists():
 TOKEN_FILE.write_text(secrets.token_urlsafe(24),encoding='ascii')
TOKEN=TOKEN_FILE.read_text(encoding='ascii').strip()
KEYS={'play':0xB3,'next':0xB0,'prev':0xB1,'up':0xAF,'down':0xAE,'mute':0xAD}
state={}; lock=threading.Lock(); control_lock=threading.Lock()
updated=0
active_until=0
history=[]; sleep_deadline=0
def timer_worker():
 global sleep_deadline
 while True:
  time.sleep(1)
  with control_lock:
   with lock:
    if not sleep_deadline or time.monotonic()<sleep_deadline: continue
    if time.monotonic()-updated>12 or 'error' in state: continue
    playing=state.get('playing'); sleep_deadline=0
   if playing:
    try: native('toggle')
    except Exception: pass

def reader():
 global state, updated
 while True:
  if time.monotonic()>active_until and not sleep_deadline:
   time.sleep(2); continue
  try:
   with socket.create_connection(('127.0.0.1',26540),timeout=10) as s:
    key=base64.b64encode(os.urandom(16)).decode()
    s.sendall(f'GET / HTTP/1.1\r\nHost: 127.0.0.1:26540\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n'.encode())
    f=s.makefile('rb'); status=f.readline(); headers={}
    while True:
     line=f.readline()
     if line in (b'\r\n',b''): break
     k,v=line.decode().split(':',1); headers[k.lower()]=v.strip()
    expected=base64.b64encode(hashlib.sha1((key+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
    if b' 101 ' not in status or headers.get('sec-websocket-accept')!=expected: raise ValueError('WebSocket handshake failed')
    parts=b''
    while time.monotonic()<active_until or sleep_deadline:
     h=f.read(2)
     if len(h)!=2: break
     a,b=h; n=b&127
     if n==126: n=struct.unpack('!H',f.read(2))[0]
     elif n==127: n=struct.unpack('!Q',f.read(8))[0]
     if n>4000000: raise ValueError('Frame too large')
     mask=f.read(4) if b&128 else None; data=f.read(n)
     if len(data)!=n: break
     if mask: data=bytes(x^mask[i%4] for i,x in enumerate(data))
     op=a&15
     if op==8: break
     if op==9:
      m=os.urandom(4); s.sendall(bytes([0x8A,0x80|len(data)])+m+bytes(x^m[i%4] for i,x in enumerate(data))); continue
     if op not in (0,1): continue
     parts+=data
     if a&128:
      obj=json.loads(parts); parts=b''
      if isinstance(obj,dict) and 'title' in obj:
       with lock:
        state=obj; updated=time.monotonic()
        if obj.get('title') and (not history or (history[0]['title'],history[0]['artist'])!=(obj.get('title'),obj.get('artist',''))):
         history.insert(0,{k:obj.get(k,'') for k in ('title','artist','cover_url')}); del history[100:]
  except Exception as e:
   with lock: state={'error':str(e)}
  time.sleep(1)
PAGE=Path(__file__).with_name('index.html').read_text(encoding='utf-8')
def press(key):
 ctypes.windll.user32.keybd_event(key,0,0,0)
 ctypes.windll.user32.keybd_event(key,0,2,0)
def native(cmd, **kwargs):
 import websocket
 w=websocket.create_connection('ws://127.0.0.1:26540',timeout=4,suppress_origin=True)
 try:
  w.recv()
  w.send(json.dumps(dict(cmd=cmd,**kwargs)))
 finally:
  w.close()
def pc_volume(value=None):
 import uuid
 from ctypes import wintypes
 class GUID(ctypes.Structure):
  _fields_=[('data',ctypes.c_ubyte*16)]
 def guid(s): return GUID.from_buffer_copy(uuid.UUID(s).bytes_le)
 ole=ctypes.WinDLL('ole32')
 ole.CoInitializeEx.argtypes=[ctypes.c_void_p,wintypes.DWORD]
 ole.CoInitializeEx.restype=ctypes.c_long
 hr=ole.CoInitializeEx(None,0)
 if hr<0: raise OSError('Core Audio COM initialization failed')
 enum=ctypes.c_void_p(); device=ctypes.c_void_p(); endpoint=ctypes.c_void_p()
 def call(obj,index,types,*args):
  table=ctypes.cast(obj,ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
  fn=ctypes.WINFUNCTYPE(ctypes.c_long,ctypes.c_void_p,*types)(table[index])
  hr=fn(obj,*args)
  if hr<0: raise OSError(f'Core Audio error 0x{hr & 0xffffffff:08x}')
 def release(obj):
  if obj.value:
   table=ctypes.cast(obj,ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
   ctypes.WINFUNCTYPE(ctypes.c_ulong,ctypes.c_void_p)(table[2])(obj)
 try:
  cls=guid('BCDE0395-E52F-467C-8E3D-C4579291692E'); iid=guid('A95664D2-9614-4F35-A746-DE8DB63617E6')
  ole.CoCreateInstance.argtypes=[ctypes.POINTER(GUID),ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(GUID),ctypes.POINTER(ctypes.c_void_p)]
  ole.CoCreateInstance.restype=ctypes.c_long
  if ole.CoCreateInstance(ctypes.byref(cls),None,23,ctypes.byref(iid),ctypes.byref(enum))<0: raise OSError('Cannot open Windows audio')
  call(enum,4,[ctypes.c_int,ctypes.c_int,ctypes.POINTER(ctypes.c_void_p)],0,1,ctypes.byref(device))
  iid=guid('5CDF2C82-841E-4546-9722-0CF74078229A')
  call(device,3,[ctypes.POINTER(GUID),wintypes.DWORD,ctypes.c_void_p,ctypes.POINTER(ctypes.c_void_p)],ctypes.byref(iid),23,None,ctypes.byref(endpoint))
  if value is not None: call(endpoint,7,[ctypes.c_float,ctypes.c_void_p],value,None)
  level=ctypes.c_float()
  call(endpoint,9,[ctypes.POINTER(ctypes.c_float)],ctypes.byref(level))
  return float(level.value)
 finally:
  for obj in (endpoint,device,enum): release(obj)
  ole.CoUninitialize()

def choose(target):
 with control_lock:
  with lock: q=list(state.get('up_next',[]))
  if not any(x.get('id')==target.get('id') and x.get('index')==target.get('index') for x in q): raise ValueError('Queue changed. Tap again.')
  native('jump',value=target['index'],id=target['id'])
def seek(target):
 with control_lock:
  with lock: current=dict(state)
  if target.get('title')!=current.get('title') or target.get('artist')!=current.get('artist'): raise ValueError('Song changed. Try again.')
  position=float(target['position'])
  if not 0<=position<=float(current.get('duration',0)): raise ValueError('Invalid playback position')
  native('seek',value=position)
def search_music(query):
 from ytmusicapi import YTMusic
 if not isinstance(query,str) or not 1<=len(query.strip())<=160: raise ValueError('Invalid search')
 results=YTMusic().search(query.strip(),filter='songs',limit=20)
 return [dict(id=x['videoId'],title=x.get('title',''),artist=', '.join(a.get('name','') for a in x.get('artists',[])),cover_url=(x.get('thumbnails') or [{}])[-1].get('url','')) for x in results[:30] if x.get('videoId')]
def play_id(vid):
 if not isinstance(vid,str) or not re.fullmatch(r'[A-Za-z0-9_-]{11}',vid): raise ValueError('Invalid video ID')
 exe=Path(os.environ.get('NOIR_YTM_EXE') or str(Path(os.environ['LOCALAPPDATA'])/'Programs'/'ytm-rs'/'ytm-rs.exe'))
 if not exe.is_file(): raise ValueError('YTM-RS executable not found')
 subprocess.Popen([str(exe),'https://music.youtube.com/watch?v='+vid],creationflags=0x08000000)
from noir.display import monitor_brightness

def display_request(value=None):
 import pythoncom
 pythoncom.CoInitialize()
 try: return monitor_brightness(value)
 finally: pythoncom.CoUninitialize()



# Additional controls are invoked only by explicit requests.
power_lock=threading.Lock(); power_job=None; power_deadline=0
input_lock=threading.Lock()
def control_state():
 try: v=pc_volume()
 except Exception: v=None
 with power_lock: remaining=max(0,int(power_deadline-time.monotonic()))
 return dict(volume=v,power_remaining=remaining)
def pc_action(action):
 if action in ('display_off','display_on'):
  from ctypes import wintypes as w
  f=ctypes.windll.user32.SendMessageTimeoutW
  f.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM,w.UINT,w.UINT,ctypes.POINTER(ctypes.c_size_t)]; f.restype=w.LPARAM
  result=ctypes.c_size_t(); f(0xffff,0x112,0xf170,2 if action=='display_off' else -1,2,1000,ctypes.byref(result))
  if action=='display_on': ctypes.windll.user32.mouse_event(1,1,0,0,0)
 elif action=='lock':
  if not ctypes.windll.user32.LockWorkStation(): raise OSError('Lock failed')
 elif action=='sleep':
  f=ctypes.windll.powrprof.SetSuspendState; f.argtypes=[ctypes.c_ubyte]*3; f.restype=ctypes.c_ubyte
  if not f(0,0,0): raise OSError('Sleep failed')
 elif action in ('shutdown','restart'):
  subprocess.Popen(['shutdown.exe','/s' if action=='shutdown' else '/r','/t','0'],creationflags=0x08000000)
 elif action=='bedtime':
  try: native('set_volume',value=.20)
  except Exception: pc_volume(.20)
  pc_action('display_off')
 else: raise ValueError('Unknown action')
def delayed_action(action):
 try: pc_action(action)
 except Exception as e:
  with (TOKEN_FILE.parent/'noir.log').open('a',encoding='utf-8') as f: f.write(time.strftime('%Y-%m-%d %H:%M:%S')+' '+action+': '+str(e)+'\n')
def schedule_action(action):
 if action not in ('display_off','display_on','lock','sleep','shutdown','restart','bedtime'): raise ValueError('Unknown action')
 t=threading.Timer(.6,delayed_action,args=(action,));t.daemon=True;t.start()
def power_timer(minutes):
 global power_job,power_deadline
 if type(minutes) is not int or minutes not in (0,15,30,60,90): raise ValueError('Invalid timer')
 with power_lock:
  if power_job: power_job.cancel()
  power_deadline=time.monotonic()+minutes*60 if minutes else 0
  power_job=None
  if minutes:
   power_job=threading.Timer(minutes*60,delayed_action,args=('shutdown',));power_job.daemon=True;power_job.start()
def input_action(d):
 import win32api,win32con as C
 kind=d['kind']
 with input_lock:
  if kind=='move':
   x,y=d['dx'],d['dy']
   if any(type(n) is not int or abs(n)>500 for n in (x,y)): raise ValueError('Invalid movement')
   win32api.mouse_event(C.MOUSEEVENTF_MOVE,x,y,0,0)
  elif kind=='click':
   flags={'left':(2,4),'right':(8,16)}[d['button']]
   for f in flags: win32api.mouse_event(f,0,0,0,0)
  elif kind=='scroll':
   n=d['delta']
   if n not in (-120,120): raise ValueError('Invalid scroll')
   win32api.mouse_event(C.MOUSEEVENTF_WHEEL,0,0,n,0)
  elif kind=='key':
   k={'enter':13,'backspace':8,'escape':27}[d['key']];win32api.keybd_event(k,0,0,0);win32api.keybd_event(k,0,2,0)
  elif kind=='text':
   text=d['text']
   if not isinstance(text,str) or len(text)>4000: raise ValueError('Invalid text')
   from ctypes import wintypes as w
   class K(ctypes.Structure): _fields_=[('vk',w.WORD),('scan',w.WORD),('flags',w.DWORD),('time',w.DWORD),('extra',ctypes.c_size_t)]
   class M(ctypes.Structure): _fields_=[('dx',w.LONG),('dy',w.LONG),('data',w.DWORD),('flags',w.DWORD),('time',w.DWORD),('extra',ctypes.c_size_t)]
   class U(ctypes.Union): _fields_=[('k',K),('m',M)]
   class I(ctypes.Structure): _fields_=[('type',w.DWORD),('u',U)]
   raw=text.encode('utf-16-le'); items=[]
   for (unit,) in struct.iter_unpack('<H',raw):
    for flag in (4,6): items.append(I(1,U(k=K(0,unit,flag,0,0))))
   if items:
    arr=(I*len(items))(*items); f=ctypes.windll.user32.SendInput;f.argtypes=[w.UINT,ctypes.POINTER(I),ctypes.c_int];f.restype=w.UINT
    if f(len(arr),arr,ctypes.sizeof(I))!=len(arr): raise OSError('Windows blocked some input')
  else: raise ValueError('Unknown input')
def clipboard(value=None):
 import win32clipboard as c
 if value is not None and (not isinstance(value,str) or len(value)>16000): raise ValueError('Invalid text')
 with input_lock:
  c.OpenClipboard()
  try:
   if value is None: return c.GetClipboardData(13)[:16000] if c.IsClipboardFormatAvailable(13) else ''
   c.EmptyClipboard();c.SetClipboardText(value,13)
  finally: c.CloseClipboard()
def _session_groups(sessions):
 groups={}
 for x in sessions:
  try:
   status=getattr(x,'State',None)
   if getattr(status,'value',status)==2: continue
   proc=x.Process
   name=proc.name() if proc else 'System sounds'
   key='app:'+name.casefold() if proc else 'system'
   volume=float(x.SimpleAudioVolume.GetMasterVolume())
   group=groups.setdefault(key,dict(name=name,items=[],levels=[]))
   group['items'].append(x); group['levels'].append(volume)
  except Exception: continue
 return groups

def _audio_operation(action,d):
 from pycaw.pycaw import AudioUtilities as A
 if action=='output':
  devices=A.GetAllDevices(data_flow=0,device_state=1)
  if not any(x.id==d['id'] for x in devices): raise ValueError('Output unavailable')
  from pycaw.constants import ERole
  A.SetDefaultDevice(d['id'],roles=[ERole.eConsole,ERole.eMultimedia,ERole.eCommunications]);return
 groups=_session_groups(A.GetAllSessions())
 if action=='appvolume':
  v=float(d['value'])
  if not 0<=v<=1: raise ValueError('Invalid volume')
  group=groups.get(d['id'])
  if not group: raise ValueError('Audio application ended; refresh mixer')
  failures=0
  for x in group['items']:
   try: x.SimpleAudioVolume.SetMasterVolume(v,None)
   except Exception: failures+=1
  if failures: raise RuntimeError(f'{failures} audio session(s) could not be changed; refresh mixer')
  return
 devices=A.GetAllDevices(data_flow=0,device_state=1)
 result=[dict(id=k,name=g['name'],volume=max(g['levels']),count=len(g['items']),mixed=max(g['levels'])-min(g['levels'])>0.005) for k,g in groups.items()]
 result.sort(key=lambda x:x['name'].casefold())
 return dict(devices=[dict(id=x.id,name=x.FriendlyName or 'Audio output') for x in devices],default_id=A.GetSpeakers().id,sessions=result)

# One lazy worker owns all pycaw objects, with no idle polling.
import queue
_audio_jobs=queue.Queue(); _audio_guard=threading.Lock(); _audio_thread=None

def _audio_worker():
 import gc, pythoncom
 pythoncom.CoInitialize()
 try:
  while True:
   job=_audio_jobs.get()
   if job is None: break
   action,data,reply=job
   try: reply.put((True,_audio_operation(action,data)))
   except Exception as exc: reply.put((False,str(exc)))
   finally: gc.collect()
 finally:
  gc.collect()
  pythoncom.CoUninitialize()

def audio_request(action,d):
 global _audio_thread
 with _audio_guard:
  if _audio_thread is None or not _audio_thread.is_alive():
   _audio_thread=threading.Thread(target=_audio_worker,daemon=True,name='NoirAudio')
   _audio_thread.start()
  reply=queue.Queue(maxsize=1); _audio_jobs.put((action,d,reply))
 try: ok,result=reply.get(timeout=15)
 except queue.Empty: raise RuntimeError('Windows audio request timed out')
 if not ok: raise RuntimeError(result)
 return result

def stop_audio():
 with _audio_guard:
  if _audio_thread is not None and _audio_thread.is_alive():
   _audio_jobs.put(None); _audio_thread.join(timeout=5)

class Handler(BaseHTTPRequestHandler):
 def send(self,code,body=b'',kind='text/plain'):
  self.send_response(code); self.send_header('Content-Type',kind); self.send_header('Cache-Control','no-store'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
 def valid_host(self):
  return self.headers.get('Host') == f'{self.server.server_address[0]}:{self.server.server_address[1]}'
 def do_GET(self):
  if not self.valid_host(): self.send(403); return
  global active_until
  p=urlsplit(self.path).path
  if p==f'/{TOKEN}/': self.send(200,PAGE.encode(),'text/html; charset=utf-8')
  elif p in [f'/{TOKEN}/'+x for x in ('control','brightness','audio','clipboard')]:
   try:
    key=p.rsplit('/',1)[1]
    data={'control':control_state,'brightness':lambda:{'value':display_request()},'audio':lambda:audio_request('list',{}),'clipboard':lambda:{'text':clipboard()}}[key]()
    self.send(200,json.dumps(data).encode(),'application/json')
   except Exception as e: self.send(503,str(e).encode())
  elif p==f'/{TOKEN}/state':
   active_until=time.monotonic()+15
   try: master=pc_volume()
   except Exception: master=None
   with lock: data=json.dumps(dict(state if time.monotonic()-updated<12 else {'error':'Player offline'},pc_volume=master,history=history,sleep_remaining=max(0,int(sleep_deadline-time.monotonic())))).encode()
   self.send(200,data,'application/json')
  else: self.send(404)
 def do_POST(self):
  global sleep_deadline
  p=urlsplit(self.path).path; prefix=f'/{TOKEN}/cmd/'
  if not self.valid_host() or self.headers.get('X-Noir-Request') != '1' or self.headers.get('Origin') not in (None,'http://'+self.headers.get('Host','')): self.send(403); return
  key=p.rsplit('/',1)[-1]
  if p==f'/{TOKEN}/'+key and key in ('brightness','pcaction','powertimer','input','clipboard','output','appvolume'):
   try:
    n=int(self.headers.get('Content-Length','0'))
    if not 0<n<=100000 or self.headers.get_content_type()!='application/json': raise ValueError('Invalid request')
    d=json.loads(self.rfile.read(n))
    if key=='brightness': display_request(d['value'])
    elif key=='pcaction': schedule_action(d['action'])
    elif key=='powertimer': power_timer(d['minutes'])
    elif key=='input': input_action(d)
    elif key=='clipboard': clipboard(d['text'])
    else: audio_request(key,d)
    self.send(204)
   except Exception as e: self.send(400,str(e).encode())
   return
  if p in (f'/{TOKEN}/search',f'/{TOKEN}/playid',f'/{TOKEN}/musicvolume',f'/{TOKEN}/pcvolume'):
   try:
    n=int(self.headers.get('Content-Length','0'))
    if not 0<n<=2048: raise ValueError('Invalid request')
    data=json.loads(self.rfile.read(n))
    if p.endswith('/search'):
     self.send(200,json.dumps(search_music(data['query'])).encode(),'application/json'); return
    with control_lock:
     if p.endswith('/playid'): play_id(data['id'])
     else:
      v=float(data['value'])
      if not 0<=v<=1: raise ValueError('Invalid volume')
      if p.endswith('/pcvolume'): pc_volume(v)
      else: native('set_volume',value=v)
    self.send(204)
   except Exception as e: self.send(400,str(e).encode())
   return
  if p==f'/{TOKEN}/timer':
   try:
    n=int(self.headers.get('Content-Length','0'))
    if not 0<n<=256: raise ValueError('Invalid request')
    minutes=json.loads(self.rfile.read(n))['minutes']
    if minutes not in (0,15,30,60,90): raise ValueError('Invalid timer')
    with lock: sleep_deadline=time.monotonic()+minutes*60 if minutes else 0
    self.send(204)
   except Exception as e: self.send(400,str(e).encode())
   return
  if p in (f'/{TOKEN}/choose',f'/{TOKEN}/seek'):
   try:
    n=int(self.headers.get('Content-Length','0'))
    if not 0<n<=2048: raise ValueError('Invalid request')
    target=json.loads(self.rfile.read(n))
    if not isinstance(target,dict): raise ValueError('Invalid song')
    (seek if p.endswith('/seek') else choose)(target); self.send(204)
   except Exception as e: self.send(409,str(e).encode())
   return
  if not p.startswith(prefix) or p[len(prefix):] not in KEYS: self.send(404); return
  try:
   with control_lock:
    k=p[len(prefix):]
    if k in ('play','prev','next'): native('toggle' if k=='play' else k)
    else: press(KEYS[k])
   self.send(204)
  except Exception as e: self.send(409,str(e).encode())
 def log_message(self,*args): pass
if __name__=='__main__':
 import sys,traceback
 # comtypes initializes COM on first import; do that on the main thread
 # so its process-exit cleanup belongs to the same apartment.
 import comtypes
 def report_error(t,v,tb):
  with (TOKEN_FILE.parent/'noir.log').open('a',encoding='utf-8') as f: traceback.print_exception(t,v,tb,file=f)
 sys.excepthook=report_error
 while True:
  try:
   with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
    sock.connect(('1.1.1.1',80)); ip=sock.getsockname()[0]
   break
  except OSError: time.sleep(5)
 ip=os.environ.get('NOIR_BIND_IP') or ip
 port=int(os.environ.get('NOIR_PORT','8765'))
 server=ThreadingHTTPServer((ip,port),Handler)
 server.daemon_threads=True
 threading.Thread(target=reader,daemon=True).start()
 threading.Thread(target=timer_worker,daemon=True).start()
 if __import__('sys').stdout is not None: print(f'Open in Safari: http://{ip}:{port}/{TOKEN}/',flush=True)
 if __import__('sys').stdout is not None: print('Keep this window open. Ctrl+C to stop.',flush=True)
 try: server.serve_forever()
 except KeyboardInterrupt: pass
 finally:
  server.server_close()
  stop_audio()
