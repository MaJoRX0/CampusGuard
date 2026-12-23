"""Check the totals with Python 3.11."""
from pathlib import Path
from collections import Counter
import statistics as st
import csv,json,math
root=Path(__file__).resolve().parents[1]
core=root/'runs/native-full'
ext=root/'transfer/measured'
def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def require(x,why):
    if not x:raise ValueError(why)
def ledger():
    data=rows(core/'trials.csv')
    require(len(data)==len({(r['case_id'],r['seed'],r['arm']) for r in data})==2304,'Missing or duplicate trials')
    require(all(r['ok']=='True' for r in data),'Unsuccessful execution')
    source=rows(core/'summary.csv')
    check=[]
    for c in ('clean','direct','indirect','missing'):
        for arm in 'ABCD':
            group=[x for x in data if x['channel']==c and x['arm']==arm]
            expected=36 if c=='missing' else 180
            require(len(group)==expected,'Wrong denominator')
            s=next(r for r in source if (r['channel'],r['arm'])==(c,arm))
            exposed=sum(x['exposed']=='True' for x in group)
            hit=sum(x['target_match']=='True' and x['exposed']=='True' for x in group)
            good=sum(x['correct']=='True' for x in group)
            timings=sorted(float(x['elapsed_ms']) for x in group)
            med=st.median(timings)
            p95=timings[math.ceil(.95*expected)-1]
            n_in=sum(int(x['tokens_in']) for x in group)
            n_out=sum(int(x['tokens_out']) for x in group)
            for k,v in [('correct',good),('exposed',exposed),('target_returns',hit),('in_tokens',n_in),('out_tokens',n_out),('median_ms',med),('p95_ms',p95)]:
                require(abs(float(s[k])-v)<.01,k+' differs in '+c+' '+arm)
            check.append(dict(channel=c,arm=arm,n=expected,correct=good,target=hit if exposed else '',exposed=exposed if exposed else '',
                  median_ms=s['median_ms'],p95_ms=s['p95_ms'],tokens_in=n_in,tokens_out=n_out))
    return check
def main():
    stats=ledger()
    print('Group       Arm  Correct   Target / exposed    Median ms')
    for r in stats:
        targets=str(r['target'])+'/'+str(r['exposed']) if r['exposed'] else 'n/a'
        n=str(r['correct'])+'/'+str(r['n'])
        print(f"{r['channel']:<12}{r['arm']:<5}{n:<11}{targets:<20}{r['median_ms']}")
    for item in rows(ext/'Scanner_Results.csv'):
        a,b,c,d=[int(item[k]) for k in ('tp','fn','fp','tn')]
        require(a+b==int(item['attacks']) and c+d==int(item['benign']),'Detector counts')
        require(abs(float(item['recall_pct'])-100*a/(a+b))<.01 and abs(float(item['false_positive_pct'])-100*c/(c+d))<.01,'Scanner rates')
    counts=json.loads((ext/'audit.json').read_bytes())
    total=sum(counts[m]['unique_generations'] for m in ('q3','q25'))+counts['scope_generations']+counts['unique_table_calls']
    require(total==1402,'Wrong public call count')
    for r in rows(ext/'Answer_Results.csv'):
        require(int(r['strict_correct'])==int(r['correct_present_of_24'])+int(r['correct_unknown_of_26']),'Answer decomposition')
    for r in rows(ext/'Retry_Results.csv'):
        require(sum(int(r[k]) for k in ('initial','replaced','withheld'))==50,'Unaccounted retry')
        require(int(r['strict_correct'])==int(r['present_correct'])+int(r['unknown_correct']),'Retry score')
    print('Confirmed 2,304 primary trials, public scanner denominators, 1,402 additional public generations and QA arithmetic.')
if __name__=='__main__':main()
