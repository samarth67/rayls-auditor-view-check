#!/usr/bin/env python3
"""observer_view.py v1.1 - what a stranger can read about ordinary payments on the Rayls Public Chain.

Read-only. Standard library only. Sends no transaction and needs no key.
It pins one block, scans recent blocks through the public RPC, and prints what
anyone with the RPC URL can see for a few ordinary transactions: sender,
recipient, amount, balances, activity count and counterparties.

Usage:
  python observer_view.py --out run1.json
  python observer_view.py --block 15999999 --out run2.json   (replay a pinned block)
"""
import argparse, json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

RPC = os.environ.get("RAYLS_RPC", "https://mainnet-rpc.rayls.com/")
EXP = os.environ.get("RAYLS_EXP", "https://explorer.rayls.com")
USDCE = "0x9001dbe4D68d36ab87923A2a9Dfb0c745fd25001"
TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
VERSION = "1.1"
OUT = {"script": "observer_view.py", "version": VERSION, "rpc": RPC}


def rpc(method, params, tries=3):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(RPC, body, {"content-type": "application/json", "user-agent": "observer-view/1.1"})
            with urllib.request.urlopen(req, timeout=25) as r:
                d = json.loads(r.read())
            if "error" in d:
                raise RuntimeError(str(d["error"]))
            return d["result"]
        except Exception as e:
            last = e
            time.sleep(0.6 * (i + 1))
    raise RuntimeError("%s failed: %s" % (method, last))


def h2i(x):
    return int(x, 16) if x else 0


def fmt(wei, dec=18, places=6):
    s = str(wei).rjust(dec + 1, "0")
    whole, frac = s[:-dec], s[-dec:]
    return whole + "." + frac[:places]


def short(a):
    return a[:8] + "..." + a[-6:] if a else "None"


