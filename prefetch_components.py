import os
#!/usr/bin/env python3
"""
Pre-downloads all Figma component set preview images so the library
runs entirely offline — no token needed at runtime.

Batches requests per file_key (up to 40 node IDs per call) to stay
well within Figma API rate limits.
"""
import json, urllib.request, urllib.parse, urllib.error, time, sys
from pathlib import Path
from collections import defaultdict

TOKEN = os.environ.get("FIGMA_TOKEN", "")  # set env var: export FIGMA_TOKEN=your_token
BASE  = "https://api.figma.com/v1"
LIB   = Path(__file__).parent
OUT   = LIB / "data" / "component_previews"
OUT.mkdir(exist_ok=True)

BATCH = 10
DELAY = 0.6

with open(LIB / "data" / "components.json") as f:
    data = json.load(f)

pairs = {}
for cat in data["components"].values():
    for s in cat.get("sets", []):
        fk = s.get("file_key",""); nid = s.get("set_node_id","")
        if fk and nid:
            safe = fk + "__" + nid.replace(":","-")
            pairs[safe] = (fk, nid)

print(f"[prefetch] {len(pairs)} component sets across "
      f"{len({v[0] for v in pairs.values()})} Figma files")

by_file = defaultdict(list)
for safe,(fk,nid) in pairs.items():
    by_file[fk].append((safe, nid))

def figma_get(url):
    req = urllib.request.Request(url, headers={"X-Figma-Token": TOKEN})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())

def dl(img_url, dest):
    req = urllib.request.Request(img_url, headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r, open(dest,"wb") as f:
        f.write(r.read())

mapping  = {}
errors   = []
total_dl = 0

for fk, items in by_file.items():
    for i in range(0, len(items), BATCH):
        batch     = items[i:i+BATCH]
        ids_param = urllib.parse.quote(",".join(nid for _,nid in batch))
        url       = f"{BASE}/images/{fk}?ids={ids_param}&format=png&scale=1"

        try:
            resp     = figma_get(url)
            img_urls = resp.get("images", {})
        except Exception as e:
            print(f"\n  API ERROR batch {i}: {e}")
            errors.extend([(safe, str(e)) for safe,_ in batch])
            time.sleep(DELAY)
            continue

        for safe, nid in batch:
            img_url = img_urls.get(nid)
            dest    = OUT / f"{safe}.png"
            rel     = f"data/component_previews/{safe}.png"

            if dest.exists():
                mapping[safe] = rel
                continue

            if not img_url:
                errors.append((safe, "no URL returned"))
                continue

            try:
                dl(img_url, str(dest))
                mapping[safe] = rel
                total_dl += 1
                sys.stdout.write(f"\r  downloaded {total_dl} / {len(pairs)} ...")
                sys.stdout.flush()
            except Exception as e:
                errors.append((safe, f"download error: {e}"))

        time.sleep(DELAY)

print(f"\n[prefetch] Done. Downloaded={total_dl}  "
      f"Cached={len(mapping)-total_dl}  Errors={len(errors)}")
for k,e in errors[:20]:
    print(f"  ERROR {k}: {e}")

mapping_path = LIB / "data" / "component_image_mapping.json"
with open(mapping_path, "w") as f:
    json.dump(mapping, f, indent=2)
print(f"[prefetch] Mapping → {mapping_path}  ({len(mapping)} entries)")
