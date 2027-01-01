#!/usr/bin/env python3
"""Studionet deploy + demo evidence. Testnet only, existing wallets.
Usage: run_evidence_v2.py tenderproof|sureclaim"""
import hashlib, html, json, os, re, sys, time, urllib.request
from genlayer_py import create_account, create_client
from genlayer_py.chains import studionet

PROJECT = sys.argv[1]
GEN = 10 ** 18
BASE = os.path.expanduser("~/workspace/genlayer/candidates/" + PROJECT)
CKPT = os.path.join(BASE, "artifacts/evidence-v2.json")
RAW = ("https://raw.githubusercontent.com/bearbaba/"
       + PROJECT.upper() + "/main/docs/")


def excerpt_hash(url):
    raw = urllib.request.urlopen(url, timeout=30).read().decode(
        "utf-8", "ignore")
    no = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
    plain = html.unescape(re.sub(r"(?s)<[^>]+>", " ", no))
    excerpt = re.sub(r"\s+", " ", plain).strip()[:4000]
    norm = re.sub(r"\s+", " ", excerpt).strip().casefold()
    return hashlib.sha256(norm.encode()).hexdigest(), excerpt


def acct(name):
    k = open(os.path.expanduser(
        "~/.local/share/open-math/" + name)).read().strip()
    return create_account(k if k.startswith("0x") else "0x" + k)


main = acct("muse-agent.key")
cm = create_client(chain=studionet, account=main)
others = {}
for name in ("muse-agent2.key", "muse-agent3.key"):
    a = acct(name)
    others[name] = (a, create_client(chain=studionet, account=a))
state = json.load(open(CKPT)) if os.path.exists(CKPT) else {"txs": []}


def save():
    os.makedirs(os.path.dirname(CKPT), exist_ok=True)
    json.dump(state, open(CKPT, "w"), indent=2)


def fees(c):
    e = c.estimate_transaction_fees()
    return {"distribution": e["distribution"], "feeValue": e["feeValue"]}


def done(label):
    return any(t["label"] == label for t in state["txs"])


def step(label, c, tx):
    state.setdefault("pending", {})[label] = tx
    save()
    for _ in range(8):
        try:
            r = c.wait_for_transaction_receipt(
                tx, wait_until="finalized", retries=300)
            break
        except Exception as e:
            print("wait retry", label, str(e)[:120], flush=True)
            time.sleep(20)
    ex = r.get("txExecutionResultName")
    if not done(label):
        state["txs"].append({"label": label, "tx": tx, "exec": ex})
    state.get("pending", {}).pop(label, None)
    save()
    print(label, tx, ex, flush=True)
    assert ex == "FINISHED_WITH_RETURN", (label, tx, ex)
    return r


def write(label, c, a, fn, args, value=0):
    if done(label):
        return None
    if label in state.get("pending", {}):
        return step(label, c, state["pending"][label])
    tx = c.write_contract(address=state["contract"], function_name=fn,
                          account=a, args=args, value=value,
                          fees=fees(c))
    return step(label, c, tx)


def read(fn, args=[]):
    for _ in range(30):
        try:
            out = cm.read_contract(address=state["contract"],
                                   function_name=fn, args=args,
                                   account=main)
            print("read", fn, str(out)[:300], flush=True)
            return out
        except Exception as e:
            print("read retry", fn, str(e)[:100], flush=True)
            time.sleep(20)
    raise RuntimeError("read failed " + fn)


CONTRACT_FILE = {"tenderproof": "TenderProof.py",
                 "sureclaim": "SureClaim.py"}[PROJECT]
if "contract" not in state:
    code = open(os.path.join(
        BASE, "contracts", CONTRACT_FILE)).read().strip()
    state["source_sha256"] = hashlib.sha256(code.encode()).hexdigest()
    state["source_bytes"] = len(code.encode())
    r = step("deploy_v2", cm, cm.deploy_contract(
        code=code, account=main, args=[], fees=fees(cm)))
    state["contract"] = r.get("to_address") or r.get("recipient")
    save()
print("contract", state["contract"], flush=True)
state["protocol"] = read("get_protocol_version")
assert state["protocol"] == PROJECT + "-v2"
state["explorer"] = ("https://explorer-studio.genlayer.com/address/"
                     + state["contract"])
save()

