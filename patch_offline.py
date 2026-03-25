#!/usr/bin/env python3
"""Patch index.html to use 100% local images — zero Figma API calls."""
import json, re, os

LIB = '/home/aditya-mishra/Desktop/ExporaERP-v2/figma-library'

# ── Load maps
with open(f'{LIB}/data/variant_image_map.json')   as f: VARIANT_MAP   = json.load(f)
with open(f'{LIB}/data/screen_page_map.json')     as f: SCREEN_PAGE   = json.load(f)
with open(f'{LIB}/data/screen_frame_map.json')    as f: SCREEN_FRAME  = json.load(f)

print(f"Variant map:      {len(VARIANT_MAP)} entries")
print(f"Screen page map:  {len(SCREEN_PAGE)} entries")
print(f"Screen frame map: {len(SCREEN_FRAME)} entries")

with open(f'{LIB}/index.html', 'r') as f:
    html = f.read()

orig_len = len(html)

# ─────────────────────────────────────────────────────────────
# 0. Strip previously-injected maps to stay idempotent
# ─────────────────────────────────────────────────────────────
html = re.sub(r'const VARIANT_IMAGES = \{.*?\};\n', '', html, flags=re.DOTALL)
html = re.sub(r'const SCREEN_PAGE_MAP = \{.*?\};\n', '', html, flags=re.DOTALL)
html = re.sub(r'const SCREEN_FRAME_MAP = \{.*?\};\n', '', html, flags=re.DOTALL)
# Also strip the "no token needed" comment if already substituted
html = re.sub(r'// All images served locally — no Figma API token needed\n', '', html)
print("✓ Stripped existing map declarations (idempotent run)")

# ─────────────────────────────────────────────────────────────
# 1. Remove TOKEN declaration
# ─────────────────────────────────────────────────────────────
html = re.sub(
    r"const TOKEN = '[^']+'; // for live variant/screen/lightbox previews\n",
    "// All images served locally — no Figma API token needed\n",
    html
)

# ─────────────────────────────────────────────────────────────
# 2. Inject VARIANT_IMAGES map (keyed by node id)
# ─────────────────────────────────────────────────────────────
variant_js = 'const VARIANT_IMAGES = ' + json.dumps(VARIANT_MAP, separators=(',',':')) + ';\n'
sp_js = 'const SCREEN_PAGE_MAP = ' + json.dumps(SCREEN_PAGE, separators=(',',':')) + ';\n'
sf_js = 'const SCREEN_FRAME_MAP = ' + json.dumps(SCREEN_FRAME, separators=(',',':')) + ';\n'

# Insert after COMPONENT_IMAGES block — use lambda to avoid backslash issues in replacement
def insert_after_component_images(m):
    return m.group(1) + '\n' + variant_js + sp_js + sf_js

html = re.sub(
    r'(const COMPONENT_IMAGES = \{.*?\};)',
    insert_after_component_images,
    html, flags=re.DOTALL
)

# ─────────────────────────────────────────────────────────────
# 4. Replace selectVariant — use VARIANT_IMAGES
# ─────────────────────────────────────────────────────────────
old_selectVariant = re.search(
    r'async function selectVariant\(.*?^}',
    html, re.DOTALL | re.MULTILINE
)
if old_selectVariant:
    new_selectVariant = '''function selectVariant(variantId, idx) {
  if (idx !== undefined) activeVariantIdx = idx;
  document.querySelectorAll('.variant-btn').forEach((b,i) => b.classList.toggle('active', i === activeVariantIdx));
  const img = document.getElementById('variant-preview');
  const overlay = document.getElementById('variant-overlay');
  const label = document.getElementById('variant-name');
  if (!img || !overlay) return;
  const v = activeVariants[activeVariantIdx];
  if (label) label.textContent = v ? v.label : '';
  const localPath = VARIANT_IMAGES[variantId];
  if (localPath) {
    overlay.style.display = 'none';
    img.src = localPath;
    img.style.display = 'block';
  } else {
    overlay.style.display = 'flex';
    img.style.display = 'none';
  }
}'''
    html = html[:old_selectVariant.start()] + new_selectVariant + html[old_selectVariant.end():]
    print("✓ selectVariant patched")
else:
    print("⚠ selectVariant not found")

