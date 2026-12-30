"""Signed APK offline model. Checks motion, 59 -> 0, rapid taps and both AOD endpoints.
Not a Wear OS benchmark. No encoded frames are used in the APK."""
from check import *
import numpy as np
from PIL import ImageChops
from hashlib import sha256

FPS=60
TAPS=[.45,2.4,4.3,6.1,6.48,7.3,8.5,8.65,8.75,9.8,10.8]
def sweep(i):
    t=i/FPS
    s=(56.4+t)%60
    m=43+int((56.4+t)//60)+s/60
    sp,mp=[progress(t,TAPS,k) for k in (0,1)]
    assert 0<=sp<=1 and 0<=mp<=1
    mid=mid_weight(t,TAPS)
    events=[a for a in TAPS if a<=t]
    mode=len(events)%3
    previous=events[-2] if len(events)>1 else -10
    fast=bool(events) and mode>0 and events[-1]-previous>=1.1
    stamp=10000+int(10*(56.4+events[-1]))+7000000*fast if events else 2
    steady={k:settled(int(10*(56.4+t)),stamp,mode,k) for k in 'sm'}
    plate=render(s,m,sp,mp,scales_only=True,steady=steady,mid=mid)
    if any(steady.values()):
        ref=render(s,m,sp,mp,scales_only=True,mid=mid)
        delta=np.abs(np.asarray(ref,dtype=np.int16)-np.asarray(plate,dtype=np.int16))
        assert delta.mean()<1.0,(i,delta.mean())
    r,g,b=np.array(plate,dtype=np.int16).transpose(2,0,1)
    mint=((g-r>35)&(g-b>6)&(b>70)).sum()
    violet=((b-r>50)&(r-g>5)&(r>50)&(b>135)).sum()
    assert min(mint,violet)>100,(i,mint,violet)
    pic=render(s,m,sp,mp,steady=steady,mid=mid)
    return pic.tobytes(),int(mint),int(violet),sha256(plate.tobytes()).digest()

def verify():
    assert 'rest_arc' not in sprites and b'rest_arc' not in xml
    rest=group('both resting rings')
    assert variant(rest)=='255' and rest.get('alpha')=='0'
    assert [a.get('resource') for a in rest.iter('Image')]==['shade','dual_rest']
    assert sprites['shade'].getchannel('A').getextrema()==(255,255)
    assert all(n.get('duration')=='1.0' for n in scene.iter('Variant'))
    assert variant(group('awake'))=='0'
    assert variant(scene.find('AnalogClock/SecondHand'))=='0'
    assert variant(scene.find("PartImage[Image][@alpha='0']"))=='148'
    for mode in ('close','keep'):
        frames=[]
        for k in range(3):
            a=render(0,44,k>0,k>1,night=mode)
            b=render(27,44,k>0,k>1,night=mode)
            assert a.tobytes()==b.tobytes()
            frames.append(a.tobytes())
            a.save(ROOT/'build'/f'{mode}{k}.png')
        assert len(set(frames))==(1 if mode=='close' else 3)
    # At the seam the instantaneous point velocity is bounded by r * omega.
    for k,rate in [('s',1),('m',1/60)]:
        for p in (0,.1,.5,.9,1):
            for i in range(-60,60):
                a=at_center(k,p,(i/FPS)*pi/30*rate % (2*pi))
                b=at_center(k,p,((i+1)/FPS)*pi/30*rate % (2*pi))
                limit=(818 if k=='s' else 5*428/3-144)*p*pi/30*rate/FPS
                assert hypot(a[0]-b[0],a[1]-b[1])<limit+1e-6
    # Randomized reversals including very short inter-tap spacing.
    taps=np.cumsum(np.random.default_rng(7).uniform(.04,.9,1000)).tolist()
    for i,t in enumerate(taps):
        for k in (0,1):
            assert abs(progress(t,taps,k)-progress(t,taps[:i],k))<1e-9
    print("Six AOD states, 1200 seam steps, 1000 rapid/reverse taps verified")
def run():
    verify()
    dest=ROOT.parent/'docs/Exactograph-Smooth-0.11.1.mp4'
    dest.parent.mkdir(exist_ok=True,parents=True)
    low=[99999,99999]
    last=None
    with Pool(4) as pool,subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','480x480','-r','60','-i','-','-an','-c:v','libx264','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)],stdin=subprocess.PIPE) as enc:
        for i,(raw,s,m,digest) in enumerate(pool.imap(sweep,range(FPS*13),chunksize=2)):
            low=[min(low[0],s),min(low[1],m)]
            if 1.2<i/FPS<4.3:assert digest!=last,('stationary open bands',i)
            last=digest
            enc.stdin.write(raw)
        enc.stdin.close()
        assert enc.wait()==0
    print('780 sampled frames with both colors, minimum colored pixels',low)
if __name__=='__main__':run()
