import os
#!/usr/bin/env python3
"""Build variant map from cached files + download screen pages & frames."""
import json, re, os, time, sys, urllib.request, urllib.error, urllib.parse

TOKEN = os.environ.get('FIGMA_TOKEN', '')  # set env var: export FIGMA_TOKEN=your_token
LIB   = '/home/aditya-mishra/Desktop/ExporaERP-v2/figma-library'
FIGMA = 'https://api.figma.com/v1'

VARIANT_DIR      = f'{LIB}/data/variants'
SCREEN_PAGE_DIR  = f'{LIB}/data/screen_pages'
SCREEN_FRAME_DIR = f'{LIB}/data/screen_frames'

def safe_id(node_id):
    return node_id.replace(':', '-')

def figma_get(path):
    url = FIGMA + path
    req = urllib.request.Request(url, headers={'X-Figma-Token': TOKEN})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read())
    except Exception as e:
        print(f"  API error: {e}")
        return None

def download_png(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return True
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = r.read()
        with open(dest, 'wb') as f:
            f.write(data)
        return True
    except Exception:
        return False

# ─────────────────────────────────────────────────
# 1. BUILD VARIANT MAP FROM EXISTING CACHED FILES
# ─────────────────────────────────────────────────
print("\n" + "="*60)
print("STEP 1: Building variant map from cached files")
print("="*60)

with open(f'{LIB}/index.html', 'r') as f:
    html = f.read()

m = re.search(r'const DATA = (\{.*?\});\n', html, re.DOTALL)
data = json.loads(m.group(1))

variant_map = {}
total = 0
cached = 0

for cat, cat_data in data['components'].items():
    for s in cat_data.get('sets', []):
        file_key = s['file_key']
        for v in s.get('variants', []):
            nid = v['id']
            total += 1
            dest = f'{VARIANT_DIR}/{file_key}/{safe_id(nid)}.png'
            if os.path.exists(dest) and os.path.getsize(dest) > 0:
                variant_map[nid] = f'data/variants/{file_key}/{safe_id(nid)}.png'
                cached += 1

print(f"Variants cached: {cached}/{total} ({100*cached//total}%)")
with open(f'{LIB}/data/variant_image_map.json', 'w') as f:
    json.dump(variant_map, f)
print(f"Saved variant_image_map.json")

# ─────────────────────────────────────────────────
# 2. SCREEN PAGE THUMBNAILS
# ─────────────────────────────────────────────────
print("\n" + "="*60)
print("STEP 2: Downloading screen page thumbnails")
print("="*60)

os.makedirs(SCREEN_PAGE_DIR, exist_ok=True)

with open(f'{LIB}/data/manifest.json', 'r') as f:
    manifest = json.load(f)

screen_page_map = {}

for sf in manifest:
    file_key = sf.get('key') or sf.get('file_key')
    fname = sf.get('name') or sf.get('file_name', file_key)
    fname = fname[:20]
    pages = sf.get('pages', [])
    print(f"\n{fname}: {len(pages)} pages")

    for pg in pages:
        frames = pg.get('frames', [])
        if not frames:
            continue
        first_id = frames[0].get('id')
        safe_name = re.sub(r'[^a-zA-Z0-9_-]', '_', pg['name'])[:40]
        dest_name = f"{file_key}_{safe_name}.png"
        dest = f'{SCREEN_PAGE_DIR}/{dest_name}'
        page_key = f"{file_key}::{pg['name']}"

        if os.path.exists(dest) and os.path.getsize(dest) > 0:
            screen_page_map[page_key] = f'data/screen_pages/{dest_name}'
            sys.stdout.write('c'); sys.stdout.flush()
            continue

        ids_param = urllib.parse.quote(first_id)
        path = f'/images/{file_key}?ids={ids_param}&format=png&scale=1'
        resp = figma_get(path)
        if resp and resp.get('images'):
            url = resp['images'].get(first_id)
            if url:
                ok = download_png(url, dest)
                if ok:
                    screen_page_map[page_key] = f'data/screen_pages/{dest_name}'
                    sys.stdout.write('.'); sys.stdout.flush()
                else:
                    sys.stdout.write('x'); sys.stdout.flush()
            else:
                sys.stdout.write('?'); sys.stdout.flush()
        else:
            sys.stdout.write('!'); sys.stdout.flush()
        time.sleep(0.35)

print(f"\nScreen pages mapped: {len(screen_page_map)}")
with open(f'{LIB}/data/screen_page_map.json', 'w') as f:
    json.dump(screen_page_map, f)

# ─────────────────────────────────────────────────
# 3. SCREEN FRAME IMAGES (batch API + one-by-one download)
# ─────────────────────────────────────────────────
print("\n" + "="*60)
print("STEP 3: Downloading screen frame images")
print("="*60)

screen_frame_map = {}

for sf in manifest:
    file_key = sf.get('key') or sf.get('file_key')
    out_dir = f'{SCREEN_FRAME_DIR}/{file_key}'
    os.makedirs(out_dir, exist_ok=True)

    all_frames = []
    for pg in sf.get('pages', []):
        all_frames.extend(pg.get('frames', []))

    fname = (sf.get('name') or sf.get('file_name', file_key))[:20]
    print(f"\n{fname}: {len(all_frames)} frames")

    missing = []
    for fr in all_frames:
        dest = f'{out_dir}/{safe_id(fr["id"])}.png'
        if os.path.exists(dest) and os.path.getsize(dest) > 0:
            screen_frame_map[fr['id']] = f'data/screen_frames/{file_key}/{safe_id(fr["id"])}.png'
        else:
            missing.append(fr['id'])

    print(f"  Cached: {len(all_frames)-len(missing)}, To download: {len(missing)}")

    BATCH = 50
    for i in range(0, len(missing), BATCH):
        batch = missing[i:i+BATCH]
        ids_param = ','.join(urllib.parse.quote(nid) for nid in batch)
        path = f'/images/{file_key}?ids={ids_param}&format=png&scale=1'
        resp = figma_get(path)
        if resp and resp.get('images'):
            urls = resp['images']
            for nid in batch:
                url = urls.get(nid)
                dest = f'{out_dir}/{safe_id(nid)}.png'
                if url:
                    ok = download_png(url, dest)
                    if ok:
                        screen_frame_map[nid] = f'data/screen_frames/{file_key}/{safe_id(nid)}.png'
                        sys.stdout.write('.'); sys.stdout.flush()
                    else:
                        sys.stdout.write('x'); sys.stdout.flush()
                else:
                    sys.stdout.write('?'); sys.stdout.flush()
        pct = min(i+BATCH, len(missing))
        print(f" [{pct}/{len(missing)}]")
        time.sleep(0.35)

print(f"\nScreen frames mapped: {len(screen_frame_map)}")
with open(f'{LIB}/data/screen_frame_map.json', 'w') as f:
    json.dump(screen_frame_map, f)

print("\n" + "="*60)
print("ALL DONE")
print(f"  Variants:      {len(variant_map)}")
print(f"  Screen pages:  {len(screen_page_map)}")
print(f"  Screen frames: {len(screen_frame_map)}")
print("Now run: python3 patch_offline.py")
