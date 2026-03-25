#!/usr/bin/env python3
"""
Build organized component library JSON:
Component Type → Component Sets → Variants
"""
import json, re
from pathlib import Path

OUTPUT_DIR = Path(__file__).parent

# ── Component Type mapping (page name → category) ──
TYPE_MAP = {
    # Buttons
    'buttons': 'Buttons',
    'button groups': 'Buttons',
    'button': 'Buttons',
    'close button': 'Buttons',
    # Inputs
    'inputs': 'Inputs',
    'input': 'Inputs',
    'numberinput': 'Inputs',
    'number input': 'Inputs',
    'pininput': 'Inputs',
    'pin input': 'Inputs',
    'textarea': 'Inputs',
    'search bar': 'Inputs',
    # Dropdowns & Selects
    'dropdowns': 'Dropdowns & Selects',
    'select': 'Dropdowns & Selects',
    'dropdown': 'Dropdowns & Selects',
    # Form Controls
    'checkboxes': 'Form Controls',
    'checkbox groups': 'Form Controls',
    'checkbox': 'Form Controls',
    'checkbox and radio': 'Form Controls',
    'radio': 'Form Controls',
    'toggles': 'Form Controls',
    'toggle': 'Form Controls',
    'switch': 'Form Controls',
    'sliders': 'Form Controls',
    'slider': 'Form Controls',
    'file upload': 'Form Controls',
    # Date & Calendar
    'date pickers': 'Date & Calendar',
    'date picker': 'Date & Calendar',
    # Tables
    'tables': 'Tables',
    'table': 'Tables',
    # Modals & Overlays
    'modals': 'Modals & Overlays',
    'modal': 'Modals & Overlays',
    'slideout menus': 'Modals & Overlays',
    'tooltips': 'Modals & Overlays',
    'tooltip': 'Modals & Overlays',
    # Tabs & Navigation
    'tabs': 'Tabs',
    'tab': 'Tabs',
    # Navigation
    'application navigation': 'Navigation',
    'navigation': 'Navigation',
    'header navigation': 'Navigation',
    'header': 'Navigation',
    'sidebar': 'Navigation',
    'menu': 'Navigation',
    'breadcrumbs': 'Navigation',
    'breadcrumb': 'Navigation',
    # Badges & Tags
    'badges': 'Badges & Tags',
    'badge': 'Badges & Tags',
    'chips/tags': 'Badges & Tags',
    'tags': 'Badges & Tags',
    'tag': 'Badges & Tags',
    # Alerts & Notifications
    'alerts & notifications': 'Alerts & Notifications',
    'alerts': 'Alerts & Notifications',
    'alert': 'Alerts & Notifications',
    # Progress & Loading
    'progress indicators': 'Progress & Loading',
    'progress': 'Progress & Loading',
    'loading indicators': 'Progress & Loading',
    'loading': 'Progress & Loading',
    'skeleton': 'Progress & Loading',
    'progress steps': 'Progress & Loading',
    'stepper': 'Progress & Loading',
    # Charts & Metrics
    'charts': 'Charts & Metrics',
    'metrics': 'Charts & Metrics',
    'metrics sections': 'Charts & Metrics',
    'stat': 'Charts & Metrics',
    # Cards
    'card headers': 'Cards',
    'card': 'Cards',
    # Pagination
    'pagination': 'Pagination',
    # Messaging & Activity
    'messaging': 'Messaging',
    'activity feeds': 'Messaging',
    # Section Headers/Footers
    'section headers': 'Layout Elements',
    'section footers': 'Layout Elements',
    'content dividers': 'Layout Elements',
    'inline ctas': 'Layout Elements',
    'empty states': 'Layout Elements',
    'code snippets': 'Layout Elements',
    # Foundations
    'colors': 'Foundations',
    'typography': 'Foundations',
    'spacing, radius & grids': 'Foundations',
    'spacing': 'Foundations',
    'effect styles': 'Foundations',
    'logos': 'Foundations',
    'brand identity': 'Foundations',
    'theme': 'Foundations',
    # Icons
    'misc icons': 'Icons',
    'icons': 'Icons',
    # Avatars & Media
    'avatar': 'Avatars & Media',
    'avatars': 'Avatars & Media',
    'image': 'Avatars & Media',
    'background elements': 'Avatars & Media',
    # Accordion/Disclosure
    'accordion': 'Accordions',
    # Kbd
    'kbd': 'Layout Elements',
}

CATEGORY_ICONS = {
    'Buttons': '🔘',
    'Inputs': '✏️',
    'Dropdowns & Selects': '⬇️',
    'Form Controls': '☑️',
    'Date & Calendar': '📅',
    'Tables': '📊',
    'Modals & Overlays': '🪟',
    'Tabs': '📑',
    'Navigation': '🧭',
    'Badges & Tags': '🏷️',
    'Alerts & Notifications': '🔔',
    'Progress & Loading': '⏳',
    'Charts & Metrics': '📈',
    'Cards': '🃏',
    'Pagination': '📄',
    'Messaging': '💬',
    'Layout Elements': '🧩',
    'Foundations': '🎨',
    'Icons': '✨',
    'Avatars & Media': '🖼️',
    'Accordions': '📂',
}

