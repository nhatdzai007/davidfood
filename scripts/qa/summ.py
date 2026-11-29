import json, sys, os
OUT = os.path.dirname(os.path.abspath(__file__))
for role in sys.argv[1:]:
    r = json.load(open(f'{OUT}/crawl_{role}.json', encoding='utf-8'))
    print(f'===== {role}: {len(r["desktop"])} pages')
    for mode in ('desktop', 'mobile'):
        for x in r[mode]:
            probs = []
            if x.get('status') != 200: probs.append(f"status={x.get('status')} final={x.get('final')}")
            for k in ('console', 'broken', 'artifacts', 'empty_buttons', 'dup_ids'):
                if x.get(k): probs.append(f'{k}={x[k]}')
            if x.get('artifact_ctx'): probs.append(f"ctx={x['artifact_ctx']}")
            if (x.get('overflow') or 0) > 1: probs.append(f"overflow={x['overflow']}")
            if x.get('wide'): probs.append(f"wide={x['wide']}")
            if x.get('noalt'): probs.append(f"noalt={x['noalt']}")
            if x.get('h1') not in (1, None): probs.append(f"h1={x['h1']}")
            if probs:
                print(f'[{mode}] {x["url"]}: ' + ' ; '.join(probs))
