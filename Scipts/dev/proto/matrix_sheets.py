from PIL import Image, ImageDraw, ImageFont
import os
root = 'Review/live/logoseparation10'
out = os.path.join(root, 'contact'); os.makedirs(out, exist_ok=True)
seed = 910000
ids = [1286350,594650,2427410,665360,636930]
fams = ['frostlabel','noir','collector','overprint','colorspine','paperprint']
for aid in ids:
    sheet = Image.new('RGB',(6*140,930),(31,29,27)); d=ImageDraw.Draw(sheet)
    for i,fam in enumerate(fams):
        p=os.path.join(root,f'{aid}_{fam}_{aid+seed}.png')
        if not os.path.exists(p): continue
        im=Image.open(p).convert('RGB').crop((0,0,120,900)).resize((140,900),Image.Resampling.LANCZOS)
        sheet.paste(im,(i*140,30))
        d.text((i*140+4,7),fam,fill=(245,238,222))
    sheet.save(os.path.join(out,f'{aid}.png'))
    print(os.path.join(out,f'{aid}.png'))
