import os
#!/usr/bin/env python3
"""Download all Figma images for fully offline component library.
Parallel downloads + resume support."""
import json, re, os, time, sys, urllib.request, urllib.error, urllib.parse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

TOKEN = os.environ.get('FIGMA_TOKEN', '')  # set env var: export FIGMA_TOKEN=your_token
LIB   = '/home/aditya-mishra/Desktop/ExporaERP-v2/figma-library'
FIGMA = 'https://api.figma.com/v1'

VARIANT_DIR      = f'{LIB}/data/variants'
SCREEN_PAGE_DIR  = f'{LIB}/data/screen_pages'
SCREEN_FRAME_DIR = f'{LIB}/data/screen_frames'

for d in [VARIANT_DIR, SCREEN_PAGE_DIR, SCREEN_FRAME_DIR]:
    os.makedirs(d, exist_ok=True)

log_lock = threading.Lock()
counter  = [0]

def log(msg):
    with log_lock:
        print(msg, flush=True)

def safe_id(node_id):
    return node_id.replace(':', '-')

def figma_get(path):
    url = FIGMA + path
    req = urllib.request.Request(url, headers={'X-Figma-Token': TOKEN})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        log(f"  HTTP {e.code} for {path}")
        return None
    except Exception as e:
        log(f"  Error: {e}")
        return None

def download_png(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return True
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=12) as r:
            data = r.read()
        with open(dest, 'wb') as f:
            f.write(data)
        return True
    except Exception:
        return False

def parallel_download(tasks, max_workers=12):
    """tasks = list of (url, dest, key). Returns dict key->dest for successes."""
    results = {}
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futures = {ex.submit(download_png, url, dest): (url, dest, key)
                   for url, dest, key in tasks}
        for fut in as_completed(futures):
            url, dest, key = futures[fut]
            ok = fut.result()
            if ok:
                results[key] = dest
                with log_lock:
                    counter[0] += 1
                    if counter[0] % 100 == 0:
                        log(f"  ... {counter[0]} images downloaded")
    return results

# ─────────────────────────────────────────────────
# 1. VARIANT IMAGES
# ─────────────────────────────────────────────────
log("\n" + "="*60)
log("STEP 1: Downloading variant images")
log("="*60)

with open(f'{LIB}/index.html', 'r') as f:
    html = f.read()

m = re.search(r'const DATA = (\{.*?\});\n', html, re.DOTALL)
data = json.loads(m.group(1))

by_file = defaultdict(list)
for cat, cat_data in data['components'].items():
    for s in cat_data.get('sets', []):
        for v in s.get('variants', []):
            by_file[s['file_key']].append(v['id'])

variant_map = {}

for file_key, node_ids in by_file.items():
    out_dir = f'{VARIANT_DIR}/{file_key}'
    os.makedirs(out_dir, exist_ok=True)
    log(f"\nFile {file_key}: {len(node_ids)} variants")

    missing = []
    for nid in node_ids:
        dest = f'{out_dir}/{safe_id(nid)}.png'
        if os.path.exists(dest) and os.path.getsize(dest) > 0:
            variant_map[nid] = f'data/variants/{file_key}/{safe_id(nid)}.png'
        else:
            missing.append(nid)

    log(f"  Cached: {len(node_ids)-len(missing)}, To download: {len(missing)}")

    # Phase 1: fetch CDN URLs from Figma API (must be sequential, rate-limited)
    BATCH = 50
    all_cdn_tasks = []  # (cdn_url, dest, node_id)

    for i in range(0, len(missing), BATCH):
        batch = missing[i:i+BATCH]
        ids_param = ','.join(urllib.parse.quote(nid) for nid in batch)
        path = f'/images/{file_key}?ids={ids_param}&format=png&scale=2'
        resp = figma_get(path)
        if resp and resp.get('images'):
            urls = resp['images']
            for nid in batch:
                url = urls.get(nid)
                if url:
                    dest = f'{out_dir}/{safe_id(nid)}.png'
                    all_cdn_tasks.append((url, dest, nid))
        time.sleep(0.4)
        pct = min(i+BATCH, len(missing))
        log(f"  API fetched [{pct}/{len(missing)}] URL batches")

    # Phase 2: parallel download all CDN URLs
    log(f"  Downloading {len(all_cdn_tasks)} images in parallel...")
    dl_results = parallel_download(all_cdn_tasks)
    for nid, dest in dl_results.items():
        variant_map[nid] = f'data/variants/{file_key}/{safe_id(nid)}.png'

    log(f"  Done. Total mapped: {len(variant_map)}")

log(f"\nVariants total mapped: {len(variant_map)}")

