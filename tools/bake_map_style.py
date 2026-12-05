import numpy as np
from PIL import Image, ImageFilter
H=np.load('/tmp/claude-0/mapbake/H.npy'); C=np.load('/tmp/claude-0/mapbake/C.npy')
sea=C>=2
gy,gx=np.gradient(H); sh=np.clip(1.0+(gx-gy)/120.0,0.6,1.35)[...,None]
# sea: depth bands blended smoothly, deep navy to shelf teal
d=np.clip(-H,0,6000)
t=np.clip(np.log1p(d)/np.log1p(6000),0,1)[...,None]
shallow=np.array([0.20,0.52,0.60]); mid=np.array([0.07,0.25,0.38]); deep=np.array([0.03,0.09,0.17])
seac=np.where(t<0.55, shallow+(mid-shallow)*(t/0.55), mid+(deep-mid)*((t-0.55)/0.45))
seac=seac*np.clip(1.0+(gx-gy)/600.0,0.85,1.15)[...,None]
# land: dark slate with soft relief, higher ground slightly lighter
hl=np.clip(H/3000.0,0,1)[...,None]
land=(np.array([0.17,0.20,0.22])+np.array([0.10,0.10,0.09])*hl)*sh
img=np.where(sea[...,None],seac,land)
# thin light coastline
m=Image.fromarray((sea*255).astype(np.uint8))
edge=(np.array(m.filter(ImageFilter.MaxFilter(3)))>0)&(np.array(m.filter(ImageFilter.MinFilter(3)))==0)
img=np.where(edge[...,None]&~sea[...,None],np.array([0.55,0.80,0.86]),img)
out=Image.fromarray((np.clip(img,0,1)*255).astype(np.uint8))
out.save('/tmp/claude-0/mapbake/world_map.webp',quality=88,method=6)
out.resize((1080,540),Image.LANCZOS).save('/tmp/claude-0/mapbake/prev.png')
