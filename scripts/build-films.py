"""Refresh the no-JavaScript gallery from the verified public manifest. No network calls."""
from pathlib import Path
import collections,datetime,hashlib,html,json,re

root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'films.json').read_text(encoding='utf-8'))
videos=manifest['videos']
ACCOUNTS={'thetruegentile':'Gentile Nembahe','truepilgrimm':'Pilgrim’s Nest'}
assert videos and len({v['id'] for v in videos})==len(videos), 'Expected unique verified videos'
counts=collections.Counter(v['handle'] for v in videos)
assert set(counts)==set(ACCOUNTS), 'Unexpected account set'
published=[datetime.datetime.fromisoformat(v['published']) for v in videos]
assert published==sorted(published,reverse=True), 'Videos must stay newest first'
def still_sizes(width,height):
    # portfolio.css: wrap min(1200px,100vw - 96px), or 100vw - 32px at <=600.
    # 1/2/3 columns at 600/900px, 20px gaps; card padding 22/24px + 1px border.
    # B is the still's border-box width. Its content is (B-2) x (9*B/16-2).
    # Contain paints min(B-2, (9*B/16-2)*width/height), not the full img element.
    ratio=width/height
    def fluid(vw,offset):
        return f'min(calc({vw:.2f}vw - {offset+2:.2f}px), calc({vw*9/16*ratio:.2f}vw - {(offset*9/16+2)*ratio:.2f}px))'
    capped=min((1200-40)/3-52,(((1200-40)/3-50)*9/16-2)*ratio)
    return f'(max-width: 600px) {fluid(100,78)}, (max-width: 900px) {fluid(50,108)}, (max-width: 1296px) {fluid(100/3,286/3)}, {capped:.2f}px'

cards=[]
for index,v in enumerate(videos):
    assert all(v.get(k) for k in ['publicAccessVerified','dateVerified','videoVerified','ownerVerified']), 'Unverified video'
    assert re.fullmatch(r'\d{19}',v['id']), 'Invalid video ID'
    assert v['url']==f"https://www.tiktok.com/@{v['handle']}/video/{v['id']}", 'Unexpected owner URL'
    still=v['still']
    assert still['src']==f"assets/film-stills/{v['id']}.webp", 'Still must belong to this video ID'
    asset=root/still['src']
    assert asset.is_file(), 'Missing local still'
    assert hashlib.sha256(asset.read_bytes()).hexdigest()==still['sha256'], 'Still content changed without verification'
    assert all(type(still[key]) is int and 0<still[key]<=960 for key in ['width','height']), 'Invalid still dimensions'
    variant=still.get('variant')
    if 'variant' in still:
        assert isinstance(variant,dict), 'Invalid still variant'
        assert variant['src']==f"assets/film-stills-640/{v['id']}.webp", 'Variant must belong to this video ID'
        variant_asset=root/variant['src']
        assert variant_asset.is_file(), 'Missing local still variant'
        assert hashlib.sha256(variant_asset.read_bytes()).hexdigest()==variant['sha256'], 'Variant content changed without verification'
        assert all(type(variant[key]) is int and 0<variant[key]<=640 for key in ['width','height']), 'Invalid variant dimensions'
    assert isinstance(still['alt'],str) and still['alt'].strip(), 'Missing still description'
    source=still['source']
    assert source['videoId']==v['id'] and source['url']==v['url'], 'Still provenance mismatch'
    assert source['type'] in ['public-video-selected-cover','public-video-origin-cover','public-video-cover','public-video-preview-frame','public-video-frame','blank-cover-placeholder'], 'Unsupported still source'
    assert re.fullmatch(r'[a-f0-9]{64}',source['originalSha256']), 'Missing source fingerprint'
    if source['type']=='public-video-frame':
        assert 0<=source['frameTimestampSeconds']<=float(v['duration'])+1, 'Invalid frame timestamp'
    author=ACCOUNTS[v['handle']]
    title=re.split(r'\s#',v['title'],maxsplit=1)[0].strip() or 'Video by '+author
    title=title[:157]+'…' if len(title)>160 else title
    date=datetime.datetime.fromisoformat(v['published'])
    date_label=f'{date.day} {date:%B %Y}'
    duration=f"{int(v['duration'])//60}:{int(v['duration'])%60:02d}"
    loading='eager' if index<3 else 'lazy'
    backdrop_priority=' fetchpriority="low"' if index<3 else ''
    image_priority=' fetchpriority="high"' if index<3 else ''
    needs_backdrop=(still['width']/still['height'])<1.7
    image_attrs=f'src="{still["src"]}" width="{still["width"]}" height="{still["height"]}" loading="{loading}" decoding="async"'
    backdrop_attrs=image_attrs.replace(f'src="{still["src"]}"',f'src="{variant["src"]}"') if variant else image_attrs
    backdrop_html=f'<img class="film-still-backdrop" {backdrop_attrs}{backdrop_priority} alt="" aria-hidden="true">' if needs_backdrop else ''
    if variant:
        image_attrs+=f' srcset="{variant["src"]} {variant["width"]}w, {still["src"]} {still["width"]}w" sizes="{still_sizes(still["width"],still["height"])}"'
    cards.append(f'''<article class="film-card" data-account="{v['handle']}" data-year="{date.year}" data-video-id="{v['id']}"><div class="film-still"><span class="film-still-fallback" aria-hidden="true">Still unavailable<br>Watch on TikTok below</span>{backdrop_html}<img class="film-still-image" {image_attrs}{image_priority} alt="{html.escape(still['alt'],quote=True)}"></div><p class="film-author">{author}</p><h2>{html.escape(title)}</h2><time datetime="{date.date().isoformat()}">{date_label} · {duration}</time><a class="gold-link" href="{v['url']}" target="_blank" rel="noopener noreferrer" aria-label="Watch on TikTok: {html.escape(title,quote=True)}">Watch on TikTok <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h15m-6-6 6 6-6 6"/></svg></a></article>''')
