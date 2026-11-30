"""Build local summaries of Nova Scotia's Abandoned Mine Openings Database."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from html import escape
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urljoin, urlsplit
from urllib.request import urlopen, Request
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'https://novascotia.ca/natr/meb/download/dp010.asp'
BASE = 'https://coolcode.ca/coalbelow/'
FIELDS = ['ShaftID','County','S_Location','Opening_ty','Commodity','Degree_Haz']


def source(url):
    with urlopen(Request(url, headers={'User-Agent':'CoolCode Coal Below (+https://coolcode.ca/coalbelow/)'}),timeout=90) as response:
        return response.read()


def refresh(archive=None):
    landing = source(SOURCE).decode('utf-8', errors='replace')
    edition = re.search(r'DP ME 10, Version (\d+), (20\d\d)', landing, re.I)
    listing = source(urljoin(SOURCE,'dp010dds.asp')).decode('utf-8', errors='replace')
    match = re.search(r'href\s*=\s*"([^"]*/dp010[^"]*\.zip)"',listing,re.I)
    if not edition or not match:
        raise ValueError('Missing provincial edition or archive')
    url = urljoin(SOURCE,match[1])
    if urlsplit(url).netloc != 'novascotia.ca' or urlsplit(url).scheme != 'https':
        raise ValueError('Unexpected provincial download')
    binary = archive.read_bytes() if archive else source(url)
    with TemporaryDirectory() as tmp, ZipFile(BytesIO(binary)) as z:
        shp = [n for n in z.namelist() if n.lower().endswith('.shp')]
        if len(shp) != 1:
            raise ValueError('Review new provincial layers')
        basename = shp[0][:-4]
        for suffix in ['.shp','.shx','.dbf','.prj']:
            (Path(tmp)/('input'+suffix)).write_bytes(z.read(basename+suffix))
        features = json.loads(subprocess.check_output(['ogr2ogr','-f','GeoJSON','/vsistdout/',str(Path(tmp)/'input.shp'),
            '-t_srs','EPSG:4326','-select',','.join(FIELDS)]))['features']
    counties = defaultdict(lambda: defaultdict(list))
    ids = set()
    for feature in features:
        p = feature['properties']
        ident = p['ShaftID']
        if not ident or ident in ids or not p['County']:
            raise ValueError('Incomplete or repeated opening ID')
        ids.add(ident)
        county, area = p['County'].strip().title(), (p['S_Location'] or 'Unspecified').strip().title()
        counties[county][area].append({k:(p[k] or 'Unspecified').strip().title() for k in FIELDS[3:]})
    series = {}
    for county, areas in sorted(counties.items()):
        series[county] = []
        for area, items in sorted(areas.items()):
            series[county].append(dict(area=area, count=len(items), types=dict(Counter(i['Opening_ty'] for i in items)),
                                       commodities=dict(Counter(i['Commodity'] for i in items)), ratings=dict(Counter(i['Degree_Haz'] for i in items))))
    if not ids or len(series)<2:
        raise ValueError('Incomplete provincial data')
    dest = ROOT/'web/data/openings.json'
    output = dict(checked_at=datetime.now(timezone.utc).date().isoformat(), edition=f'Version {edition[1]} ({edition[2]})',
                  archive=url, source=SOURCE, count=len(ids), counties=series)
    temp = dest.with_suffix('.tmp')
    temp.write_text(json.dumps(output,ensure_ascii=False,separators=(',',':'))+'\n')
    temp.replace(dest)
    print(f'{len(ids):,} openings in {len(series)} counties')


def slug(county):
    return county.lower().replace(' ','-')


def render(stage):
    data=json.loads((stage/'data/openings.json').read_text())
    summary = {key: data[key] for key in ['checked_at', 'count', 'edition']}
    (stage / "data/openings-status.json").write_text(json.dumps(summary, indent=2) + "\n")
    counties=data['counties']
    routes=['openings/'] + [f'openings/{slug(c)}/' for c in counties]
    for county,route in zip([None,*counties],routes):
        root = '../' * route.count('/')
        links=' · '.join(f'<a href="{root}openings/{slug(c)}/">{escape(c)}</a>' for c in counties)
        groups={county:counties[county]} if county else counties
        count=sum(r['count'] for areas in groups.values() for r in areas)
        title='Recorded abandoned mine openings in '+(county+' County' if county else 'Nova Scotia')
        desc=f'The Nova Scotia inventory records {count:,} abandoned mine openings in '+(county+' County.' if county else f'{len(counties)} counties.')
        rows=[]
        for c,areas in groups.items():
            for r in areas:
                kinds=', '.join(f'{k} ({n})' for k,n in sorted(r['types'].items(),key=lambda x:(-x[1],x[0])))
                commodities=', '.join(f'{k} ({n})' for k,n in sorted(r['commodities'].items(),key=lambda pair:(-pair[1],pair[0])))
                rows.append((r['count'],c,r['area'],kinds,commodities))
        body=''.join(f'<tr><th scope="row">{escape(a)}</th><td>{escape(c)}</td><td>{n:,}</td><td>{escape(k)}</td><td>{escape(m)}</td></tr>' for n,c,a,k,m in sorted(rows,key=lambda x:(-x[0],x[1],x[2])))
        doc=f'''<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · CoolCode</title><meta name="description" content="{escape(desc)}"><link rel="canonical" href="{BASE}{route}"><link rel="stylesheet" href="{root}openings.css"></head>
<body><nav><a href="{root}">Coal Below</a> · <a href="https://coolcode.ca/">CoolCode.ca</a></nav><main><h1>{escape(title)}</h1><p class="lead">{escape(desc)}</p>
<p data-coolcode-commitments><small>No CoolCode account · No ads · Searches stay on this device</small></p><p>Digital Product ME 10 · {escape(data['edition'])} · Checked {data['checked_at']}</p>
<nav aria-label="Counties"><a href="{root}openings/">All counties</a> · {links}</nav>
<h2>Openings by recorded locality</h2><label>Search locality, county, opening type or commodity <input type="search" id="search" placeholder="e.g. Springhill shaft coal"></label>
<p id="status" role="status">{len(rows)} localities</p><div class="scroll"><table><thead><tr><th>Locality</th><th>County</th><th>Openings</th><th>Opening types</th><th>Commodities</th></tr></thead><tbody>{body}</tbody></table></div>
<h2>Reading the inventory</h2><p>Each opening has a separate provincial identifier. A single mine can have several shafts, pits or other openings. Locality names follow the inventory. Opening-type and commodity counts describe each locality separately. A locality that matches two terms may contain different openings for each term.</p>
<p>The provincial locations are approximate and the inventory is incomplete. Use the <a href="{SOURCE}">Nova Scotia Geological Survey source and provincial map</a> for official records. Treat known and unmarked abandoned workings as hazards. These summaries cannot establish that a property is safe.</p>
<p><a href="{root}">Compare original coal seams and underground workings</a> · <a href="{root}data/openings.json">Download locality summaries</a> · <a href="https://novascotia.ca/opendata/licence.asp">Nova Scotia Open Government Licence</a></p></main>
<script src="{root}openings.js" defer></script></body></html>'''
        dest=stage/route
        dest.mkdir(parents=True,exist_ok=True)
        (dest/'index.html').write_text(doc)
    (stage/'sitemap.xml').write_text('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join(f'<url><loc>{BASE}{r}</loc></url>' for r in ['',*routes])+'</urlset>\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,help='Local copy of the current provincial archive')
    refresh(parser.parse_args().archive)
