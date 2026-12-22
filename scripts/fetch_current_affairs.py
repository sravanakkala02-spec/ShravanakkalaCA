#!/usr/bin/env python3
"""Fetch exam-relevant headlines from public RSS feeds and publish JSON for GitHub Pages.
No API key required. This collects source-linked headlines/summaries; it does not claim
that an AI has independently verified or generated exam-standard explanations.
"""
import json, re, time, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'current-affairs.json'
UA = 'Mozilla/5.0 (compatible; TGPSCStudyHub/1.0; +https://github.com/)'

# Explicit coverage for the three requested regions plus major exam-relevant themes.
# Google News RSS is used as a free aggregator; the publisher link is retained for verification.
QUERIES = [
    ('Telangana', 'Telangana state government policy schemes budget irrigation agriculture infrastructure districts'),
    ('Telangana', 'site:telangana.gov.in Telangana government latest news'),
    ('India', 'India central government cabinet parliament Supreme Court policy scheme PIB'),
    ('India', 'India national current affairs governance education health agriculture infrastructure'),
    ('World', 'world international current affairs UN geopolitics diplomacy conflict treaty elections'),
    ('World', 'global economy world leaders international organisations climate summit science'),
    ('Economy & Banking', 'India RBI monetary policy banking finance inflation GDP budget economy'),
    ('Science & Technology', 'India ISRO space science technology AI digital technology research'),
    ('Environment', 'India environment climate change biodiversity pollution disaster management'),
    ('Sports & Awards', 'India international sports awards appointments important days current affairs'),
]


def clean(s):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', s or '')).strip()

def fetch(url):
    req=urllib.request.Request(url,headers={'User-Agent':UA})
    with urllib.request.urlopen(req,timeout=25) as r: return r.read()

def parse_feed(xml_bytes, category):
    root=ET.fromstring(xml_bytes)
    found=[]
    # RSS 2.0 and Atom
    for node in root.findall('.//item'):
        title=clean(node.findtext('title'))
        link=clean(node.findtext('link'))
        desc=clean(node.findtext('description'))
        pub=clean(node.findtext('pubDate'))
        source=clean(node.findtext('source')) or urllib.parse.urlparse(link).netloc
        if title and link: found.append((title,link,desc,pub,source,category))
    ns={'a':'http://www.w3.org/2005/Atom'}
    for node in root.findall('.//a:entry',ns):
        title=clean(node.findtext('a:title',default='',namespaces=ns))
        linknode=node.find('a:link',ns)
        link=linknode.attrib.get('href','') if linknode is not None else ''
        desc=clean(node.findtext('a:summary',default='',namespaces=ns) or node.findtext('a:content',default='',namespaces=ns))
        pub=clean(node.findtext('a:published',default='',namespaces=ns) or node.findtext('a:updated',default='',namespaces=ns))
        source=urllib.parse.urlparse(link).netloc
        if title and link: found.append((title,link,desc,pub,source,category))
    return found

all_items=[]
for category, query in QUERIES:
    rss='https://news.google.com/rss/search?q='+urllib.parse.quote(query+' when:7d')+'&hl=en-IN&gl=IN&ceid=IN:en'
    try:
        all_items.extend(parse_feed(fetch(rss),category))
    except Exception as e:
        print('Feed failed:',category, str(e)[:180])
    time.sleep(0.4)

seen=set(); items=[]
for title,link,summary,pub,source,category in all_items:
    key=link.split('&')[0]
    if key in seen: continue
    seen.add(key)
    # Google News often provides a publisher in source field; retain original link.
    items.append({'category':category,'title':title[:300],'summary':summary[:900],
                  'published':pub[:100],'source':source[:120],'link':link})
# Keep a manageable, recent set; source feeds already use a 7-day query.
items=items[:150]
OUT.parent.mkdir(parents=True,exist_ok=True)
payload={'updated_at':datetime.now(timezone.utc).isoformat(),'timezone':'Asia/Kolkata','items':items,
         'notice':'Automatically collected RSS headlines and snippets, not independently verified editorial notes. Verify facts at the linked original publisher.'}
OUT.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
print(f'Wrote {len(items)} items to {OUT}')
