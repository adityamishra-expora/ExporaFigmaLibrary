import os
#!/usr/bin/env python3
"""
Figma Manifest Builder - lightweight version
Builds a manifest JSON of all files, pages, and frames WITHOUT downloading images.
Images are fetched on-demand by the HTML browser.
"""

import json
import time
import re
import sys
import urllib.request
import urllib.error
from pathlib import Path

TOKEN = os.environ.get("FIGMA_TOKEN", "")  # set env var: export FIGMA_TOKEN=your_token
BASE_URL = "https://api.figma.com/v1"
OUTPUT_DIR = Path(__file__).parent

FILES = {
    "z8Det2c7q806fIA6BGw8VD": "Administration",
    "atxVysaRBzY52ZduuHt66J": "Expora Design System",
    "Lkgf0zHIuIihoCYeTtWJz4": "Expora OS Design Master",
    "9wLBHg1gf3Wa66NNLxdoUM": "Global Order Tracker V1",
    "z7hB2nPlhyRaRLfYHaV4TM": "Inventory",
    "UXf5G9f5mfXLNbu8wGUqIi": "Old Design System",
    "xN8S9NT5r0vl8YpGUxjHIV": "Order Creation",
    "tVcDEUGeTITce8En3wYzY7": "Tableau Reports",
    "JtaR3W4MGeXpV6KcPAXFPA": "Untitled UI Icons",
    "wMU2lXe4MCZqbaRSQAge2T": "Visual Design Production",
    "Sdsk1ha22cU9RtkuhVOAAG": "Visual Design WIP",
}

SKIP_PATTERNS = [r'^[-–—─]+$', r'^\s*-+\s*$']

# Component category keywords for auto-classification
COMPONENT_KEYWORDS = [
    'button', 'input', 'form', 'dropdown', 'select', 'modal', 'table',
    'badge', 'chip', 'tag', 'tooltip', 'alert', 'notification', 'toast',
    'card', 'header', 'footer', 'nav', 'sidebar', 'menu', 'tab', 'pagination',
    'checkbox', 'radio', 'toggle', 'switch', 'slider', 'progress', 'loader',
    'icon', 'avatar', 'image', 'text', 'typography', 'color', 'spacing',
    'breadcrumb', 'stepper', 'date', 'calendar', 'upload', 'search',
    'accordion', 'divider', 'skeleton', 'stat', 'metric', 'chart',
]


def should_skip(name):
    clean = name.strip()
    for p in SKIP_PATTERNS:
        if re.match(p, clean):
            return True
    if clean and all(c in '-–—─ ❖✦•·' for c in clean):
        return True
    return False


def get_category(page_name):
    """Auto-detect component category from page name"""
    lower = page_name.lower()
    for kw in COMPONENT_KEYWORDS:
        if kw in lower:
            return kw.capitalize()
    return 'Other'


def figma_get(endpoint, retries=3):
    url = f"{BASE_URL}{endpoint}"
    req = urllib.request.Request(url, headers={"X-Figma-Token": TOKEN})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read())
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print(f"  Rate limited, waiting 10s...")
                time.sleep(10)
            else:
                print(f"  HTTP {e.code} for {endpoint}")
                return {}
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2)
            else:
                print(f"  Error: {e}")
                return {}
    return {}


def get_frames_from_page(page_children):
    frames = []
    for child in page_children:
        ctype = child.get('type', '')
        if ctype in ('FRAME', 'COMPONENT', 'COMPONENT_SET', 'SECTION'):
            frames.append({
                'id': child['id'],
                'name': child['name'],
                'type': ctype,
            })
    return frames


def process_file(file_key, file_name):
    print(f"\n📁 {file_name}", flush=True)
    data = figma_get(f"/files/{file_key}?depth=2")
    pages = data.get('document', {}).get('children', [])

    if not pages:
        print("  ⚠️  No pages")
        return None

    file_entry = {
        'key': file_key,
        'name': file_name,
        'pages': []
    }

    for page in pages:
        pname = page.get('name', '')
        if should_skip(pname):
            continue

        children = page.get('children', [])
        frames = get_frames_from_page(children)

        if not frames:
            continue

        page_entry = {
            'id': page['id'],
            'name': pname,
            'category': get_category(pname),
            'frames': [
                {
                    'id': f['id'],
                    'name': f['name'],
                    'type': f['type'],
                    'figma_url': f"https://www.figma.com/design/{file_key}?node-id={f['id'].replace(':', '-')}",
                }
                for f in frames
            ]
        }

        file_entry['pages'].append(page_entry)
        print(f"  ✓ {pname}: {len(frames)} frames", flush=True)

    return file_entry


def main():
    print("🔍 Building Figma Manifest (no image downloads)")
    print("=" * 50)

    manifest = []
    stats = {'files': 0, 'pages': 0, 'frames': 0}

    for file_key, file_name in FILES.items():
        entry = process_file(file_key, file_name)
        if entry and entry['pages']:
            manifest.append(entry)
            stats['files'] += 1
            stats['pages'] += len(entry['pages'])
            stats['frames'] += sum(len(p['frames']) for p in entry['pages'])
        time.sleep(0.5)

    # Save manifest
    out = OUTPUT_DIR / 'data' / 'manifest.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Manifest built!")
    print(f"   Files: {stats['files']}")
    print(f"   Pages: {stats['pages']}")
    print(f"   Frames: {stats['frames']}")
    print(f"   Saved to: {out}")


if __name__ == '__main__':
    main()
