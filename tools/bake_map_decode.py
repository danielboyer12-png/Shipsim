import struct,sys,numpy as np,zstandard
sys.path.insert(0,'/tmp/claude-0/scripts'); from enc import dequant3, unmed
from PIL import Image, ImageFilter
P='/mnt/project-files/ship-sim/world-data/world_1m.swld'
f=open(P,'rb'); m,v,ts,cpd,ntx,nty,w,n=struct.unpack('<4sIIIIIdd',f.read(40))
idx=np.frombuffer(f.read(ntx*nty*12),'<i4').reshape(nty,ntx,3)
S=5; t2=ts//S
H=np.zeros((nty*t2,ntx*t2),np.float32); C=np.full((nty*t2,ntx*t2),2,np.uint8)
d=zstandard.ZstdDecompressor()
for ty in range(nty):
  for tx in range(ntx):
    o,l,mc=idx[ty,tx]
    if not l: H[ty*t2:(ty+1)*t2,tx*t2:(tx+1)*t2]=-4000; continue
    f.seek(o); raw=d.decompress(f.read(l),max_output_size=ts*ts*5); N=ts*ts
    u=np.frombuffer(raw[:N],np.uint8).astype(np.int64)|(np.frombuffer(raw[N:2*N],np.uint8).astype(np.int64)<<8)
    h=dequant3(unmed(((u>>1)^-(u&1)).reshape(ts,ts))); c=np.frombuffer(raw[2*N:3*N],np.uint8).reshape(ts,ts)
    H[ty*t2:(ty+1)*t2,tx*t2:(tx+1)*t2]=h.reshape(t2,S,t2,S).mean(axis=(1,3))
    sea=(c>=2).reshape(t2,S,t2,S).mean(axis=(1,3))
    C[ty*t2:(ty+1)*t2,tx*t2:(tx+1)*t2]=np.where(sea>=0.5,2,1)
print(H.shape)
np.save('/tmp/claude-0/mapbake/H.npy',H); np.save('/tmp/claude-0/mapbake/C.npy',C)