# ─────────────────────────────────────────────────────────────
# 5. Replace lazyLoadScreenPages — use SCREEN_PAGE_MAP
# ─────────────────────────────────────────────────────────────
old_lazy = re.search(
    r'async function lazyLoadScreenPages\(.*?^}',
    html, re.DOTALL | re.MULTILINE
)
if old_lazy:
    new_lazy = '''function lazyLoadScreenPages(sf, pages, si) {
  pages.forEach((pg, pi) => {
    const card = document.querySelector(`.screen-page-card[data-si="${si}"][data-pi="${pi}"]`);
    if (!card) return;
    const img = card.querySelector('.page-thumb');
    if (!img) return;
    const key = sf.file_key + '::' + pg.name;
    const localPath = SCREEN_PAGE_MAP[key];
    if (localPath) {
      img.src = localPath;
      img.style.display = 'block';
      const ph = card.querySelector('.page-thumb-placeholder');
      if (ph) ph.style.display = 'none';
    }
  });
}'''
    html = html[:old_lazy.start()] + new_lazy + html[old_lazy.end():]
    print("✓ lazyLoadScreenPages patched")
else:
    print("⚠ lazyLoadScreenPages not found")

# ─────────────────────────────────────────────────────────────
# 6. Replace loadScreenFrames — use SCREEN_FRAME_MAP
# ─────────────────────────────────────────────────────────────
old_frames = re.search(
    r'async function loadScreenFrames\(.*?^}',
    html, re.DOTALL | re.MULTILINE
)
if old_frames:
    new_frames = '''function loadScreenFrames(fileKey, frames) {
  frames.forEach((fr, i) => {
    const card = document.querySelector(`.frame-card[data-frame-idx="${i}"]`);
    if (!card) return;
    const img = card.querySelector('.frame-thumb');
    const localPath = SCREEN_FRAME_MAP[fr.id];
    if (img && localPath) {
      img.src = localPath;
      img.style.display = 'block';
      const ph = card.querySelector('.frame-placeholder');
      if (ph) ph.style.display = 'none';
    }
  });
}'''
    html = html[:old_frames.start()] + new_frames + html[old_frames.end():]
    print("✓ loadScreenFrames patched")
else:
    print("⚠ loadScreenFrames not found")

# ─────────────────────────────────────────────────────────────
# 7. Replace loadLightboxFrame — use SCREEN_FRAME_MAP
# ─────────────────────────────────────────────────────────────
old_lb = re.search(
    r'async function loadLightboxFrame\(.*?^}',
    html, re.DOTALL | re.MULTILINE
)
if old_lb:
    new_lb = '''function loadLightboxFrame(fileKey, frames, idx) {
  const frame = frames[idx];
  if (!frame) return;
  const img = document.getElementById('lb-img');
  const spinner = document.getElementById('lb-spinner');
  const figmaLink = document.getElementById('lb-figma-link');
  if (figmaLink) figmaLink.style.display = 'none';
  if (spinner) spinner.style.display = 'none';
  const localPath = SCREEN_FRAME_MAP[frame.id];
  if (img && localPath) {
    img.src = localPath;
    img.style.display = 'block';
  } else if (img) {
    img.alt = 'Image not available';
  }
}'''
    html = html[:old_lb.start()] + new_lb + html[old_lb.end():]
    print("✓ loadLightboxFrame patched")
else:
    print("⚠ loadLightboxFrame not found")

# ─────────────────────────────────────────────────────────────
# 8. Remove remaining figma.com links
# ─────────────────────────────────────────────────────────────
# Remove "open in figma" link generation from renderSet
html = re.sub(
    r"const figmaUrl = `https://www\.figma\.com/design/.*?`;\s*\n.*?figmaUrl.*?\n",
    '',
    html
)

# ─────────────────────────────────────────────────────────────
# 9. Write patched file
# ─────────────────────────────────────────────────────────────
with open(f'{LIB}/index.html', 'w') as f:
    f.write(html)

new_len = len(html)
print(f"\nindex.html: {orig_len:,} → {new_len:,} bytes ({(new_len-orig_len):+,})")
print("\n✅ index.html is now fully offline — no Figma API calls!")

# Verify no TOKEN/api.figma refs remain
remaining = [l for l in html.split('\n') if 'api.figma.com' in l or "X-Figma-Token" in l]
if remaining:
    print(f"\n⚠ Still found {len(remaining)} Figma API references:")
    for r in remaining:
        print(f"  {r.strip()}")
else:
    print("✓ Zero Figma API references in index.html")
