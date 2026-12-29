"""Read Shopify again and compare every published description with the supplied Atlas CSV."""
from catalog_admin.cli import _client
from catalog_admin.csv_io import read_csv
from pathlib import Path
import csv,os,sys,re,html,textwrap
from urllib.parse import urlparse
os.umask(0o077)
file=Path(sys.argv[1])
rows=read_csv(file)
ids=[r['shopify_product_id'] for r in rows]
assert ids and len(set(ids))==len(ids)<=100
query='''query VerifyPublishedProducts($ids:[ID!]!){
  nodes(ids:$ids) { ... on Product {id title descriptionHtml status onlineStoreUrl updatedAt} }
}'''
def plain(s):
    return ' '.join(html.unescape(re.sub('<[^>]*>',' ',s)).split())
def normal(s):
    return re.sub(r'>\s+<','><',s.strip())
print('Reading the published products from Shopify ...',flush=True)
with _client() as client:
    found=client.execute(query,{'ids':ids})['nodes']
live={p['id']:p for p in found if p}
n=len(ids)
assert len(live)==n
web={urlparse(p['onlineStoreUrl']).hostname for p in live.values() if p['onlineStoreUrl']}
assert len(web)==1
print()
print('Live Shopify catalogue    '+next(iter(web)))
checks={
    'descriptions match the approved CSV':lambda p,r:normal(p['descriptionHtml'])==normal(r['description_html']),
    'titles unchanged':lambda p,r:p['title']==r['title'],
    'products published on the online store':lambda p,r:p['onlineStoreUrl'] and p['status']=='ACTIVE',
    'records updated since the export':lambda p,r:p['updatedAt']!=r['shopify_updated_at']
}
ok=True
for name,check in checks.items():
    count=sum(bool(check(live[r['shopify_product_id']],r)) for r in rows)
    print(f'  {count}/{n}  {name}')
    if count!=n: ok=False
for idx in dict.fromkeys([0,min(2,len(ids)-1),len(ids)-1]):
    product=live[ids[idx]]
    first=re.split(r'(?<=\.)\s',plain(product['descriptionHtml']))[0]
    print()
    print(product['title'])
    print(textwrap.fill(first, min(95,os.get_terminal_size().columns-2) if sys.stdout.isatty() else 95))
if not ok:
    sys.exit('Review required. One or more live records differ from the export or the approved CSV.')
out=Path(__file__).resolve().parent / 'output' / 'shopify-verified.csv'
out.parent.mkdir(parents=True,exist_ok=True)
with out.open('w',encoding='utf-8-sig',newline='') as target:
    w=csv.writer(target)
    w.writerow(['Product','Live description','Storefront','Updated (UTC)'])
    for k in ids:
        p=live[k]
        w.writerow([p['title'],plain(p['descriptionHtml']),p['onlineStoreUrl'],p['updatedAt']])
print('\nSaved',out)
