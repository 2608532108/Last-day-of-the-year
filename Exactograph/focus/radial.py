"""Decode native radial transforms for independent offline checks."""
from copy import deepcopy
from io import BytesIO
from zipfile import ZipFile
from math import sin,cos,radians
from PIL import Image
from xml.etree import ElementTree as ET

def flatten(raw,k,sprites,ends,pack):
    result=deepcopy(raw)
    b=int(raw.get('width'))//2
    marks={}
    groups=[g for g in result.findall('Group') if ' axis ' in g.get('name')]
    assert len(groups)==24
    # Undo cropping in the comparison coordinate space. Validate every
    # retained texel and require all discarded locations to be transparent.
    area=0
    with ZipFile(pack/'Exactograph-Smooth-Direct-0.10.5.apk') as previous:
        oldorbit=ET.fromstring(previous.read('res/raw/watchface.xml')).find(f".//Group[@name='{k} orbit']")
        for el in result.findall('PartImage'):
            result.remove(el)
            n=int(el.get('name').split('Mark')[1])
            assert n%5==0
            key=el.find('Image').get('resource')
            src=sprites[key]
            w,h=src.size
            area+=w*h
            assert (int(el.get('width')),int(el.get('height')))==(w,h)
            ref=oldorbit.find(f"PartImage[@name='{k}Mark{n}']")
            dx,dy=[ends(el,ax,'0')[0]-ends(ref,ax,'0')[0] for ax in ['x','y']]
            x,y=round(dx),round(dy)
            assert abs(x-dx)+abs(y-dy)<.00001
            assert 0<=x<=104-w and 0<=y<=104-h
            pad=Image.new('RGBA',(104,104))
            pad.paste(src,(x,y))
            assert pad.getbbox()==tuple(a+v for a,v in zip(src.getbbox(),(x,y,x,y)))
            sprites[key]=pad
            el.set('width','104')
            el.set('height','104')
            for attr,offset in [('x',x),('y',y)]:
                a,d,m=ends(el,attr,'0')
                el.set(attr,str(int(el.get(attr))-offset))
                t=el.find(f"Transform[@target='{attr}']")
                if t is not None:t.set('value',formula(k,a-offset,d,m))
            marks[n]=el
    print(k,'primary numeral rectangle area',12*104*104,'->',area,flush=True)
    for g in groups:
        result.remove(g)
        angle=int(g.get('angle'))
        assert float(g.get('pivotX'))==float(g.get('pivotY'))==.5
        assert int(g.get('x'))+int(g.get('width'))/2==b
        assert int(g.get('y'))==0 and int(g.get('height'))==2*b
        assert len(g)==2
        for src in g:
            n=int(src.get('name').split('Mark')[1])
            reverse=n>=30
            assert angle+180*reverse==6*n and int(src.get('angle'))==0
            assert src.find('Image').get('resource')==k+('_reverse' if reverse else '_short')
            assert sprites[k+'_reverse'].tobytes()==sprites[k+'_short'].transpose(Image.Transpose.ROTATE_180).tobytes()
            assert int(src.get('x'))==3 and int(g.get('width'))==16
            assert int(src.get('width'))==10 and int(src.get('height'))==28
            assert len(src.findall('Transform'))==1
            a,d,m=ends(src,'y',0)
            assert min(a,a+d,a+m)>=0 and max(a,a+d,a+m)+28<=2*b
            item=deepcopy(src)
            item.find('Image').set('resource',k+'_short')
            item.set('angle',str(n*6))
            origin=item.find('Transform')
            item.remove(origin)
            for axis,factor,half in [('x',-sin(radians(angle)),5),('y',cos(radians(angle)),14)]:
                pos=b-half+(a+14-b)*factor
                item.set(axis,str(round(pos)))
                t=deepcopy(origin)
                t.set('target',axis)
                t.set('value',formula(k,pos,d*factor,m*factor))
                item.insert(0,t)
            marks[n]=item
    assert len(marks)==60
    for n in range(60):result.insert(n+2,marks[n])
    return result

def formula(k,a,d,m):
    value='[COMPLICATION.RANGED_VALUE_VALUE]'
    start=f'{a:.7f}' if k=='s' else f'({value} > 0 ? {a+m:.7f} : {a:.7f})'
    return f'{value} > {0 if k=="s" else 1} ? {a+d:.7f} : {start}'
