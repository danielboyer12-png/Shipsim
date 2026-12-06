# Chart map tiles at the full world_1m resolution (60 px per degree), 20 x 20 degree tiles.
import struct,sys,os,numpy as np,zstandard
sys.path.insert(0,'/tmp/claude-0/scripts'); from enc import dequant3, unmed
from PIL import Image, ImageFilter
P='/mnt/project-files/ship-sim/world-data/world_1m.swld'; OUT=sys.argv[1]; os.makedirs(OUT,exist_ok=True)
f=open(P,'rb'); m,v,ts,cpd,ntx,nty,w,n=struct.unpack('<4sIIIIIdd',f.read(40))
idx=np.frombuffer(f.read(ntx*nty*12),'<i4').reshape(nty,ntx,3)
D=zstandard.ZstdDecompressor()
def src(tx,ty):
    o,l,mc=idx[ty,tx]
    if not l: return np.full((ts,ts),-4000.0), np.full((ts,ts),2,np.uint8)
    f.seek(o); raw=D.decompress(f.read(l),max_output_size=ts*ts*5); N=ts*ts
    u=np.frombuffer(raw[:N],np.uint8).astype(np.int64)|(np.frombuffer(raw[N:2*N],np.uint8).astype(np.int64)<<8)
    return dequant3(unmed(((u>>1)^-(u&1)).reshape(ts,ts))), np.frombuffer(raw[2*N:3*N],np.uint8).reshape(ts,ts)
TD=20; k=TD*cpd//ts   # source tiles per output tile side
def style(H,C,pad):
    sea=C>=2
    from scipy.ndimage import gaussian_filter
    gy,gx=np.gradient(gaussian_filter(H,3.0)); sh=np.clip(1.0+(gx-gy)/80.0,0.82,1.18)[...,None]
    d=np.clip(-H,0,6000); t=np.clip(np.log1p(d)/np.log1p(6000),0,1)[...,None]
    shallow=np.array([0.20,0.52,0.60]); mid=np.array([0.07,0.25,0.38]); deep=np.array([0.03,0.09,0.17])
    seac=np.where(t<0.55, shallow+(mid-shallow)*(t/0.55), mid+(deep-mid)*((t-0.55)/0.45))
    seac=seac*np.clip(1.0+(gx-gy)/200.0,0.85,1.15)[...,None]
    hl=np.clip(H/3000.0,0,1)[...,None]
    land=(np.array([0.17,0.20,0.22])+np.array([0.10,0.10,0.09])*hl)*sh
    img=np.where(sea[...,None],seac,land)
    m=Image.fromarray((sea*255).astype(np.uint8))
    edge=(np.array(m.filter(ImageFilter.MaxFilter(3)))>0)&~sea
    rv=Image.fromarray(((C==2)*255).astype(np.uint8))   # outline the sea and lakes, not rivers
    rv2=Image.fromarray(((C==3)*255).astype(np.uint8))
    edge&=(np.array(rv.filter(ImageFilter.MaxFilter(3)))>0)|(np.array(rv2.filter(ImageFilter.MaxFilter(3)))>0)
    img=np.where(edge[...,None],np.array([0.55,0.80,0.86]),img)
    img=img[pad:-pad,pad:-pad]
    return Image.fromarray((np.clip(img,0,1)*255).astype(np.uint8))
for oy in range(180//TD):
    for ox in range(360//TD):
        # one source tile of padding round each output tile so shading and coastlines match at seams
        H=np.zeros(((k+2)*ts,(k+2)*ts)); C=np.zeros_like(H,dtype=np.uint8)
        for j in range(k+2):
            for i in range(k+2):
                ty=oy*k+j-1; tx=(ox*k+i-1)%ntx
                if 0<=ty<nty: h,c=src(tx,ty)
                else: h,c=np.full((ts,ts),-4000.0),np.full((ts,ts),2,np.uint8)
                H[j*ts:(j+1)*ts,i*ts:(i+1)*ts]=h; C[j*ts:(j+1)*ts,i*ts:(i+1)*ts]=c
        style(H,C,ts).save(f'{OUT}/{ox}_{oy}.webp',quality=82,method=4)
    print(oy,flush=True)
