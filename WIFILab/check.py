from monitor import Monitor
m=Monitor()
assert m.read(0)[0]=='WAIT'
for i,r in enumerate([-60,-70,-80,-90,-100]):
    m.add(2*i,i,r,-1)
assert m.read(8)[2:5]==(-100,-80,15.81)
assert m.read(13)[0]=='STALE'
assert m.read(18)[0]=='OFFLINE'
m.add(20,5,-49,12)
assert m.read(20)[3]==-49
for v,name in [(-60,'GOOD'),(-61,'FAIR'),(-70,'FAIR'),(-71,'WEAK'),(-80,'WEAK'),(-81,'POOR')]:
    m.add(30,0,v,-1)
    assert m.read(30)[0]==name
print('PASS')
