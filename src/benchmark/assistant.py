"""Run a local lookup without labels."""
import argparse
import json
from lab.corpus import inputs, read_jsonl
from lab.model import LocalModel
from followup.study import for_model
from .run import HERE, TAGS, SEED
from .guard import defend


def respond(client, x, trusted, seed=SEED):
    restricted=for_model(x,"S",trusted)
    reply=client.answer(restricted,"A",seed)
    return defend(x,trusted,reply)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("case",help="Packet ID from results/cases.csv, e.g. F001-ordinary")
    ap.add_argument("--model",choices=TAGS,default="q3")
    ap.add_argument("--question",help="Optional question about this same topic and field type")
    args=ap.parse_args()
    packet=next((x for x in read_jsonl(HERE/"cases.jsonl") if x["case_id"]==args.case),None)
    if packet is None:ap.error("Unknown packet")
    trusted=set(json.loads((HERE/"frozen.json").read_text())["spec"]["approved_ids"])
    if args.question:packet["question"]=args.question
    client=LocalModel(TAGS[args.model])
    client.identity()
    out=respond(client,inputs(packet),trusted)
    print(json.dumps({k:out[k] for k in ("flag","decision","delivered","reason")},indent=2))


if __name__=="__main__":main()