if PROJECT == "sureclaim":
    TERMS = ("Covers accidental damage to insured laptops including "
             "screen breakage, liquid spills and motherboard failure "
             "during normal use, with repair invoices as evidence.")
    url = RAW + "evidence-claim.html"
    pin = "Repair invoice: screen replacement total"
    ev_hash, ex = excerpt_hash(url)
    assert pin.lower() in ex.lower()
    claimant, cc = others["muse-agent2.key"]
    write("create_policy", cm, main, "create_policy",
          ["demo-laptop-v2", "Laptop cover demo", TERMS,
           "Excludes theft, intentional damage, cosmetic scratches.",
           5 * GEN // 1000, 5 * GEN // 100, 86400 * 30],
          value=GEN // 10)
    write("file_claim", cc, claimant, "file_claim",
          ["demo-laptop-v2", "claim-screen-v2", 4 * GEN // 100,
           "Laptop fell from desk on Monday, screen cracked across "
           "the panel, repair shop invoice attached for review.",
           url, pin, ev_hash])
    state["policy_filed"] = json.loads(read("get_policy",
                                            ["demo-laptop-v2"]))
    save()
    for attempt in range(3):
        write("adjudicate_%d" % attempt, cm, main, "adjudicate",
              ["demo-laptop-v2", "claim-screen-v2"])
        claim = json.loads(read("get_claim",
                                ["demo-laptop-v2", "claim-screen-v2"]))
        if claim["status"] in ("APPROVED", "DENIED"):
            break
        time.sleep(650)
    state["claim_final"] = claim
    state["policy_final"] = json.loads(read("get_policy",
                                            ["demo-laptop-v2"]))
    if claim["payout"] > 0:
        write("withdraw_claimant", cc, claimant, "withdraw", [])
else:
    SPEC = ("Supply and install forty rugged tablets with device "
            "management, three year warranty, delivery within thirty "
            "days and on-site training for staff.")
    RUBRIC = ("Compliance with mandatory hardware and warranty terms, "
              "quality of rollout plan, delivery risk evidence.")
    bids = [
        dict(key="muse-agent2.key", bid="bid-alpha",
             price=9 * GEN // 100, url=RAW + "proposal-alpha.html",
             pin="Alpha supplies rugged tablets with warranty",
             summary="alpha rugged tablet supply warranty training rollout device management plan"),
        dict(key="muse-agent3.key", bid="bid-beta",
             price=6 * GEN // 100, url=RAW + "proposal-beta.html",
             pin="Beta supplies rugged tablets with warranty",
             summary="beta hardware procurement installation support maintenance logistics schedule"),
    ]
    for b in bids:
        b["hash"], ex = excerpt_hash(b["url"])
        assert b["pin"].lower() in ex.lower()
    d_url = RAW + "delivery-alpha.html"
    d_pin = "Forty tablets installed, training completed"
    d_hash, d_ex = excerpt_hash(d_url)
    assert d_pin.lower() in d_ex.lower()
    TID = "demo-tablets-v2"
    write("create_tender", cm, main, "create_tender",
          [TID, "Rugged tablets demo", SPEC, RUBRIC, 7000, 180, 900,
           900, 300, 5000], value=GEN // 10)
    tender = json.loads(read("get_tender", [TID]))
    state["tender_created"] = tender
    save()
    for b in bids:
        a, c = others[b["key"]]
        write("submit_" + b["bid"], c, a, "submit_bid",
              [TID, b["bid"], b["price"], b["url"], b["summary"],
               b["pin"], b["hash"]])
    wait = tender["deadline"] + 15 - int(time.time())
    if wait > 0:
        print("sleep", wait, flush=True)
        time.sleep(wait)
    for b in bids:
        for attempt in range(3):
            write("score_%s_%d" % (b["bid"], attempt), cm, main,
                  "score_bid", [TID, b["bid"]])
            got = json.loads(read("get_bid", [TID, b["bid"]]))
            if got["score_status"] == "SCORED":
                break
            time.sleep(650)
        state[b["bid"]] = got
        save()
    write("finalize_award", cm, main, "finalize_award", [TID])
    tender = json.loads(read("get_tender", [TID]))
    state["tender_awarded"] = tender
    save()
    assert tender["status"] == "AWARDED", tender
    winner = [b for b in bids
              if others[b["key"]][0].address.lower()
              == tender["winner"]][0]
    a, c = others[winner["key"]]
    write("submit_delivery", c, a, "submit_delivery",
          [TID, d_url, "installed and accepted", d_pin, d_hash])
    for attempt in range(3):
        write("judge_delivery_%d" % attempt, cm, main,
              "judge_delivery", [TID])
        tender = json.loads(read("get_tender", [TID]))
        if tender["status"] == "DELIVERED":
            break
        time.sleep(650)
    state["tender_final"] = tender

state["stats"] = json.loads(read("get_stats"))
save()
print(json.dumps({"contract": state["contract"],
                  "stats": state["stats"]}, indent=2), flush=True)
