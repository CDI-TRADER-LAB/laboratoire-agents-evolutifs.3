import csv,json,math,hashlib
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
R=Path('CDI-02-P1-resultats')
ACTIONS=('observation','analysis','construction')
AGENTS=('Explorateur','Analyste','Constructeur')
CONDS=('isoles','communication_temporaire','memoire_partagee')
seeds=range(101,121)
rows=list(csv.DictReader((R/'missions.csv').open()))
def n(r,k): return int(r[k])
def f(r,k): return float(r[k])
idx={(n(r,'seed'),r['condition'],n(r,'mission')):r for r in rows}
assert len(rows)==len(idx)==1800
counts=Counter(); changed_by_agent=Counter(); changed_by_mission=Counter(); changed_by_seed=Counter()
expected_delta=[]; altered_events=[]
totals=defaultdict(Counter)
for seed in seeds:
    all_events=[json.loads(line) for line in (R/f'seed-{seed}'/'events.jsonl').open()]
    assert len(all_events)==8100
    potential={}
    per_mission=defaultdict(list)
    for i,e in enumerate(all_events):
        c=CONDS[i//2700]; j=i%2700; m=j//90+1; t=j%90//3+1; a=AGENTS[j%3]
        assert (e['seed'], e['condition'], e['mission'], e['turn'],e['agent'])==(seed,c,m,t,a)
        row=idx[seed,c,m]; assert e['environment']==row['environment']
        assert e['private_observations_before']==(m-1)*30+t-1
        active=c==CONDS[2] or (c==CONDS[1] and (t-1)%5 in (0,1))
        assert e['channel_open']==active
        expected_shared=(m-1)*90+3*(t-1) if c==CONDS[2] else (3 if c==CONDS[1] and (t-1)%5==1 else 0)
        assert e['shared_observations_before']==expected_shared
        assert math.isclose(e['belief_after'],e['belief_before']+.08*(e['reward']-e['belief_before']),abs_tol=1e-12)
        key=(m,t,a,e['action']); out=(e['probability'],e['success'],e['reward'],e['contribution'])
        if key in potential: assert out==potential[key]
        potential[key]=out
        per_mission[c,m].append(e)
        if e['action']!=e['local_action']:
            assert not e['exploratory'] and e['channel_open']
            changed_by_agent[a]+=1; changed_by_mission[m]+=1; changed_by_seed[seed]+=1
            expected_delta.append(e['expected_delta'])
            altered_events.append(e)
    for (c,m),ev in per_mission.items():
        row=idx[seed,c,m]; assert len(ev)==90
        successes=sum(e['success'] for e in ev)
        changes=[e for e in ev if e['action']!=e['local_action']]
        expected={'successes':successes,'failures':90-successes,
             'collective_exposures':sum(e['channel_open'] for e in ev),'influenced_actions':len(changes),
             'positive_transfers':sum(e['expected_delta']>.02 for e in changes),
             'negative_transfers':sum(e['expected_delta']<-.02 for e in changes)}
        for k,v in expected.items(): assert n(row,k)==v; totals[c][k]+=v
        assert math.isclose(f(row,'score'),sum(e['contribution'] for e in ev),abs_tol=5.1e-7)
        assert n(row,'successful_rounds')==sum(sum(e['contribution'] for e in ev[i:i+3])>=1.5 for i in range(0,90,3))
        checkpoint=json.loads((R/f'seed-{seed}'/'checkpoints'/c/f'mission-{m:02}.json').read_text())
        assert (checkpoint['condition'],checkpoint['mission'])==(c,m)
        for a,p in checkpoint['private'].items():
            assert sum(p['counts'].values())==30*m
            for action in ACTIONS:
                last=[e for e in ev if e['agent']==a and e['action']==action]
                if last: assert math.isclose(p['values'][action],last[-1]['belief_after'],abs_tol=1e-12)
        if c==CONDS[2]: assert sum(checkpoint['collective']['counts'].values())==90*m
        else: assert checkpoint['collective'] is None
        counts['missions']+=1;counts['actions']+=len(ev);counts['rounds']+=30;counts['checkpoints']+=1
summary={}
for c in CONDS:
    group=[r for r in rows if r['condition']==c]
    data=dict(totals[c]); data['missions']=len(group); data['mean_score']=mean(f(r,'score') for r in group)
    data['success_rate']=data['successes']/(data['successes']+data['failures'])
    data['influence_rate']=data['influenced_actions']/(data['successes']+data['failures'])
    data['mean_first15']=mean(f(r,'score') for r in group if n(r,'mission')<=15)
    data['mean_last15']=mean(f(r,'score') for r in group if n(r,'mission')>15)
    data['agent_mean_score']={a:mean(f(r,'score_'+a) for r in group) for a in AGENTS}
    summary[c]=data
assert counts==Counter(missions=1800,actions=162000,rounds=54000,checkpoints=1800)
out={'validation':dict(counts),'condition_summary':summary,
     'influenced_by_agent':dict(changed_by_agent),'influenced_by_mission':dict(sorted(changed_by_mission.items())),
     'influenced_by_seed':dict(sorted(changed_by_seed.items())),'mean_expected_delta_changed':mean(expected_delta),
     'sum_expected_delta_changed':sum(expected_delta),
     'primary_delta_percent':100*(summary[CONDS[2]]['mean_score']-summary[CONDS[0]]['mean_score'])/summary[CONDS[0]]['mean_score']}
(R/'audit_summary.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
(R/'altered_decisions.jsonl').write_text(''.join(json.dumps(e,ensure_ascii=False,sort_keys=True)+'\n' for e in altered_events))
print(json.dumps(out,indent=2,ensure_ascii=False))