def utc(ts):
    return time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(ts))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--block", type=int)
    ap.add_argument("--scan", type=int, default=1500)
    ap.add_argument("--show", type=int, default=4)
    ap.add_argument("--out")
    a = ap.parse_args()

    print("observer_view.py v%s | %s" % (VERSION, utc(time.time())))
    print("Read-only: no transaction is sent, no key is used.\n")

    print("STEP 1  Pin one block")
    cid = h2i(rpc("eth_chainId", []))
    head = h2i(rpc("eth_blockNumber", []))
    pin = a.block if a.block else head - 10
    blk = rpc("eth_getBlockByNumber", [hex(pin), False])
    print("  chainId        :", cid)
    print("  head now       :", head)
    print("  pinned block   :", pin)
    print("  pinned hash    :", blk["hash"])
    print("  block time     :", utc(h2i(blk["timestamp"])))
    OUT["pin"] = {"chainId": cid, "head": head, "block": pin, "hash": blk["hash"], "timestamp": h2i(blk["timestamp"])}

    print("\nSTEP 2  Scan %d blocks ending at the pinned block" % a.scan)
    lo = pin - a.scan + 1

    def get(n):
        try:
            return rpc("eth_getBlockByNumber", [hex(n), True])
        except Exception:
            return None

    with ThreadPoolExecutor(8) as ex:
        blocks = list(ex.map(get, range(lo, pin + 1)))
    ok = [b for b in blocks if b]
    txs = []
    for b in ok:
        for t in b["transactions"]:
            t["_bn"] = h2i(t["blockNumber"])
            txs.append(t)
    native = [t for t in txs if h2i(t["value"]) > 0 and t["input"] in ("0x", "")]
    calls = [t for t in txs if t["input"] not in ("0x", "") and t.get("to")]
    creates = [t for t in txs if not t.get("to")]
    print("  blocks read    : %d of %d" % (len(ok), a.scan))
    print("  transactions   : %d" % len(txs))
    print("  plain USDr sends (value > 0, no input): %d" % len(native))
    print("  contract calls : %d | contract creations: %d" % (len(calls), len(creates)))
    OUT["scan"] = {"from": lo, "to": pin, "blocks_read": len(ok), "txs": len(txs),
                   "plain_native_sends": len(native), "contract_calls": len(calls), "creations": len(creates)}

    print("\nSTEP 3  What a stranger reads in each transaction")
    pick = (sorted(native, key=lambda t: -t["_bn"])[: a.show])
    if len(pick) < a.show:
        rest = [t for t in sorted(calls, key=lambda t: -t["_bn"]) if t not in pick]
        pick += rest[: a.show - len(pick)]
    shown = []
    for t in pick:
        v = h2i(t["value"])
        rec = {"hash": t["hash"], "block": t["_bn"], "from": t["from"], "to": t.get("to"),
               "value_wei": v, "value_usdr": fmt(v), "selector": t["input"][:10] if t["input"] != "0x" else None,
               "type": t.get("type")}
        try:
            r = rpc("eth_getTransactionReceipt", [t["hash"]])
            logs = []
            for lg in r.get("logs", []):
                if lg["topics"] and lg["topics"][0] == TRANSFER_TOPIC and len(lg["topics"]) == 3:
                    logs.append({"token": lg["address"], "from": "0x" + lg["topics"][1][-40:],
                                 "to": "0x" + lg["topics"][2][-40:], "raw_amount": h2i(lg["data"])})
            rec["erc20_transfers"] = logs
            rec["status"] = r.get("status")
        except Exception as e:
            rec["receipt_error"] = str(e)
        shown.append(rec)
        print("  tx", short(t["hash"]), "block", t["_bn"])
        print("     from  :", rec["from"])
        print("     to    :", rec["to"])
        print("     value :", rec["value_usdr"], "USDr")
        if rec["selector"]:
            print("     input : selector", rec["selector"], "(%d bytes)" % ((len(t["input"]) - 2) // 2))
        for lg in rec.get("erc20_transfers", []):
            print("     ERC-20 Transfer log: token", short(lg["token"]), "from", short(lg["from"]), "to", short(lg["to"]), "raw", lg["raw_amount"])
    OUT["shown"] = shown
    readable = sum(1 for r in shown if r["from"] and r["to"])
    print("  -> %d of %d shown transactions had sender and recipient readable" % (readable, len(shown)))

    print("\nSTEP 4  What a stranger can learn about ONE address (first sender above)")
    if shown:
        addr = shown[0]["from"]
        bal = h2i(rpc("eth_getBalance", [addr, hex(pin)]))
        nonce = h2i(rpc("eth_getTransactionCount", [addr, hex(pin)]))
        cps = {}
        for t in txs:
            if t["from"].lower() == addr.lower() and t.get("to"):
                cps[t["to"].lower()] = cps.get(t["to"].lower(), 0) + 1
            if t.get("to") and t["to"].lower() == addr.lower():
                cps[t["from"].lower()] = cps.get(t["from"].lower(), 0) + 1
        print("  address        :", addr)
        print("  USDr balance at pinned block:", fmt(bal))
        print("  transactions sent so far (nonce):", nonce)
        print("  counterparties in the scanned window:", len(cps))
        for c, n in sorted(cps.items(), key=lambda x: -x[1])[:5]:
            print("     ", c, "x", n)
        OUT["address_view"] = {"address": addr, "balance_wei": bal, "balance_usdr": fmt(bal), "nonce": nonce,
                               "counterparties_in_window": len(cps)}

    print("\nSTEP 5  Latest USDC.e transfers up to the pinned block (token holders and amounts)")
    tokrows = []
    try:
        req = urllib.request.Request("%s/api/v2/tokens/%s/transfers" % (EXP, USDCE), headers={"user-agent": "observer-view/1.1"})
        with urllib.request.urlopen(req, timeout=25) as r:
            items = json.loads(r.read()).get("items", [])
        cand = []
        for it in items:
            bn = it.get("block_number")
            th = it.get("transaction_hash") or it.get("tx_hash")
            if bn is not None and th and int(bn) <= pin:
                cand.append((int(bn), th))
        cand.sort(reverse=True)
        for bn, th in cand[:3]:
            rc = rpc("eth_getTransactionReceipt", [th])
            tx = rpc("eth_getTransactionByHash", [th])
            for lg in rc.get("logs", []):
                if lg["address"].lower() == USDCE.lower() and lg["topics"] and lg["topics"][0] == TRANSFER_TOPIC and len(lg["topics"]) == 3:
                    raw = h2i(lg["data"])
                    row = {"hash": th, "block": bn, "tx_from": tx["from"], "token": lg["address"],
                           "from": "0x" + lg["topics"][1][-40:], "to": "0x" + lg["topics"][2][-40:],
                           "raw_amount": raw, "amount_usdce": fmt(raw, 6, 6)}
                    tokrows.append(row)
                    print("  tx", short(th), "block", bn)
                    print("     from   :", row["from"])
                    print("     to     :", row["to"])
                    print("     amount :", row["amount_usdce"], "USDC.e  (raw", raw, ")")
        if not tokrows:
            print("  no USDC.e transfer found up to the pinned block in the explorer's latest page")
    except Exception as e:
        print("  token step skipped:", e)
    OUT["usdce_transfers"] = tokrows
    print("  -> %d USDC.e transfers read back from the node's own receipts, each with sender, recipient and amount" % len(tokrows))

    print("\nSTEP 6  Explorer agrees with the node on the pinned block hash")
    try:
        req = urllib.request.Request("%s/api/v2/blocks/%d" % (EXP, pin), headers={"user-agent": "observer-view/1.1"})
        with urllib.request.urlopen(req, timeout=25) as r:
            eh = json.loads(r.read()).get("hash")
        print("  explorer hash  :", eh)
        print("  match          :", eh and eh.lower() == blk["hash"].lower())
        OUT["explorer_match"] = bool(eh and eh.lower() == blk["hash"].lower())
    except Exception as e:
        print("  explorer check skipped:", e)

    print("\nSUMMARY")
    print("  Block %d, hash %s" % (pin, blk["hash"]))
    print("  Transactions scanned: %d (plain USDr sends: %d). USDC.e transfers read: %d." % (len(txs), len(native), len(tokrows)))
    print("  Sender, recipient and token amount were readable in every one of those transfers.") if tokrows else print("  No token transfer was found to read in this run.")
    print("  This script tested the public chain only. It did not test Enygma, and it sent nothing.")
    if a.out:
        with open(a.out, "w") as f:
            json.dump(OUT, f, indent=2)
        print("  Saved:", a.out)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(1)
