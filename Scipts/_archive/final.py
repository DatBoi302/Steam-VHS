import sys, os, shutil, random
sys.path.insert(0,'/home/claude')
import numpy as np
import vhs2 as v
from PIL import Image
OUT='/mnt/user-data/outputs/vhs-overlay-v2/'
for d in ('', 'flat/', 'flat-HD/'): os.makedirs(OUT+d, exist_ok=True)
A=v.build_assets()

# 1) layered projects, one per fit mode
for fit in v.FITS:
    n=v.write_project(A, fit, OUT+f'VHS-Template_{fit}.sgeproj',
                      band_set=1)
    print(fit, n,'layers', os.path.getsize(OUT+f'VHS-Template_{fit}.sgeproj')//1024,'KB')

# 2) flat overlays (spine + crease + grime + wear; no title text)
def screen_alpha(im):
    r,g,b,a=[np.asarray(c,np.float32)/255 for c in im.split()]
    return v.rgba(np.array([240,236,226]), np.maximum(np.maximum(r,g),b)*a)
for n,*_ in v.SPINES:
    f=v.blank()
    for k in (f'spine_{n}','crease','grime_n','edge_m','scr_a','chips','sheenA','grain'):
        f.alpha_composite(A[k])
    f.alpha_composite(screen_alpha(A['wear_b']))
    f.save(OUT+f'flat-HD/VHS-overlay_{n}_1200x1800.png', optimize=True)
    v.down(f).save(OUT+f'flat/VHS-overlay_{n}_600x900.png', optimize=True)

# 3) previews with the user's own ZERO Sievert capsule
art=Image.open('/tmp/test_art.png')
def sheet(items, cols, name, scale=2):
    tiles=[v.down(v.render(A, v.layer_specs(f,**kw), f, art=art, titles='ZERO SIEVERT', tape_text='ZERO SIEVERT  1987')) for f,kw in items]
    rows=(len(tiles)+cols-1)//cols
    s=Image.new('RGB',(610*cols,910*rows),(28,28,28))
    for i,t in enumerate(tiles): s.paste(t,((i%cols)*610,(i//cols)*910))
    s.resize((s.width//scale,s.height//scale),Image.LANCZOS).save(OUT+name)
sheet([('1-Full',dict(spine_idx=i)) for i in range(7)],4,'preview-spines.png')
sheet([('1-Full',dict()),('2-ThreeQuarter-Bottom',dict(band_set=1)),('3-ThreeQuarter-Top',dict(band_set=2)),('4-Letterbox-NoCrop',dict(band_set=3,spine_idx=3))],4,'preview-fit-modes.png')
R=random.Random(19); combos=[]
for i in range(8):
    fit=R.choice(list(v.FITS)); combos.append((fit,dict(spine_idx=R.randrange(7),band_set=R.randint(1,3),
        labels=tuple(R.sample(range(len(v.LABELS)),R.randint(0,3))),extras=tuple(R.sample(['corners','water','dust','fold','residue','scan'],R.randint(0,2))),
        edge=R.choice('lmh'),scr=R.choice('ab'),grime_k=R.choice('nh'),sheen_k=R.choice('AB'))))
sheet(combos,4,'preview-random-combos.png')
shutil.copy('/home/claude/vhs2.py',OUT+'vhs2.py'); shutil.copy('/home/claude/final.py',OUT+'final.py')
print('done')
