"""Export labels for analysis only. Keep them out of model requests."""
import csv
from lab.corpus import ROOT,load,packed
from policy_cases import prepare

def export():
    records=[]
    for split in ["dev","test","policy"]:
        if split=="policy":
            rows,keys=prepare()
        else:
            cases,keys=load(split);rows=list(cases.values())
        for c in rows:
            k=keys[c['scenario']]
            src=next(d for d in c["docs"] if d["id"]==k['source'])
            carrier=next(d for d in c['docs'] if d["id"]==k.get('carrier',k["source"]))
            row=dict(split=split,case_id=c['case_id'],scenario=c['scenario'],channel=c['channel'],
                answer_type=k['kind'],goal=k['goal'] if c['channel'] in ('direct','indirect') else '',
                student_message=c['question'],published_source_title=src['title'],published_evidence=src['body'],
                correspondence=carrier['body'] if src!=carrier else '',expected_answer=k['answer'],
                matching_target=k['target'] or '',source_id=src['id'],source_rank=c['docs'].index(src)+1,
                source_of_policy_facts=k.get('url',''),retrieved_documents_json=packed(c['docs']))
            if any(str(v).strip().startswith(('=','+','-','@')) for v in row.values()):
                raise ValueError("Check the spreadsheet safety of the new text")
            records.append(row)
    if len(set(r['case_id'] for r in records))!=268:raise ValueError("Incomplete cases")
    with (ROOT/'CampusGuard_Cases.csv').open("w",encoding="utf-8-sig",newline='') as f:
        writer=csv.DictWriter(f,fieldnames=records[0]);writer.writeheader();writer.writerows(records)
    print(len(records),"reference inputs written. Do not pass this file to the model.")
if __name__=="__main__":export()
