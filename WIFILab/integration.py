import tempfile,subprocess,sys,time,urllib.request as u,urllib.error,csv
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
    p=subprocess.Popen([sys.executable,str(Path('monitor.py').resolve()),'--bind','127.0.0.1'],cwd=tmp)
    try:
        time.sleep(.6)
        url='http://127.0.0.1:8080/'
        assert u.urlopen(url).read()==b'WiFiLab ready'
        key=Path(tmp,'.key').read_text()
        def post(r,k,expected):
            req=u.Request(url+'sample',('{"seq":1,"rssi":%d,"prev_ms":-1}'%r).encode(),{'X-Key':k})
            try: code=u.urlopen(req).status
            except urllib.error.HTTPError as e: code=e.code
            assert code==expected
        post(-50,'bad',403)
        post(1,key,400)
        post(-83,key,200)
        time.sleep(10.4)
        post(-51,key,200)
        time.sleep(.3)
        with next(Path(tmp,'runs').glob('*.csv')).open() as f:
            assert [r['state'] for r in csv.DictReader(f)]==['WAIT','POOR','STALE','OFFLINE','GOOD']
        print('HTTP PASS')
    finally:
        p.terminate()
        p.wait()
