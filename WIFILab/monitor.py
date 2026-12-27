import argparse, csv, json, time, secrets, statistics, os
from collections import deque
from pathlib import Path
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

class Monitor:
    def __init__(self):
        self.window = deque(maxlen=5)
        self.last = None
        self.seq = None
        self.ms = None

    def add(self, t, seq, rssi, prev_ms):
        if self.last is None or t-self.last >= 10 or seq <= self.seq:
            self.window.clear()
        self.last, self.seq = t, seq
        self.ms = prev_ms if prev_ms >= 0 else None
        self.window.append(rssi)

    def read(self, t):
        if self.last is None:
            return ('WAIT',None,None,None,None,None,None)
        age = max(0,t-self.last)
        if age >= 5:
            return ('OFFLINE' if age>=10 else 'STALE', self.seq,None,None,None,None,round(age,1))
        avg = statistics.mean(self.window)
        sd = statistics.stdev(self.window) if len(self.window)>1 else None
        state = 'GOOD' if avg>=-60 else 'FAIR' if avg>=-70 else 'WEAK' if avg>=-80 else 'POOR'
        return (state,self.seq,self.window[-1],round(avg,1),None if sd is None else round(sd,2),self.ms,round(age,1))

class Outputs:
    def __init__(self,a):
        self.led = self.buzz = self.screen = None
        if a.oled:
            from luma.core.interface.serial import i2c
            from luma.oled.device import ssd1306, sh1106
            self.screen = (ssd1306 if a.oled=='ssd1306' else sh1106)(
                i2c(port=1,address=a.address),width=128,height=64)
        if a.led:
            from gpiozero import LED
            self.led = LED(17)
        if a.buzzer:
            from gpiozero import DigitalOutputDevice
            self.buzz = DigitalOutputDevice(27,active_high=a.buzzer=='high',initial_value=False)
        self.old = None
        self.drawn = -1

    def show(self,row,t):
        state,seq,r,avg,sd,ms,age = row
        if state != self.old:
            self.old = state
            if self.led:
                if state == 'GOOD': self.led.on()
                elif state in ('WAIT','OFFLINE'): self.led.off()
                else:
                    period = 0.65 if state=='FAIR' else 0.16
                    self.led.blink(period,period)
            if self.buzz:
                if state in ('POOR','OFFLINE'): self.buzz.blink(0.15,1.85)
                else: self.buzz.off()
        if self.screen and t-self.drawn >= 0.45:
            from luma.core.render import canvas
            self.drawn = t
            def val(x): return '--' if x is None else str(x)
            lines = ['WiFi  '+state,'RSSI '+val(r)+' dBm','MA5  '+val(avg)+' dBm',
                     'SD   '+val(sd)+' dB','Prev HTTP '+val(ms)+' ms' if r is not None else 'Age '+val(age)+' s']
            with canvas(self.screen) as draw:
                for i,line in enumerate(lines):
                    draw.text((0,i*12),line,fill='white')
    def close(self):
        for obj in (self.led,self.buzz):
            if obj is not None:
                obj.off()
                obj.close()
        if self.screen: self.screen.cleanup()

HEADER = ['time','seconds','state','seq','rssi','ma5','sd','prev_http_ms','age_s']
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--oled',choices=['ssd1306','sh1106'])
    p.add_argument('--address',type=lambda x:int(x,0),default=0x3c)
    p.add_argument('--led',action='store_true')
    p.add_argument('--buzzer',choices=['high','low'])
    p.add_argument('--test',action='store_true')
    p.add_argument('--key',action='store_true')
    p.add_argument('--bind',default='0.0.0.0')
    a=p.parse_args()
    keyfile=Path('.key')
    if not keyfile.exists():
        with open(os.open(keyfile,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'w') as f:
            f.write(secrets.token_hex(16))
    key=keyfile.read_text().strip()
    if not key: raise ValueError('Empty .key')
    if a.key:
        print(key)
        return
    out=Outputs(a)
    try:
        if a.test:
            for s in ('GOOD','FAIR','POOR','OFFLINE','WAIT'):
                print(s)
                out.show((s,None,None,None,None,None,None),time.monotonic())
                time.sleep(2)
            return
        serve(a,key,out)
    except KeyboardInterrupt:
        print('Stopped')
    finally:
        out.close()

def serve(a,key,out):
    m=Monitor()
    start=time.monotonic()
    Path('runs').mkdir(exist_ok=True)
    path=Path('runs')/datetime.now().strftime('live_%Y%m%d_%H%M%S.csv')
    previous=None
    def update(sample=False):
        nonlocal previous
        t=time.monotonic()-start
        row=m.read(t)
        if sample or row[0]!=previous:
            previous=row[0]
            writer.writerow([datetime.now().isoformat(timespec='milliseconds'),round(t,3),*row])
            f.flush()
            print(round(t,1),*row,flush=True)
        out.show(row,t)
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(1)
        def log_message(self,*args): pass
        def reply(self,code,body=b''):
            self.send_response(code)
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def do_GET(self):
            self.reply(200,b'WiFiLab ready') if self.path=='/' else self.reply(404)
        def do_POST(self):
            if self.path!='/sample': return self.reply(404)
            if self.headers.get('X-Key')!=key: return self.reply(403)
            try:
                n=int(self.headers['Content-Length'])
                if not 0<n<=256: raise ValueError()
                d=json.loads(self.rfile.read(n))
                values=[d[k] for k in ('seq','rssi','prev_ms')]
                if not all(type(v) is int for v in values): raise ValueError()
                seq,r,ms=values
                if not (0<=seq<2**32 and -127<=r<0 and -1<=ms<=60000): raise ValueError()
            except (ValueError,KeyError,TypeError,TimeoutError):
                return self.reply(400)
            m.add(time.monotonic()-start,*values)
            self.reply(200,b'OK')
            update(True)
    with HTTPServer((a.bind,8080),Handler) as http, path.open('x',newline='') as f:
        http.timeout=0.1
        writer=csv.writer(f)
        writer.writerow(HEADER)
        print('Listening :8080 |',path)
        while True:
            update()
            http.handle_request()
if __name__=='__main__': main()
