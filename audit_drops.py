"""Reproduce Genshin aggregates from the public study CSV. No network access."""
from collections import Counter
import csv
import sys
import farming as model

keys=model.names['gi']
labels={'CR':'CRIT Rate','CD':'CRIT DMG','ER':'Energy Recharge','EM':'Elemental Mastery',
        'Heal':'Healing Bonus','Phys%':'Physical DMG','Ele%':'Element'}
slots=['Flower','Feather','Sands','Goblet','Circlet']

def audit(path):
    main=[Counter() for _ in slots]
    subs=Counter()
    starts=Counter()
    with open(path,encoding='utf-8-sig',newline='') as f:
        for r in csv.reader(f):
            if len(r)<11 or r[2]!='5' or r[10]!='Valid':continue
            main[slots.index(r[1])][labels.get(r[3],r[3])]+=1
            stats=[labels.get(k,k) for k in r[4:8] if k]
            if not stats:continue
            if len(stats) not in (3,4) or len(set(stats))!=len(stats) or not set(stats)<=set(keys):
                raise ValueError('Check source schema and line counts')
            subs.update(stats)
            starts[len(stats)]+=1
    print('Main stats by slot',main)
    print('Substat lines',subs,'Starting lines',starts)
    return (main==model.main_counts['gi'] and [subs[k] for k in keys]==model.lines['gi']
            and starts=={3:1373,4:373})

if __name__=='__main__':
    if not audit(sys.argv[1]):sys.exit('Different snapshot. Review before updating the model.')
    print('Published aggregates match.')
