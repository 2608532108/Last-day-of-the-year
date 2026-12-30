"""Check final packages. Preview evaluates the geometry in the signed WFF payload offline."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from functools import lru_cache
from math import pi,cos,sin,hypot,radians
from struct import unpack_from
import os,subprocess,sys,re
from multiprocessing import Pool
from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parent
PACK=ROOT.parent/'packages'
BT=Path(os.environ.get('BUILD_TOOLS',Path(os.environ.get('DIAL_SDK','/tmp/sdk'))/'android-16'))
HOST='io.github.u2608532108.smoothdial'
MAIN=PACK/'Exactograph-Smooth-0.11.1.apk'
DIRECT=PACK/'Exactograph-Smooth-Direct-0.11.1.apk'
INNER=ROOT/'build/assets/default_watchface.apk'
outer=ZipFile(MAIN)
direct=ZipFile(DIRECT)
inner=ZipFile(BytesIO(outer.read('assets/default_watchface.apk')))
xml=inner.read('res/raw/watchface.xml')
scene=ET.fromstring(xml).find('Scene')
sprites={Path(f).stem:Image.open(BytesIO(inner.read(f))).convert("RGBA") for f in inner.namelist() if f.endswith(".png")}

def classes(z):
    d=z.read('classes.dex')
    def one(off):return unpack_from('<I',d,off)[0]
    def string(at):
        while d[at]&128:at+=1
        return d[at+1:d.index(b'\0',at+1)].decode('utf-8','replace')
    strings=[string(one(one(60)+i*4)) for i in range(one(56))]
    types=[strings[one(one(68)+i*4)] for i in range(one(64))]
    defined={types[one(one(100)+i*32)] for i in range(one(96))}
    needed={t.lstrip('[') for t in types if t.lstrip('[').startswith(('Landroid/support/','Landroidx/','Lio/github/'))}
    return defined,needed-defined

# Model the signed panel expressions. Fail on any unexpected formula.
def group(name):return scene.find(f".//Group[@name='{name}']")
def expr(node,key):return node.find(f"Transform[@target='{key}']").get('value')
def variant(node):return node.find("Variant[@mode='AMBIENT'][@target='alpha']").get('value')
STAMP='[COMPLICATION.RANGED_VALUE_MAX]'
VALUE='[COMPLICATION.RANGED_VALUE_VALUE]'
DONE='([COMPLICATION.RANGED_VALUE_MAX] >= 10000 && ((((([DAY_OF_WEEK]-1)*86400+[SECONDS_IN_DAY])*10+floor([MILLISECOND]/100))+6058002-([COMPLICATION.RANGED_VALUE_MAX]%7000000))%6048000) >= 12)'
READY={'m':DONE,'s':f'((({STAMP} >= 7000000) && {VALUE} == 2) || {DONE})'}
STILL={'m':f'((({STAMP} >= 7000000) && {VALUE} == 1) || {DONE})','s':READY['s']}
def settled(tick,stamp,mode,k):
    return (k=='s' and mode==2 and stamp>=7000000) or (stamp>=10000 and (tick+2-(stamp%7000000-10000))%6048000>=12)

def condition(name):
    branch=scene.find(f".//Expression[@name='{name}']")
    assert branch is not None
    return branch.text

@lru_cache(None)
def plane_info(k,night):
    panel=group(k+(' night' if night else ' glide'))
    t=('[SECOND_MILLISECOND]' if k=='s' else '([MINUTE]+[SECOND_MILLISECOND]/60.0)')
    b=int(panel.get('width'))/2
    d=818 if k=='s' else 5*428/3-144
    idx=0 if k=='s' else 1
    for axis,sign,func in [('x','-','sin'),('y','+','cos')]:
        expected=f'{240-int(b)}{sign}{d:.9f}*{func}({t}*0.10471975512)'
        assert expr(panel,axis)==expected
    if night:assert expr(panel,'alpha')==f'{VALUE} > {idx} ? 255 : 0'
    else:
        assert condition(k+'_open')==f'{VALUE} > {idx} && {READY[k]}'
        assert group(k+' steady').find("Condition/Compare/Group") is panel
    parent=group('minute AOD' if night else k+' steady')
    rest=next(p for p in parent.findall('PartImage') if p.find('Image').get('resource')==('dual_rest' if k=='s' else ('m_rest' if night else 'm_mid')))
    if k=='m':
        assert expr(rest,'alpha')=='[COMPLICATION.RANGED_VALUE_VALUE] > 0 && [COMPLICATION.RANGED_VALUE_VALUE] < 2 ? 255 : 0'
    else:assert expr(rest,'alpha')==f'[COMPLICATION.RANGED_VALUE_VALUE] > {idx} ? 0 : 255'
    pieces=[]
    for j,p in enumerate(panel.findall('Group')):
        name=p.get('name')
        assert name==f'{k}_strip{j}'
        sheet=Image.new('RGBA',(int(p.get('width')),int(p.get('height'))))
        for el in p.findall('PartImage'):
            tile=sprites[el.find('Image').get('resource')]
            assert tile.size==(int(el.get('width')),int(el.get('height')))
            sheet.alpha_composite(tile,(int(el.get('x')),int(el.get('y'))))
        if name in sprites:assert sheet.tobytes()==sprites[name].tobytes()
        sprites[name]=sheet
        if night:assert not p.findall('Transform')
        else:
            clock='[SECOND]' if k=='s' else '[MINUTE]'
            lead,span=(3,10) if k=='s' else (4,12)
            assert expr(p,'alpha')==f'(({clock}+{60+lead-j*5})%60) < {span} ? 255 : 0'
        pieces.append((name,int(p.get('x')),int(p.get('y'))))
    assert len(pieces)==12
    return b,d,pieces

def plane_draw(canvas,k,value,night=False,full=False):
    b,d,pieces=plane_info(k,night)
    x=round(240-b-d*sin(value*0.10471975512))
    y=round(240-b+d*cos(value*0.10471975512))
    for j,(name,u,v) in enumerate(pieces):
        lead,span=(3,10) if k=='s' else (4,12)
        if not (night or full) and (int(value)+lead-j*5)%60>=span:continue
        im=sprites[name]
        if x+u<480 and y+v<480 and x+u+im.width>0 and y+v+im.height>0:
            canvas.alpha_composite(im,(x+u,y+v))

def compare_baseline():
    def signature(e):
        return (e.tag,sorted(e.attrib.items()),[signature(c) for c in e])
    with ZipFile(PACK/'Exactograph-Smooth-Direct-0.10.5.apk') as ref:
        old=ET.fromstring(ref.read('res/raw/watchface.xml'))
        new=ET.fromstring(xml)
        for k in 'sm':
            before=old.find(f".//Group[@name='{k} orbit']")
            after=group(k+" orbit")
            assert before.attrib==after.attrib
            assert len(before.findall('.//Animation'))==123
            assert len(after.findall('.//Animation'))==75
            for a in after.iter('Animation'):
                assert signature(a)==signature(before.find('.//Animation'))
            for axis in ['x','y']:
                for progress,mid in [(0,0),(0,1),(1,0)]:
                    for oldpart,newpart in zip(before.findall('PartImage'),orbit(k).findall('PartImage'),strict=True):
                        assert oldpart.get('name')==newpart.get('name')
                        assert abs(val(oldpart,axis,progress,mid=mid)-val(newpart,axis,progress,mid=mid))<1e-5
            assert signature(before.find("Transform[@target='y']"))==signature(after.find("Transform[@target='y']"))
            for suffix in ('fine','numbers'):
                path=f"Group[@name='{k} {suffix}']/PartImage"
                x,y=before.find(path.split('/')[0]),after.find(path.split('/')[0])
                assert x.attrib==y.attrib and list(map(signature,x.findall('Transform')))==list(map(signature,y.findall('Transform')))
                def plate(node,old):
                    im=Image.new('RGBA',(int(node.get('width')),int(node.get('height'))))
                    for part in node.findall('.//PartImage'):
                        key=part.find('Image').get('resource')
                        tile=Image.open(BytesIO(ref.read(next(n for n in ref.namelist() if n.endswith('/'+key+'.png'))))).convert('RGBA') if old else sprites[key]
                        assert tile.size==(int(part.get('width')),int(part.get('height')))
                        im.alpha_composite(tile,(int(part.get('x')),int(part.get('y'))))
                    return im.tobytes()
                # Color and antialiasing intentionally differ. Match all
                # features against the original with a two-pixel tolerance.
                from PIL import ImageChops,ImageFilter
                size=(int(x.get('width')),int(x.get('height')))
                a,b=[Image.frombytes('RGBA',size,buf).getchannel('A') for buf in (plate(x,True),plate(y,False))]
                for u,v in [(a,b),(b,a)]:
                    missing=ImageChops.subtract(u.point(lambda n:255 if n>70 else 0),v.point(lambda n:255 if n>15 else 0).filter(ImageFilter.MaxFilter(5)))
                    assert not missing.getbbox(),(k,suffix,missing.getbbox())
        for name in ['both resting rings']:
            assert group(name).attrib==old.find(f".//Group[@name='{name}']").attrib
        assert signature(scene.find("ComplicationSlot[@slotId='4']"))==signature(old.find(".//ComplicationSlot[@slotId='4']"))
        assert signature(scene.find("ComplicationSlot/BoundingArc"))==signature(old.find(".//ComplicationSlot/BoundingArc"))
        assert signature(old.find('UserConfigurations'))==signature(new.find('UserConfigurations'))
        assert len(motions)==150
        names={p for p in ref.namelist() if p.endswith(('/shade.png','/hub.png'))}
        assert len(names)==2
        for p in names:assert inner.read(p)==ref.read(p)
        for p in inner.namelist():
            if p.endswith('.png'):assert inner.read(p)==direct.read(p)
        print('0.10.5 endpoint coordinates and curves preserved,',len(names),'unchanged images. Native animations 246 ->',len(motions))

def package_test():
    def cmd(*args):
        return subprocess.check_output([BT/args[0],*args[1:]],text=True)
    assert all(z.testzip() is None for z in (outer,inner,direct))
    for z,name in [(outer,'classes.dex'),(outer,'assets/default_watchface.apk'),(inner,'res/raw/watchface.xml'),(direct,'res/raw/watchface.xml')]:
        assert z.getinfo(name).compress_type==0,name
    assert outer.read('assets/default_watchface.apk')==INNER.read_bytes()
    assert xml==direct.read('res/raw/watchface.xml')==(ROOT/'build/face/res/raw/watchface.xml').read_bytes()
    assert all(not any(n.endswith('.dex') for n in z.namelist()) for z in (inner,direct))
    defs,missing=classes(outer)
    print('Undefined Wear support types:',sorted(missing))
    assert not missing
    for key in ['HubProvider','DialProvider','DialProvider$Tap','ModePump','WearUpdate','Main','Push']:
        assert 'L'+HOST.replace('.','/')+'/'+key+';' in defs
    assert all('Landroid/support/wearable/internal/aidl/'+s+';' in defs for s in ('BaseStub','BaseProxy','Codecs','TransactionInterceptor'))
    old=PACK/'Exactograph-Geometry-0.3.0.apk'
    if old.exists():
        absent=classes(ZipFile(old))[1]
        print('0.3.0 negative control:',sorted(absent))
        assert 'Landroid/support/wearable/internal/aidl/BaseStub;' in absent
    certs=set()
    for apk,suffix in [(MAIN,''),(INNER,'.watchfacepush.dial'),(DIRECT,'.direct')]:
        badging=cmd('aapt2','dump','badging',apk)
        assert f"name='{HOST+suffix}' versionCode='21'" in badging
        assert "minSdkVersion:'36'" in badging
        if suffix:
            assert "name='com.google.wear.watchface.format.version' value='4'" in badging
        else:
            assert "launchable-activity: name='"+HOST+".Main'" in badging
        cmd('zipalign','-c','4',apk)
        certs.add(re.search('certificate SHA-256 digest: (.+)',cmd('apksigner','verify','--print-certs',apk)).group(1))
    assert len(certs)==1
    assert all('LiveDial' not in n and 'NativeClock' not in n for n in defs)
    for package in [INNER,DIRECT]:
        info=cmd('aapt2','dump','xmltree','--file','res/xml/watch_face_info.xml',package)
        assert 'value=true' in info.split('E: Editable')[1]
    compare_baseline()
    manifest=cmd('aapt2','dump','xmltree','--file','AndroidManifest.xml',MAIN)
    for requirement in (HOST+'.watchfacepush.dial,'+HOST+'.direct','.DialProvider$Tap','"'+'.DialProvider"','ACTION_COMPLICATION_UPDATE_REQUEST','BIND_COMPLICATION_PROVIDER','DEFAULT_WATCHFACE_VALIDATION_TOKEN'):
        assert requirement in manifest,requirement
    token=re.search(r'generated token:\s*(\S+)',(ROOT/'build/token.log').read_text()).group(1)
    assert token in cmd('aapt2','dump','resources',MAIN)
    assert all(a.get('resource') in sprites for a in scene.findall('.//*[@resource]'))
    assert len(scene.findall('.//ComplicationSlot'))==2
    slot=scene.find("ComplicationSlot[@slotId='5']")
    assert slot.find('DefaultProviderPolicy').get('primaryProvider')==HOST+'/'+HOST+'.DialProvider'
    assert slot.find('BoundingArc') is not None
    assert slot.get("isCustomizable")=="FALSE"
    assert all(not scene.findall('.//'+t) for t in ['AnimatedImages','Images','Reference','PartAnimatedImage'])
    assert b'[REFERENCE.' not in xml and b'renderMode="MASK"' not in xml
    assert slot.get('tintColor') is None
    assert not scene.findall('.//Launch') and '.Cycle' not in manifest
    assert sprites['hub'].size==(24,24)
    assert '.HubProvider' in manifest and scene[0] is slot
    button=scene.find("ComplicationSlot[@slotId='4']")
    assert button.find('DefaultProviderPolicy').get('primaryProvider')==HOST+'/'+HOST+'.HubProvider'
    assert button.get('isCustomizable')=='FALSE'
    for part in button.findall('Complication/PartImage'):
        assert part.find('Image').get('resource')=='hub'
        assert int(button.get('x'))+int(part.get('x'))==int(button.get('y'))+int(part.get('y'))==228
    hand=scene.find('AnalogClock/SecondHand')
    assert variant(hand)=='0' and hand.find('Sweep').get('frequency')=='SYNC_TO_DEVICE'
    assert hand.get('resource')=='second_hand' and len(scene.findall('.//SecondHand'))==1
    assert variant(group('awake'))=='0' and variant(group('minute AOD'))=='255'
    assert len(scene.findall('.//Condition'))==4
    for k in 'sm':
        assert expr(group(k+' track'),'alpha')==READY[k]+' ? 0 : 255'
        assert expr(group(k+' steady'),'alpha')==READY[k]+' ? 255 : 0'
        assert group(k+' steady').get('alpha')=='0'
    for kind in ('fine','numbers'):
        assert condition('show_'+kind)==f'{STAMP} < 7000000 || {VALUE} != 1'
        assert group('m '+kind).find('Condition/Compare/PartImage') is not None
    assert {el.get('id') for el in scene.findall('ListConfiguration/ListOption')}=={'close','keep'}
    print('Signatures, token, protocol dependencies, bindable provider and no Activity launch passed')

motions=scene.findall('.//Animation')
duration=float(motions[0].get('duration'))
@lru_cache(None)
def fraction(u):
    if u<=0 or u>=1:return max(0,min(1,u))
    a,b,c,d=map(float,motions[0].get('controls').split())
    def bez(t,a,b):return 3*(1-t)**2*t*a+3*(1-t)*t*t*b+t**3
    lo,hi=0,1
    for _ in range(32):
        mid=(lo+hi)/2
        if bez(mid,a,c)<u:lo=mid
        else:hi=mid
    return bez(mid,b,d)

def progress(t,events,ring):
    prior=target=stamp=0
    def value(when):
        return prior+(target-prior)*fraction((when-stamp)/duration)
    for i,when in enumerate(events):
        if when>t:break
        new=int((i+1)%3>ring)
        if target!=new:
            prior=value(when)
            target,stamp=new,when
    return value(t)

@lru_cache(None)
def ends(node,attr,default):
    tr=node.find(f"Transform[@target='{attr}']")
    if tr is None:
        v=float(node.get(attr,default))
        return v,0,0
    left,targets=tr.get('value').split(' ? ',1)
    assert left.startswith('[COMPLICATION.RANGED_VALUE_VALUE] > ')
    end,rest=targets.split(' : ',1)
    if rest.startswith('('):
        condition,choices=rest[1:-1].split(' ? ')
        assert condition=='[COMPLICATION.RANGED_VALUE_VALUE] > 0'
        middle,start=map(float,choices.split(' : '))
    else:middle=start=float(rest)
    assert tr.find('Animation') is not None
    return start,float(end)-start,middle-start
def val(node,attr,p,default=0,mid=0):
    start,change,delta=ends(node,attr,default)
    return start+p*change+mid*delta

def mid_weight(t,events):
    # The minute primary marks visit three distinct targets. Treat a tap
    # during a morph as a new curve starting at its current coordinates.
    prior=target=stamp=0
    def value(now):return prior+(target-prior)*fraction((now-stamp)/duration)
    for i,when in enumerate(events):
        if when>t:break
        prior=value(when)
        target=int(i%3==0)
        stamp=when
    return value(t)

# Flatten the actual local axes in the signed WFF into screen coordinates.
# All child translations share the same scalar easing, so rigid rotation
# commutes with interpolation, including interruption by a subsequent tap.
from radial import flatten
@lru_cache(None)
def orbit(k):
    return flatten(group(k+' orbit'),k,sprites,ends,PACK)

def center(k,p,a):
    group=orbit(k)
    b=float(group.get('width'))/2
    shift=val(group,'y',p)+b-240
    return 240-shift*sin(a)-b,240+shift*cos(a)-b

def at_center(k,p,a):
    x,y=center(k,p,a)
    b=float(orbit(k).get('width'))/2
    return x+b,y+b

def polar_comparison():
    """Compare tick tip positions with the adjusted closed radii and original open polar model.
    Sample all marks at arbitrary hand positions, including the 59/0 seam.
    This check uses the geometry in the signed WFF file, not the generator.
    """
    worst=count=0
    scale=480/360
    for k,r0,r1,read in [('s',171,750,136.5),('m',114.75,535,108)]:
        for tick,mark in enumerate(orbit(k).findall('PartImage')):
            theta=tick*pi/30
            u,v=sin(theta),-cos(theta)
            inset=11 if tick%5 else 0
            for step in range(21):
                p=step/20
                radius=r0+(r1-r0)*p
                dx=val(mark,'x',p)+int(mark.get('width'))/2+inset*u
                dy=val(mark,'y',p)+int(mark.get('height'))/2+inset*v
                for time in [0,.0001,1.7,8.9,15,29.2,30,42.5,45,55,59,59.9999,60]:
                    phi=time*pi/30
                    off=(read-r1)*p
                    x0=scale*(180+off*sin(phi)+u*radius)
                    y0=scale*(180-off*cos(phi)+v*radius)
                    x,y=center(k,p,phi)
                    worst=max(worst,hypot(x+dx-x0,y+dy-y0))
                    count+=1
    assert worst<.00001
    print('Adjusted polar model:',count,'tick tips, maximum coordinate error',worst)

def geometry_test():
    assert duration==0.7 and all(m.attrib==motions[0].attrib for m in motions)
    assert motions[0].get('fps')=='60'
    slot=scene.find("ComplicationSlot[@slotId='5']")
    live=slot.find("Complication[@type='RANGED_VALUE']")
    empty=slot.find("Complication[@type='EMPTY']")
    assert {v.get('resource') for v in empty.findall('PartImage/Image')}=={'dual_rest'}
    assert not empty.findall('.//Transform')
    count=0
    for k,r,pin,index in [('s',228,182,0),('m',153,144,1)]:
        track=live.find(f".//Group[@name='{k} track']")
        hand='[SECOND_MILLISECOND]' if not index else '([MINUTE]+[SECOND_MILLISECOND]/60.0)'
        assert expr(track,'angle')==STILL[k]+' ? 0 : 6*'+hand
        assert orbit(k).find('Transform').get('value')==STILL[k]+' ? 0 : -6*'+hand
        assert track.find('Group') is scene.find(f".//Group[@name='{k} orbit']")
        assert int(orbit(k).get('x'))+int(orbit(k).get('width'))//2==240
        for node in [track,orbit(k)]:
            assert node.get('alpha','255')=='255'
            if node is orbit(k):assert node.find("Transform[@target='alpha']") is None
        for tr in orbit(k).iter('Transform'):
            if tr.get('target')!='angle':
                assert tr.get('value').startswith(f'[COMPLICATION.RANGED_VALUE_VALUE] > {index} ? ')
        ticks=orbit(k).findall('PartImage')
        assert len(ticks)==60
        for n,mark in enumerate(ticks):
            major=n%5==0
            a=radians(6*n)
            assert mark.get('name')==k+'Mark'+str(n)
            assert mark.find('Image').get('resource')==(k+'_index'+str(n) if major else k+'_short')
            assert mark.get('alpha','255')=='255' and mark.find("Transform[@target='alpha']") is None
            assert int(mark.get('angle'))==(0 if major else 6*n)
            dx=int(orbit(k).get('x'))+int(mark.get('x'))+int(mark.get('width'))/2-240
            dy=int(orbit(k).get('y'))+int(mark.get('y'))+int(mark.get('height'))/2-240
            # Static defaults must draw both complete rings even before evaluating a formula.
            assert abs(hypot(dx,dy)-r+(0 if major else 11))<.72
            for i in range(101):
                p=i/100
                cx,cy=center(k,p,a)
                x=cx+val(mark,'x',p)+int(mark.get('width'))/2-240
                y=cy+val(mark,'y',p)+int(mark.get('height'))/2-240
                dist=r+(pin-r)*p-(0 if major else 11)
                assert hypot(x-dist*sin(a),y+dist*cos(a))<.00001
                count+=1
        for mode in range(3):
            p=int(mode>index)
            radius=(1000 if k=='s' else 2140/3) if p else (428/3 if mode==1 and k=='m' else r)
            for sample in range(3600):
                angle=sample*pi/1800
                x,y=at_center(k,p,angle)
                x+=radius*sin(angle)
                y-=radius*cos(angle)
                expected=pin if p else radius
                assert hypot(x-240-expected*sin(angle),y-240+expected*cos(angle))<.0001
        for group in orbit(k).findall('Group'):
            assert len(group.findall('.//PartImage'))>=12
            assert val(group,'scaleX',1)==val(group,'scaleY',1)==1
            assert val(group,'alpha',0)==0 and val(group,'alpha',1)==255
        for key,im in sprites.items():
            if key.startswith(k+'_'):
                assert im.getbbox() and im.getchannel('A').getextrema()[0]==0
    rapid=[.5,.68,.79,1.04,1.33,2.24]
    for t in rapid:
        for n in (0,1):
            assert abs(progress(t-1e-7,rapid,n)-progress(t+1e-7,rapid,n))<.00001
    print(count,'aligned coordinates, 21600 tangent samples, 120 main marks,',len(motions),'native animations')

@lru_cache(1024)
def patch(key,angle,w,h):
    im=sprites[key]
    if (w,h)!=im.size:im=im.resize((w,h),3)
    return im.rotate(-angle,expand=True,resample=3) if angle else im

mask=Image.new("L",(480,480))
ImageDraw.Draw(mask).ellipse((0,0,479,479),fill=255)

def render(s,m,sp,mp,night=None,empty=False,raw=False,scales_only=False,steady=False,mid=None):
    if mid is None:mid=max(0,sp-mp)
    canvas=Image.new("RGBA",(480,480),'black')
    def draw(key,x,y,angle=0,alpha=255,scale=1):
        im=sprites[key]
        if alpha<=0 or hypot(x-240,y-240)>242+scale*hypot(*im.size)/2:return
        im=patch(key,angle,max(1,round(im.width*scale)),max(1,round(im.height*scale)))
        if alpha<255:
            im=im.copy()
            im.putalpha(im.getchannel('A').point(lambda v:v*alpha/255))
        canvas.alpha_composite(im,(round(x-im.width/2),round(y-im.height/2)))
    for k,a,p in [('m',m*pi/30,mp),('s',s*pi/30,sp)]:
        light=steady[k] if isinstance(steady,dict) else steady
        if night=='keep' and k=='s' and sp and not empty:continue
        if empty or night=='close' or ((light or night) and p==0):
            if empty or night=='close' or sp==0:
                if k=='m':continue
                key='dual_rest'
            else:key='m_rest' if night else 'm_mid'
            draw(key,240,240)
            continue
        if night or light:
            assert p==1
            plane_draw(canvas,k,s if k=='s' else m,bool(night))
            continue
        cx,cy=(int(orbit(k).get('x')),int(orbit(k).get('y'))) if raw else center(k,p,a)
        for idx,el in enumerate(orbit(k).findall('PartImage')):
            x=float(el.get('x')) if raw else val(el,'x',p,mid=mid)
            y=float(el.get('y')) if raw else val(el,'y',p,mid=mid)
            draw(el.find('Image').get('resource'),cx+x+int(el.get('width'))/2,cy+y+int(el.get('height'))/2,float(el.get('angle')))
        if raw or p<=0:continue
        for group in orbit(k).findall('Group'):
            b=float(group.get('width'))/2
            scale=val(group,'scaleX',p,mid=mid)
            for idx,el in enumerate(group.findall('.//PartImage')):
                x=int(el.get('x'))+int(el.get('width'))/2-b
                y=int(el.get('y'))+int(el.get('height'))/2-b
                draw(el.find('Image').get('resource'),cx+b+x*scale,cy+b+y*scale,0,round(val(group,'alpha',p)),scale)
    if scales_only:return Image.composite(canvas,Image.new('RGBA',(480,480),'black'),mask).convert('RGB')
    for key,a in [('hours',0),('hour_hand',300+m/2),('minute_hand',6*m),('second_hand',6*s),('hub',0)]:
        if not night or key!='second_hand':draw(key,240,240,a)
    if night:canvas.alpha_composite(Image.new('RGBA',canvas.size,(0,0,0,148)))
    return Image.composite(canvas,Image.new('RGBA',(480,480),'black'),mask).convert('RGB')

def visibility_test():
    # Verify pixels across every second in a minute. Hands, hour track and
    # background do not count as a mint or purple scale.
    import numpy as np
    minimum=[1000000,1000000]
    def visible(im):
        r,g,b=np.asarray(im,dtype=np.int16).transpose(2,0,1)
        mint=((g-r>35)&(g-b>6)&(b>70)).sum()
        violet=((b-r>50)&(r-g>5)&(r>50)&(b>135)).sum()
        assert mint>100 and violet>100,(mint,violet)
        minimum[0]=min(minimum[0],int(mint))
        minimum[1]=min(minimum[1],int(violet))
    for sec in range(60):
        s=sec+.37
        m=(sec*7)%60+s/60
        for mode in (0,1,2):
            visible(render(s,m,int(mode>0),int(mode>1),scales_only=True))
    for states in (dict(empty=True),dict(raw=True)):
        visible(render(30,15,0,0,scales_only=True,**states))
    print('182 active layouts including missing data and no transforms, minimum mint/violet pixels',minimum)

def frame(i):
    t=i/60
    sec=(56.4+t)%60
    minute=43+int((56.4+t)//60)+sec/60
    events=[.45,2.4,4.3,6.1,6.48,7.3]
    return render(sec,minute,progress(t,events,0),progress(t,events,1),mid=mid_weight(t,events)).tobytes()

if __name__=='__main__':
    package_test()
    geometry_test()
    polar_comparison()
    visibility_test()
    if '--video' in sys.argv:
        dest=ROOT.parent/'docs/Exactograph-Smooth-0.11.1.mp4'
        dest.parent.mkdir(exist_ok=True)
        with Pool(4) as pool:
            proc=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','480x480','-r','60','-i','-','-an','-c:v','libx264','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)],stdin=subprocess.PIPE)
            for raw in pool.imap(frame,range(540),chunksize=3):proc.stdin.write(raw)
            proc.stdin.close()
            assert proc.wait()==0
