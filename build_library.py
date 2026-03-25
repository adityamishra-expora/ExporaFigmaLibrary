#!/usr/bin/env python3
"""
Figma Component Library Builder
Fetches all pages and top-level frames from all Figma files,
exports images, and generates a manifest JSON.
"""

import json
import os
import time
import re
import sys
from pathlib import Path
import urllib.request
import urllib.error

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

# Pages to skip (separators/dividers)
SKIP_PAGE_PATTERNS = [r'^-+$', r'^–+$', r'^—+$', r'^\-\-+$']


def sanitize(name):
    """Sanitize name for filesystem use"""
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    name = re.sub(r'[\u2013\u2014]', '-', name)  # em/en dash
    name = re.sub(r'\s+', '_', name.strip())
    name = re.sub(r'[^\w\-_.]', '', name)
    name = name.strip('_. ')
    return name or 'unnamed'


def should_skip_page(name):
    """Check if a page is a separator"""
    clean = name.strip()
    for pattern in SKIP_PAGE_PATTERNS:
        if re.match(pattern, clean):
            return True
    # Skip pages that are mostly dashes or decorative
    if len(clean) > 0 and all(c in '-–—─ ' for c in clean):
        return True
    return False


def figma_get(endpoint):
    """Make a GET request to Figma API"""
    url = f"{BASE_URL}{endpoint}"
    req = urllib.request.Request(url, headers={"X-Figma-Token": TOKEN})
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        print(f"  HTTP Error {e.code} for {endpoint}")
        return {}
    except Exception as e:
        print(f"  Error: {e}")
        return {}


def get_file_structure(file_key):
    """Get file with depth=2 to see pages and their immediate children"""
    data = figma_get(f"/files/{file_key}?depth=2")
    return data.get('document', {}).get('children', [])


def get_frames_from_page(page):
    """Extract top-level frames/sections from a page"""
    frames = []
    for child in page.get('children', []):
        if child.get('type') in ('FRAME', 'COMPONENT', 'COMPONENT_SET', 'SECTION', 'GROUP'):
            frames.append({
                'id': child['id'],
                'name': child['name'],
                'type': child['type'],
            })
    return frames


def export_images_batch(file_key, node_ids, scale=2):
    """Export images for a batch of node IDs"""
    if not node_ids:
        return {}
    ids_str = ','.join(node_ids)
    data = figma_get(f"/images/{file_key}?ids={ids_str}&format=png&scale={scale}")
    return data.get('images', {})


def download_file(url, dest_path):
    """Download a file from URL"""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            content = resp.read()
        with open(dest_path, 'wb') as f:
            f.write(content)
        return True
    except Exception as e:
        print(f"    Download failed: {e}")
        return False


def process_file(file_key, file_name):
    """Process all pages in a file"""
    print(f"\n📁 Processing: {file_name} ({file_key})")
    safe_file_name = sanitize(file_name)

    pages_data = get_file_structure(file_key)
    if not pages_data:
        print(f"  ⚠️  No pages found")
        return {}

    file_manifest = {
        'key': file_key,
        'name': file_name,
        'pages': {}
    }

    for page in pages_data:
        page_name = page.get('name', '')
        page_id = page.get('id', '')

        if should_skip_page(page_name):
            continue

        frames = get_frames_from_page(page)
        if not frames:
            print(f"  📄 {page_name}: no frames, skipping")
            continue

        print(f"  📄 {page_name}: {len(frames)} frames")
        safe_page_name = sanitize(page_name)
        img_dir = OUTPUT_DIR / 'images' / safe_file_name / safe_page_name
        img_dir.mkdir(parents=True, exist_ok=True)

        # Export images in batches of 30
        BATCH = 30
        frame_image_map = {}
        frame_ids = [f['id'] for f in frames]

        for i in range(0, len(frame_ids), BATCH):
            batch = frame_ids[i:i + BATCH]
            images = export_images_batch(file_key, batch)
            frame_image_map.update(images)
            if len(frame_ids) > BATCH:
                time.sleep(0.5)

        # Download images
        frames_manifest = []
        for frame in frames:
            fid = frame['id']
            img_url = frame_image_map.get(fid)
            safe_frame = sanitize(frame['name'])
            rel_path = None

            if img_url:
                dest = img_dir / f"{safe_frame}.png"
                success = download_file(img_url, str(dest))
                if success:
                    rel_path = f"images/{safe_file_name}/{safe_page_name}/{safe_frame}.png"
                    sys.stdout.write('.')
                    sys.stdout.flush()

            frames_manifest.append({
                'id': fid,
                'name': frame['name'],
                'type': frame['type'],
                'image': rel_path,
                'figma_url': f"https://www.figma.com/file/{file_key}?node-id={fid.replace(':', '-')}"
            })

        print()  # newline after dots

        file_manifest['pages'][page_name] = {
            'id': page_id,
            'frames': frames_manifest
        }

        time.sleep(0.3)  # Be nice to the API

    return file_manifest


def main():
    print("🚀 Figma Component Library Builder")
    print("=" * 50)

    manifest = {}
    total_frames = 0
    total_images = 0

    for file_key, file_name in FILES.items():
        file_manifest = process_file(file_key, file_name)
        if file_manifest:
            manifest[file_name] = file_manifest
            for page_data in file_manifest.get('pages', {}).values():
                frames = page_data.get('frames', [])
                total_frames += len(frames)
                total_images += sum(1 for f in frames if f.get('image'))

        time.sleep(1)  # Pause between files

    # Save manifest
    manifest_path = OUTPUT_DIR / 'data' / 'manifest.json'
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Done!")
    print(f"   Files: {len(manifest)}")
    print(f"   Total frames: {total_frames}")
    print(f"   Images downloaded: {total_images}")
    print(f"   Manifest: {manifest_path}")


if __name__ == '__main__':
    main()