# ─────────────────────────────────────────────────
# 2. SCREEN PAGE THUMBNAILS
# ─────────────────────────────────────────────────
log("\n" + "="*60)
log("STEP 2: Downloading screen page thumbnails")
log("="*60)

with open(f'{LIB}/data/manifest.json', 'r') as f:
    manifest = json.load(f)

screen_page_map = {}
cdn_tasks = []

for sf in manifest:
    file_key = sf['file_key']
    for pg in sf.get('pages', []):
        frames = pg.get('frames', [])
        if not frames:
            continue
        first_id = frames[0]['id']
        safe_name = pg['name'].replace('/', '-').replace(' ', '_')[:40]
        dest_name = f"{file_key}_{safe_name}.png"
        dest = f'{SCREEN_PAGE_DIR}/{dest_name}'
        page_key = f"{file_key}::{pg['name']}"

        if os.path.exists(dest) and os.path.getsize(dest) > 0:
            screen_page_map[page_key] = f'data/screen_pages/{dest_name}'
            continue

        ids_param = urllib.parse.quote(first_id)
        path = f'/images/{file_key}?ids={ids_param}&format=png&scale=1'
        resp = figma_get(path)
        if resp and resp.get('images'):
            url = resp['images'].get(first_id)
            if url:
                cdn_tasks.append((url, dest, page_key))
        time.sleep(0.35)

log(f"  Downloading {len(cdn_tasks)} page thumbnails in parallel...")
for url, dest, key in cdn_tasks:
    ok = download_png(url, dest)
    if ok:
        dest_name = os.path.basename(dest)
        screen_page_map[key] = f'data/screen_pages/{dest_name}'

log(f"Screen pages mapped: {len(screen_page_map)}")

# ─────────────────────────────────────────────────
# 3. SCREEN FRAME IMAGES
# ─────────────────────────────────────────────────
log("\n" + "="*60)
log("STEP 3: Downloading screen frame images")
log("="*60)

screen_frame_map = {}

for sf in manifest:
    file_key = sf['file_key']
    out_dir = f'{SCREEN_FRAME_DIR}/{file_key}'
    os.makedirs(out_dir, exist_ok=True)

    all_frames = []
    for pg in sf.get('pages', []):
        all_frames.extend(pg.get('frames', []))

    log(f"\nFile {file_key}: {len(all_frames)} frames")
    missing = []
    for fr in all_frames:
        dest = f'{out_dir}/{safe_id(fr["id"])}.png'
        if os.path.exists(dest) and os.path.getsize(dest) > 0:
            screen_frame_map[fr['id']] = f'data/screen_frames/{file_key}/{safe_id(fr["id"])}.png'
        else:
            missing.append(fr['id'])

    log(f"  Cached: {len(all_frames)-len(missing)}, To download: {len(missing)}")

    BATCH = 50
    all_cdn_tasks = []
    for i in range(0, len(missing), BATCH):
        batch = missing[i:i+BATCH]
        ids_param = ','.join(urllib.parse.quote(nid) for nid in batch)
        path = f'/images/{file_key}?ids={ids_param}&format=png&scale=1'
        resp = figma_get(path)
        if resp and resp.get('images'):
            urls = resp['images']
            for nid in batch:
                url = urls.get(nid)
                if url:
                    dest = f'{out_dir}/{safe_id(nid)}.png'
                    all_cdn_tasks.append((url, dest, nid))
        time.sleep(0.4)
        pct = min(i+BATCH, len(missing))
        log(f"  API [{pct}/{len(missing)}]")

    log(f"  Downloading {len(all_cdn_tasks)} frame images in parallel...")
    dl_results = parallel_download(all_cdn_tasks)
    for nid, dest in dl_results.items():
        screen_frame_map[nid] = f'data/screen_frames/{file_key}/{safe_id(nid)}.png'

log(f"\nScreen frames total: {len(screen_frame_map)}")

# ─────────────────────────────────────────────────
# 4. SAVE MAPS
# ─────────────────────────────────────────────────
log("\n" + "="*60)
log("STEP 4: Saving mapping files")
log("="*60)

with open(f'{LIB}/data/variant_image_map.json', 'w') as f:
    json.dump(variant_map, f)
log(f"variant_image_map.json: {len(variant_map)} entries")

with open(f'{LIB}/data/screen_page_map.json', 'w') as f:
    json.dump(screen_page_map, f)
log(f"screen_page_map.json: {len(screen_page_map)} entries")

with open(f'{LIB}/data/screen_frame_map.json', 'w') as f:
    json.dump(screen_frame_map, f)
log(f"screen_frame_map.json: {len(screen_frame_map)} entries")

log("\n✅ ALL DONE. Run patch_offline.py to update index.html")
