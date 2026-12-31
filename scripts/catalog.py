"""Compile the reusable evidence library offline. Re-run after accepting new evidence."""
from collections import defaultdict
from pathlib import Path
import json
from mechanisms import ROOT,identity,key_for
from inventory import inventory
from rules import bindings
from sync import write

def compile_library():
    rows=inventory()
    decisions=bindings(ROOT)
    previous=json.loads((ROOT/'global-rules.json').read_bytes()) if (ROOT/'global-rules.json').exists() else {}
    if previous.get('checkpoint'):
        raise ValueError('Managed audit catalog. Use the local publish_sync.py preflight instead of replacing approved scopes.')
    db={'version':1,'bindings':dict(previous.get('bindings',{})),'aliases':dict(previous.get('aliases',{})),
        'periods':dict(previous.get('periods',{})),'rules':{},'sharedEvidence':{}}
    # For these entries a concrete award was identified separately from a generic label.
    db['bindings'].update({
        'c0bdcd569ab7b64cc2c6':'JP/famitsu/industry-survey',
        'f0ccbcb7e786739485ce':'KR/ruliweb/main',
        '7a9dfc5e159bc86b6220':'RU/rozetked/audience',
        'cdc8c71f4633c713836f':'GB/goldenjoystickawards/critics',
        '9a0405236e073f8e0b0d':'GB/goldenjoystickawards/critics',
        '41a62d29c9733b15c739':None,'c133eb58a7421e4a645c':None,
        '8f6067a3fad3a2c35274':None,
        '67ca9fa040a8805deefb':None,'467e472978f93c8b6719':None,
    })
    for uid,r in decisions.items():
        if r.get('verified') and identity(rows[uid])=='GB/goldenjoystickawards/main':
            db['bindings'][uid]='GB/goldenjoystickawards/'+('audience' if r['verified']=='player' else 'critics')
    db['aliases'].update({
       'BENELUX/ignbenelux/audience':'NL/ignbenelux/audience',
       'GB/insidergaming/audience':'US/insidergaming/audience',
       'GB/dualshockers/main':'US/dualshockers/main',
       'GB/dualshockers/audience':'US/dualshockers/audience',
       'AE/rozetked/audience':'RU/rozetked/audience',
    })
    db['aliases'].pop('RU/rozetked/audience',None)
    # The 2024 ceremony judged games in the 2023 season. Award-year keys here are season years.
    db['periods']['GB/bafta/main']=[
       {'through':2022,'rule':'GB/bafta/industry-jury','evidence':'https://www.bafta.org/media-centre/press-releases/bafta-games-awards-2024-open-for-entries/'},
       {'from':2023,'rule':'GB/bafta/member-vote','evidence':'https://www.bafta.org/media-centre/press-releases/bafta-games-awards-2024-open-for-entries/'}]
    by_type=defaultdict(list)
    for uid,r in decisions.items():
        if not r.get('verified'):continue
        key=key_for(rows[uid],r['year'],uid,db)
        if not key:raise ValueError('Missing ballot assignment '+uid)
        by_type[key].append(r)
    for key,examples in sorted(by_type.items()):
        categories={r['verified'] for r in examples}
        if len(categories)>1:raise ValueError(f'Conflicting classifications for {key}. Add documented ballot or period mappings.')
        # A shared evergreen source does not prove separate annual verifications.
        sites=defaultdict(list)
        for x in examples:sites[(x['evidence'],x['quote'])].append(x)
        for site,same in sites.items():
            if len(set(x['year'] for x in same))<2:continue
            keeper=max(same,key=lambda x:(x['year'],x['id']))
            for x in same:
                if x!=keeper:db['sharedEvidence'][x['id']]=keeper['id']
        candidates=[x for x in examples if x['id'] not in db['sharedEvidence']]
        oldid=previous.get('rules',{}).get(key,{}).get('sourceId')
        r=max(candidates,key=lambda x:(x['id']==oldid,x['confidence']=='high',x['year'],x['id']))
        fields={k:r.get(k) for k in ('outlet','award','year','voters','method','weight','basis','quote','evidence','checked','confidence')}
        fields.update(sourceSummary=r['summary'],category=r['verified'],sourceId=r['id'],directIds=sorted(x['id'] for x in candidates),
                      summary='沿用同一机构同一评选类型的规则。评选人员和方式来自所列依据，未单独核实本届。')
        db['rules'][key]=fields
    if set(previous.get('rules',{}))-set(db['rules']):raise ValueError('A previously approved rule disappeared')
    write(ROOT/'global-rules.json',db)
    return db

if __name__=='__main__':
    db=compile_library()
    print('registered',len(db['rules']),'mechanisms, cross-year reused evidence',len(db['sharedEvidence']))