page_path=root/'films.html'
page_bytes=page_path.read_bytes()
page_newline='\r\n' if b'\r\n' in page_bytes else '\n'
page=page_bytes.decode('utf-8').replace('\r\n','\n')
years=sorted({datetime.datetime.fromisoformat(v['published']).year for v in videos},reverse=True)
year_options=''.join(['<option value="all">All years</option>']+[f'<option value="{y}">{y}</option>' for y in years])
assert page.count('<!-- years:start -->')==1 and page.count('<!-- years:end -->')==1
page=re.sub(r'<!-- years:start -->.*?<!-- years:end -->',lambda _: f'<!-- years:start -->{year_options}<!-- years:end -->',page,flags=re.S)
verified=datetime.date.fromisoformat(manifest['verifiedAt'])
verified_label=f'{verified.day} {verified:%B %Y}'
per_account=' · '.join(f'{counts[handle]} from {name}' for handle,name in ACCOUNTS.items())
count_label=f'{len(videos)} videos · {per_account} · verified {verified_label}'
page=re.sub(r'<p class="film-count"[^>]*>.*?</p>',lambda _: f'<p class="film-count" role="status" data-verified-label="{verified_label}">{html.escape(count_label)}</p>',page)
jsonld_obj={
    '@context':'https://schema.org',
    '@type':'CollectionPage',
    'name':'Films — Pilgrim’s Nest',
    'url':'https://pilgrimsnest.org/films.html',
    'description':'Short AI films, stories and videos from Pilgrim’s Nest and Gentile Nembahe.',
    'image':'https://pilgrimsnest.org/assets/og-card.jpg',
    'dateModified':manifest['verifiedAt'],
    'creator':[
        {'@type':'Person','name':'Pilgrim’s Nest','sameAs':'https://www.tiktok.com/@truepilgrimm'},
        {'@type':'Person','name':'Gentile Nembahe','sameAs':'https://www.tiktok.com/@thetruegentile'},
    ],
    'mainEntity':{'@type':'ItemList','numberOfItems':len(videos)},
}
jsonld_str=json.dumps(jsonld_obj,ensure_ascii=False,separators=(',',':')).replace('</',r'<\/')
assert page.count('<!-- jsonld:start -->')==1 and page.count('<!-- jsonld:end -->')==1
page=re.sub(r'<!-- jsonld:start -->.*?<!-- jsonld:end -->',lambda _: f'<!-- jsonld:start --><script type="application/ld+json">{jsonld_str}</script><!-- jsonld:end -->',page,flags=re.S)
assert page.count('<!-- films:start -->')==1 and page.count('<!-- films:end -->')==1
page=re.sub(r'<!-- films:start -->.*?<!-- films:end -->',lambda _: '<!-- films:start -->\n'+'\n'.join(cards)+'\n<!-- films:end -->',page,flags=re.S)
page_path.write_bytes(page.replace('\n',page_newline).encode('utf-8'))
print(f'Built {len(videos)} static video cards with verified local stills from films.json')
