import csv,sys,statistics as st,random
from pathlib import Path
from monitor import Monitor,HEADER
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.ticker import MaxNLocator

def demo():
    rng=random.Random(33)
    m=Monitor()
    path=Path('demo_simulated.csv')
    with path.open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(HEADER)
        seq=0
        for t in range(121):
            if 72<=t<92:
                if t not in (75,80): continue
            elif t%2: continue
            else:
                seq+=1
                mean=-49 if t<24 else -66 if t<44 else -84 if t<72 else -54
                m.add(t,seq,mean+rng.randint(-4,4),-1 if t in (0,92) else rng.randint(9,38))
            w.writerow(['SIM',t,*m.read(t)])
    return path

def plot(path):
    with path.open() as f: rows=list(csv.DictReader(f))
    valid=[d for d in rows if d['rssi']]
    if not valid: sys.exit('No samples yet. Check HTTP=200.')
    sim=any(d['time']=='SIM' for d in rows)
    x=[float(d['seconds']) for d in rows]
    def series(k): return [float(d[k] or 'nan') for d in rows]
    r=[int(d['rssi']) for d in valid]
    ms=[int(d['prev_http_ms']) for d in valid if d['prev_http_ms']]
    sd=round(st.stdev(r),2) if len(r)>1 else '--'
    med=st.median(ms) if ms else '--'
    count=sum(d['state']=='OFFLINE' for d in rows)
    print('samples',len(r),'mean',round(st.mean(r),2),'SD',sd,'median HTTP ms',med,'offline events',count)
    plt.rcParams['font.family']=['DejaVu Sans','Noto Sans CJK JP']
    plt.rcParams['axes.unicode_minus']=False
    navy='#142f48'
    fig=plt.figure(figsize=(12,7),facecolor='#f2f6fa')
    def label(x,y,s,size=12,c=navy):
        fig.text(x,y,s,fontsize=size,color=c,va='center')
    label(.07,.934,'Wi-Fi 訊號品質與異常預警',23)
    label(.73,.93,'模擬資料   /   SIMULATION' if sim else '實機紀錄   /   LIVE LOG',13,'#b34028' if sim else '#007367')
    for i,(name,v) in enumerate([('有效樣本',len(r)),('平均 RSSI',f'{st.mean(r):.1f} dBm'),('全程標準差',f'{sd} dB'),('HTTP 耗時中位數',f'{med} ms'),('離線事件',count)]):
        label(.07+i*.184,.843,name,11,'#49627a')
        label(.07+i*.184,.795,str(v),17)
    ax=fig.add_axes([.085,.34,.87,.37])
    ax.plot(x,series('rssi'),'.-',color='#7c9fc2',label='原始 RSSI',lw=1.4)
    ax.plot(x,series('ma5'),color='#00766a',label='最近 5 筆平均',lw=2.6)
    ax.axhline(-80,color='#c04a32',ls='--',label='弱訊號告警門檻')
    ax.set_ylabel('RSSI (dBm)')
    ax.set_ylim(min(-90,min(r)-4),max(-40,max(r)+5))
    ax.legend(ncol=3,frameon=False,loc='upper center',bbox_to_anchor=(.5,1.14))
    ax.grid(axis='y',alpha=.22)
    ax.tick_params(labelbottom=False)
    bar=fig.add_axes([.085,.235,.87,.068],sharex=ax)
    colors=dict(GOOD='#00766a',FAIR='#72b6b0',WEAK='#e9b447',POOR='#d44c38',STALE='#916ca9',OFFLINE=navy,WAIT='#bbc9d6')
    for a,b,d in zip(x,x[1:]+[x[-1]+.25],rows): bar.axvspan(a,b,color=colors[d['state']],lw=0)
    bar.set_xlim(0,x[-1]+.25)
    bar.set_yticks([])
    bar.set_ylabel('狀態',rotation=0,labelpad=22,va='center')
    bar.set_xlabel('經過時間（秒）')
    for axis in (bar,ax):
        for s in axis.spines.values(): s.set_visible(False)
        axis.tick_params(colors=navy)
    for i,(k,c) in enumerate(colors.items()):
        label(.085+i*.127,.123,'■',14,c)
        label(.104+i*.127,.123,k,10)
    label(.085,.055,'資料空白表示未收到有效回報。最後一筆後滿 5 秒標示 STALE，滿 10 秒標示 OFFLINE。',11,'#49627a')
    fig.savefig(path.with_suffix('.png'),dpi=150)
    plt.close(fig)
if __name__=='__main__':
    arg=sys.argv[1] if len(sys.argv)>1 else '--latest'
    if arg=='--demo': path=demo()
    elif arg=='--latest':
        path=max(Path('runs').glob('live_*.csv'),default=None)
        if path is None: sys.exit('No live CSV')
    else: path=Path(arg)
    plot(path)
