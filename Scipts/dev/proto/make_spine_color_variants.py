"""Create a review-only muted-ink candidate without changing source renders or code."""
import json, os
import cv2
import numpy as np
from PIL import Image

RUN='Review/live/logo-style-diagnosis'
events=json.load(open(os.path.join(RUN,'stages.json'),encoding='utf-8'))
items=[e for e in events if e['stage']=='spine_logo_fix' and e['appid']==636930 or e['stage']=='spine_logo_fix' and e['appid']==665360]
for e in items:
    aid=e['appid']; fam=e['family']; seed=e['seed']; stem=f'{aid}_{fam}_{seed}'
    cover_path=os.path.join(RUN,stem+'.png'); mask_path=os.path.join(RUN,stem+'_mask.png')
    im=np.asarray(Image.open(cover_path).convert('RGB'),np.float32)
    mask=np.asarray(Image.open(mask_path).convert('L'),np.float32)/255
    x,y,w,h=e['x'],e['y'],e['w'],e['h']; reg=im[y:y+h,x:x+w].copy()
    hsv=cv2.cvtColor(reg/255.,cv2.COLOR_RGB2HSV)
    hsv[...,1]*=.35
    hsv[...,2]*=(.78 if aid==665360 and fam=='colorspine' else .95)
    muted=cv2.cvtColor(hsv,cv2.COLOR_HSV2RGB)*255
    im[y:y+h,x:x+w]=reg*(1-mask[...,None])+muted*mask[...,None]
    path=os.path.join(RUN,stem+'_muted.png')
    Image.fromarray(np.uint8(np.clip(im,0,255)),'RGB').save(path)
    print(stem, 'muted candidate saved', path)