def clean_page_name(name):
    return re.sub(r'^[❖↳\s]+', '', name).strip()

def get_category(page_name):
    lower = clean_page_name(page_name).lower()
    for key, cat in TYPE_MAP.items():
        if key in lower or lower in key:
            return cat
    return 'Other'

def parse_variant_name(name):
    """Parse variant property string into readable label"""
    # "Type=Primary, Size=lg, Icon=None" → show as-is but shorter
    parts = []
    for part in name.split(','):
        part = part.strip()
        if '=' in part:
            k, v = part.split('=', 1)
            parts.append(v.strip())
        else:
            parts.append(part)
    return ', '.join(parts[:3])  # max 3 properties shown

# Load raw components
with open(OUTPUT_DIR / 'data' / 'components_raw.json') as f:
    raw = json.load(f)

# ── Organize into categories ──
categories = {}  # cat_name → list of component sets

for file_name, file_data in raw.items():
    file_key = file_data['file_key']
    for cs in file_data['component_sets']:
        page = cs['page']
        category = get_category(page)

        if category not in categories:
            categories[category] = []

        # Check if this component set already exists (by set_name)
        existing = next((c for c in categories[category]
                        if c['set_name'] == cs['set_name'] and c['file_key'] == file_key), None)

        if existing is None:
            # Map variant names to readable labels
            variants = []
            for v in cs['variants']:
                variants.append({
                    'id': v['id'],
                    'name': v['name'],
                    'label': parse_variant_name(v['name'])
                })

            categories[category].append({
                'set_name': cs['set_name'],
                'page': clean_page_name(page),
                'file_key': file_key,
                'file_name': file_name,
                'set_node_id': cs['set_node_id'],
                'variant_count': len(cs['variants']),
                'variants': variants
            })

# Sort categories and component sets
sorted_cats = {}
priority = [
    'Buttons', 'Inputs', 'Dropdowns & Selects', 'Form Controls',
    'Tables', 'Tabs', 'Modals & Overlays', 'Navigation',
    'Badges & Tags', 'Alerts & Notifications', 'Cards', 'Charts & Metrics',
    'Date & Calendar', 'Progress & Loading', 'Pagination', 'Messaging',
    'Avatars & Media', 'Icons', 'Layout Elements', 'Foundations', 'Accordions', 'Other'
]

for cat in priority:
    if cat in categories:
        sets = sorted(categories[cat], key=lambda x: x['set_name'])
        sorted_cats[cat] = {
            'icon': CATEGORY_ICONS.get(cat, '📦'),
            'count': sum(s['variant_count'] for s in sets),
            'set_count': len(sets),
            'sets': sets
        }

# Add any remaining cats not in priority
for cat, data in categories.items():
    if cat not in sorted_cats:
        sets = sorted(data, key=lambda x: x['set_name'])
        sorted_cats[cat] = {
            'icon': CATEGORY_ICONS.get(cat, '📦'),
            'count': sum(s['variant_count'] for s in sets),
            'set_count': len(sets),
            'sets': sets
        }

# Also include screen files from existing manifest
with open(OUTPUT_DIR / 'data' / 'manifest.json') as f:
    manifest = json.load(f)

SCREEN_FILES = {
    'Global Order Tracker V1', 'Inventory', 'Order Creation',
    'Tableau Reports', 'Visual Design Production', 'Visual Design WIP',
    'Administration'
}
screens = []
for file_entry in manifest:
    if file_entry['name'] in SCREEN_FILES:
        screens.append({
            'file_key': file_entry['key'],
            'file_name': file_entry['name'],
            'pages': [
                {
                    'name': p['name'],
                    'id': p['id'],
                    'frame_count': len(p['frames']),
                    'frames': p['frames']
                }
                for p in file_entry['pages']
            ]
        })

# Final output
output = {
    'components': sorted_cats,
    'screens': screens,
    'stats': {
        'categories': len(sorted_cats),
        'component_sets': sum(d['set_count'] for d in sorted_cats.values()),
        'total_variants': sum(d['count'] for d in sorted_cats.values()),
        'screen_files': len(screens),
    }
}

out_path = OUTPUT_DIR / 'data' / 'components.json'
with open(out_path, 'w', encoding='utf-8') as f:
    json.dump(output, f, indent=2, ensure_ascii=False)

print(f"✅ Component library built!")
print(f"   Categories: {output['stats']['categories']}")
print(f"   Component sets: {output['stats']['component_sets']}")
print(f"   Total variants: {output['stats']['total_variants']}")
print(f"   Screen files: {output['stats']['screen_files']}")
print()
for cat, data in sorted_cats.items():
    print(f"  {data['icon']} {cat}: {data['set_count']} sets, {data['count']} variants")
