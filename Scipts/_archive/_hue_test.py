import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import vhs_engine as v, steam_meta as sm, logo_engine as LG, sgdb_assets as SG
from PIL import Image
R = 'Docs/Corpus/ref55/'; ims = []
cases = [('Peak', 3527290, 'deep', 'gold'), ('Peak', 3527290, 'soft', 'ornate'), ('Tunic', 553420, 'soft', 'ornate'), ('Palia', 2707930, 'soft', 'double'), ('Cairn', 1588550, 'soft', 'gold'), ('SlayTheSpire', 646570, 'deep', 'ornate')]
for k, i, hue, fr in cases:
    md = sm.get_meta(i, 'Docs/Corpus/cache'); md['tags'] = tuple(md['tags']); md['all_tags'] = tuple(md['all_tags']); m = v.Meta(**md)
    cap = Image.open(R + k + '.jpg').convert('RGB').resize((600, 900)); icp = SG.fetch_icon(i)
    hp = R + k + '_hero.jpg'; lp = R + k + '_logo.png'
    hero = Image.open(hp).convert('RGB') if os.path.exists(hp) else Image.open(SG.fetch('heroes', i)).convert('RGB')
    logo = LG.load_logo(lp) if os.path.exists(lp) else LG.load_logo(SG.fetch('logos', i))
    a = dict(hero=hero, logo=logo, icon=Image.open(icp).convert('RGB') if icp else None)
    ims.append(v.render(cap, m, i, v.Style(family='collector', wear=.7, spine_style='art', spine_hue=hue, frame_style=fr, grade='film', lockup='plain', spine_thumb=False), a))
s = Image.new('RGB', (610 * 3, 1800), (28, 28, 28)); [s.paste(x, ((j % 3) * 610, (j // 3) * 900)) for j, x in enumerate(ims)]; s = s.resize((s.width * 2 // 3, s.height * 2 // 3), Image.LANCZOS); s.save(R + 'hue_test.png')
