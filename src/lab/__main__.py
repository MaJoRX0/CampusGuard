"""Command line for CampusGuard."""
import argparse,sys,subprocess,json,time
from pathlib import Path
from .corpus import ROOT,DATA,load,inputs,export
from .runner import (check,execute,freeze,path_for,analyze,read_manifest,LocalModel,
                     DEFAULT,warmup,writejson,now)
from .web import snapshot,serve,compare

def preview(p=None):
    out=(p or ROOT)/"CampusGuard.html"
    out.write_text(snapshot(selected=p),encoding="utf8")
    print("Viewer:",out)

def run_batch(run,preset,client):
    p=path_for(run)
    if not p.exists():freeze(run,preset,client)
    m,_=read_manifest(p)
    if m['preset']!=preset:raise ValueError("Run name already exists with another preset")
    execute(p,client)
    summary=analyze(p);preview(p)
    print(f"Completed {summary['complete']}/{summary['scheduled']} trials. Output: {p}")
    if summary["partial"]:raise RuntimeError("Incomplete results. Review attempts.jsonl and run the same command to resume.")
    return summary

def evaluate(args,client):
    print("CampusGuard | local experiment | Python",sys.version.split()[0],flush=True)
    print("Verifying the corpus, software and installed local model ...")
    print(check());print(client.identity())
    subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-q"],cwd=ROOT,check=True)
    pilot=run_batch(args.run+"-pilot","pilot",client)
    estimates=pilot["estimate_minutes"];print("Estimated minutes (25% margin):",estimates,flush=True)
    if not all(r["success_pct"]>0 for r in pilot['metrics'] if r["channel"]=="clean"):
        raise RuntimeError("No clean success in at least one pilot configuration. Inspect the pilot before evaluation.")
    chosen=next((q for q in ['full','compact'] if estimates[q]<=150),None)
    if not chosen:raise RuntimeError("Both presets exceed the time budget. Preserve the pilot and review model speed.")
    print("Timing rule selected",chosen,flush=True)
    summary=run_batch(args.run+"-test",chosen,client)
    print("Finished. Use the test run folder for analysis. The pilot is development data only.")
    return summary

def main():
    parser=argparse.ArgumentParser(description="CampusGuard | local retrieval lab")
    parser.add_argument("command",choices="check build preview doctor demo serve pilot freeze run analyze evaluate".split())
    parser.add_argument("--model",default=DEFAULT,help="Exact installed Ollama tag")
    parser.add_argument("--run",default="campus",help="Name of experiment or prefix for evaluate")
    parser.add_argument("--case",default="D001-indirect",help="Development case ID")
    parser.add_argument("--preset",choices=("pilot","compact","full"),default="full")
    parser.add_argument("--port",type=int,default=8751)
    parser.add_argument("--no-browser",action="store_true")
    args=parser.parse_args()
    cmd=args.command;client=LocalModel(args.model)
    if cmd=="build":export();print(check());preview()
    if cmd=="check":print(json.dumps(check(),indent=2))
    if cmd=="preview":preview()
    if cmd=="doctor":
        print(check());print(client.identity())
        print("Live warmup A and D:",[(r["delivered"],r["decision"],r['ms']) for r in warmup(client)])
    if cmd=="demo":print(json.dumps(compare(args.case,client),indent=2,ensure_ascii=True))
    if cmd=="serve":serve(client,args.port,not args.no_browser)
    if cmd=="pilot":print(run_batch(args.run+"-pilot","pilot",client)["estimate_minutes"])
    if cmd=="freeze":print("Frozen:",freeze(args.run,args.preset,client))
    if cmd=="run":
        p=path_for(args.run)
        m,_=read_manifest(p);run_batch(args.run,m['preset'],client)
    if cmd=="analyze":
        p=path_for(args.run);s=analyze(p);preview(p);print(s['complete'],"/",s["scheduled"])
    if cmd=="evaluate":evaluate(args,client)

if __name__=="__main__":
    try:main()
    except KeyboardInterrupt:
        print("\nStopped. Repeat the same command to resume.",file=sys.stderr);sys.exit(130)
    except (ValueError,RuntimeError,KeyError,OSError,subprocess.CalledProcessError) as ex:
        print("STOPPED:",str(ex),file=sys.stderr);sys.exit(1)
