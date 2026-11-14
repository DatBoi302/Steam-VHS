"""Fetch capsule + logo + metadata for the 55 reference games (user's Docs/Examples covers) into Docs/Corpus/ref55 and Docs/Corpus/capsules-style cache."""
import os, sys, json, io, time, urllib.request, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import steam_meta as sm
ROOT = os.path.normpath(os.path.join(HERE, '..', 'Docs', 'Corpus'))
R55 = os.path.join(ROOT, 'ref55'); os.makedirs(R55, exist_ok=True)
IDS = {'100AsianCats': 2667970, 'AimLab': 714010, 'AmnesiaTheDarkDescent': 57300, 'BallPit': 2062430, 'Battlefield1': 1238840, 'Battlefield6': 2807960, 'BioShockRemastered': 409710, 'BioShock': 7670,
       'Bokura': 3126150, 'Cairn': 1588550, 'CarMechanicSimulator2018': 645630, 'CoDModernWarfare2': 10180, 'CounterStrike2': 730, 'CounterStrikeSource': 240, 'CultOfTheLamb': 1313140, 'DaveTheDiver': 1868140,
       'DoomEternal': 782330, 'Doom': 2280, 'EchoPointNova': 1836730, 'GoogleEarthVR': 348250, 'HalfLife': 70, 'HitmanAbsolution': 203140, 'HitmanContracts': 247430, 'HouseFlipper': 613100,
       'IAmYourBeast': 1876590, 'KingdomComeDeliverance': 379430, 'LegoStarWarsTheCloneWars': 32510, 'MadMax': 234140, 'MetalGearSolid': 2131640, 'NoMansSky': 275850, 'OriAndTheWillOfWisps': 1057090,
       'OuterWilds': 753640, 'Palia': 2707930, 'Peak': 3527290, 'Portal2': 620, 'ProjectZomboid': 108600, 'Prototype': 10150, 'RocketLeague': 252950, 'SandRaidersOfSophie': 1431300, 'Skate': 3354750,
       'SlayTheSpire': 646570, 'Stalker1': 2427420, 'Stalker2': 1643320, 'TheElderScrollsOblivion': 22330, 'TheFinals': 2073850, 'TheInvincible': 731040, 'ThroneFall': 2239150, 'Tunic': 553420, 'TwelveMinutes': 1097200}
UA = {'User-Agent': 'Mozilla/5.0'}
def get(u):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25).read()
    except Exception: return None
def items(appid):
    inp = json.dumps({"ids": [{"appid": appid}], "context": {"language": "english", "country_code": "US"}, "data_request": {"include_assets": True, "include_basic_info": True}})
    b = get('https://api.steampowered.com/IStoreBrowseService/GetItems/v1?input_json=' + urllib.parse.quote(inp))
    try: return json.loads(b)['response']['store_items'][0]
    except Exception: return {}
def main():
    res = {}
    for key, appid in IDS.items():
        cap = os.path.join(R55, f'{key}.jpg'); logo = os.path.join(R55, f'{key}_logo.png'); info = {'appid': appid}
        if not os.path.exists(cap) or not os.path.exists(logo):
            it = items(appid); a = it.get('assets', {}) or {}; fmt = a.get('asset_url_format', '')
            def asset(name, fixed):
                for u in ([f'https://shared.fastly.steamstatic.com/store_item_assets/{fmt.replace("${FILENAME}", name)}'] if fmt and name else []) + [fixed]:
                    b = get(u)
                    if b and len(b) > 3000: return b
                return None
            if not os.path.exists(cap):
                b = asset(a.get('library_capsule_2x') or a.get('library_capsule'), f'https://cdn.akamai.steamstatic.com/steam/apps/{appid}/library_600x900.jpg');
                if b: open(cap, 'wb').write(b)
            if not os.path.exists(logo):
                b = asset(a.get('library_logo') or None, f'https://cdn.akamai.steamstatic.com/steam/apps/{appid}/logo.png') or get(f'https://cdn.akamai.steamstatic.com/steam/apps/{appid}/library_logo.png')
                if b and len(b) > 1500: open(logo, 'wb').write(b)
        hero = os.path.join(R55, f'{key}_hero.jpg')
        if not os.path.exists(hero):
            it = items(appid); a2 = it.get('assets', {}) or {}; fmt = a2.get('asset_url_format', ''); b = None
            for nm in (a2.get('library_hero_2x'), a2.get('library_hero')):
                if nm and fmt: b = get('https://shared.fastly.steamstatic.com/store_item_assets/' + fmt.replace('${FILENAME}', nm))
                if b and len(b) > 5000: break
            for fx in ('library_hero_2x.jpg', 'library_hero.jpg'):
                if not (b and len(b) > 5000): b = get(f'https://cdn.akamai.steamstatic.com/steam/apps/{appid}/{fx}')
            if b and len(b) > 5000:
                from PIL import Image
                im = Image.open(io.BytesIO(b)).convert('RGB'); im.thumbnail((2400, 1000)); im.save(hero, quality=90)
        info['hero'] = os.path.exists(hero)
        info['capsule'] = os.path.exists(cap); info['logo'] = os.path.exists(logo)
        try: info['meta'] = sm.get_meta(appid, os.path.join(ROOT, 'cache'))['title']
        except Exception as e: info['meta'] = 'ERR ' + str(e)[:30]
        res[key] = info; print(key, info, flush=True)
    json.dump(res, open(os.path.join(R55, 'index.json'), 'w'))
if __name__ == '__main__': main()
