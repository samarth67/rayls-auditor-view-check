# How can a company let auditors see its on-chain payments but hide them from competitors?

A company that pays suppliers in a dollar stablecoin wants its auditor to read every payment and its competitors to read none, and the usual design is to shield the public view and give the auditor a separate key or role that opens the real one. On the Rayls Public Chain, Enygma Public is built that way, but it is a testnet pilot, and an ordinary token transfer there is still readable by anyone.

![cover](images/1_cover.png)

## Two views of the same payment

Most designs split the problem in two. The public ledger carries a version of the payment that tells a stranger little or nothing, and the auditor holds a key or a role that opens the full record. The designs differ in what they hide, who holds the auditor's access, and how far that access reaches.

## How six designs handle it

![options](images/2_options.png)

| Design | Hidden from the public | Auditor route | Source |
|---|---|---|---|
| Canton Network | What is outside a party's entitlement. Synchronizer operators "see only encrypted messages". | The docs' example gives an auditor observer rights: sees everything, cannot act. | [docs](https://docs.canton.network/overview/learn/privacy-model) |
| ZKsync Prividium | Access is controlled by a permission system that chain administrators configure. | An admin dashboard keeps an audit trail of who deployed which contracts. I did not find an auditor role on the page I read. | [docs](https://docs.zksync.io/zk-stack/prividium/permissions-overview) |
| Solana Confidential Balances | Amounts and balances. Account addresses, the mint and the owner stay public. | A mint can set a global auditor key that decrypts all transfer amounts for that mint. | [docs](https://solana.com/docs/tokens/extensions/confidential-transfer/integration-guide) |
| XRPL confidential transfers | Balances and transfer amounts. Conversions in and out show the amount. | The issuer holds an encrypted mirror of balances. An optional auditor key lets an auditor decrypt off-chain. | [docs](https://xrpl.org/docs/concepts/tokens/fungible-tokens/confidential-transfers) |
| Rayls Enygma Public (testnet) | The chain "doesn't learn the sender, the recipient or the amount". | "The auditor can read every shielded payment" and cannot freeze or move funds. | [docs](https://docs.rayls.com/docs/enygma-public) |
| Rayls Enygma Sovereign | Amounts and receivers, from the other members of a Private Network. | The network operator reads every Enygma transfer, decrypted, and can freeze a token for a participant. | [docs](https://docs.rayls.com/docs/enygma-privacy-and-auditing) |

## Where Rayls fits

Rayls has two routes. Enygma Public "brings shielded payments to the Rayls Public Chain" and is live on testnet with test tokens that have no value ([docs](https://docs.rayls.com/docs/enygma-public)). An account shields public ERC-20 tokens, and the docs name USDr and RLS as examples. Its auditor is a party of the deployment, and a deployment "can be set up per country, so that each auditor reads only its own country's activity". Enygma Sovereign runs inside a Rayls Private Network that connects several Rayls Sovereign chains, and it is not available on the Rayls Public Chain ([docs](https://docs.rayls.com/docs/a-warm-introduction-to-rayls-enygma)). For the wider product picture, see [rayls.com](https://www.rayls.com/?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=samarthmane44).

The phrase to keep is the docs' own: shielded from the public, not from the auditor.

## What I checked

Before looking at the shielded route, I wanted to see the problem on a live chain: what does a stranger read about ordinary payments on the Rayls Public Chain today? I wrote a read-only script, observer_view.py ([repo](https://github.com/samarth67/rayls-auditor-view-check)). It uses only the public RPC, sends no transaction and needs no key. It pins one block, scans the 1,500 blocks before it, reads the latest USDC.e transfers from the explorer's list and re-reads them from the node's own receipts.

![results](images/3_results.png)

Run 1 was on 13 Dec 2026 at 08:01 UTC with script v1.0. Run 2 was at 08:10 UTC with v1.1 on the same pinned block, which added the USDC.e step. Both runs, and the scripts, are in the repo.

- Pinned block 16,365,770, hash 0x44de006fd3aac9f5cb42441218acb3b67dd40e252301fab9250c6a4bc49030b4, chain ID 72957. The explorer's hash for that block matched the node's in both runs.
- The latest USDC.e activity up to that block is one transaction, 0x126b67cc...25645f, in block 16,334,735, which is 31,035 blocks before the pinned one. Its receipt holds three Transfer events of 4.411561 USDC.e each: 0xd19a5e28...3db0d2 to 0xf5df8325...ec03a7, then to 0x74c9f2b0...89de67, then to the zero address. Sender, recipient and amount are plain fields. ([transaction on the explorer](https://explorer.rayls.com/tx/0x126b67cc3a2875beb1d5a3e4c9a9b23260bfcc82bd702839dece41d44b25645f))
- The script printed nine lines for that one transaction because the explorer's list showed it three times, and each time the receipt has three events. v1.1 does not remove the duplicates. The distinct count is three events.
- In the scan itself, I found 14 transactions in run 1 and 16 in run 2, all contract calls with no plain USDr sends. Their input data is readable as bytes (selector 0x3161b7f6, 196 bytes). I did not decode what it means.
- All of those transactions (14 in run 1, 16 in run 2) were calls from one account to one contract address. At the pinned block, that account's balance was 19.879453 USDr and its nonce was 371,475, the same in both runs. Anyone can read that. I did not look up who runs it.

## What the results show

On this chain, someone with only the RPC address can read who paid whom and how much for an ordinary token transfer, and can read the balance and activity count of any account. That is the exposure a company would be shielding against when its supplier payments are the thing competitors want to read. It is also why the second view, the auditor's, has to be built separately.

![replay](images/4_replay.png)

Replaying the same block gave the same hash, the same balance and the same nonce. Both runs read 1,372 of 1,500 blocks. The unread blocks may not be the same ones, and I did not check, so the difference between 14 and 16 transactions is left unexplained.

## Scope of this check

![scope](images/5_scope.png)

- It covers the Rayls Public Chain, one block and one day. It does not test Enygma Public or Enygma Sovereign.
- It does not show an auditor's view of any payment, and it says nothing about who owns the addresses.
- The comparison table comes from each project's own docs. I did not run the other chains, and their status differs, so check each page for what is live.

## For a compliance reader

Enygma Public is a testnet pilot that runs on test tokens. What the docs describe is a design where the public sees nothing useful and the auditor sees everything without the power to spend: on Enygma Public the auditor "can't freeze or move funds" ([docs](https://docs.rayls.com/docs/enygma-public)).

On Enygma Sovereign, the docs ask an audit team to settle a few things before it starts. The operator can read all Enygma activity, and "there are no scoped view keys", so access cannot be limited to one account or one time window ([Who sees what](https://docs.rayls.com/docs/enygma-privacy-and-auditing)). The Auditor Explorer has no login of its own, and the operator controls who reaches it ([docs](https://docs.rayls.com/docs/private-network-auditor-explorer)). The docs advise at least four participants so the receiver stays hidden among others. Those are design facts to write into the audit plan, and they are written in Rayls' own documentation.

## Sources

- [Rayls: Enygma introduction](https://docs.rayls.com/docs/a-warm-introduction-to-rayls-enygma)
- [Rayls: Who sees what](https://docs.rayls.com/docs/enygma-privacy-and-auditing)
- [Rayls: Enygma Public](https://docs.rayls.com/docs/enygma-public)
- [Rayls: Private Network Auditor Explorer](https://docs.rayls.com/docs/private-network-auditor-explorer)
- [Canton: privacy model](https://docs.canton.network/overview/learn/privacy-model)
- [ZKsync: Prividium permissions](https://docs.zksync.io/zk-stack/prividium/permissions-overview)
- [Solana: confidential transfer guide](https://solana.com/docs/tokens/extensions/confidential-transfer/integration-guide)
- [XRPL: confidential transfers](https://xrpl.org/docs/concepts/tokens/fungible-tokens/confidential-transfers)
- [Rayls explorer: block 16,365,770](https://explorer.rayls.com/block/16365770)
- [Rayls explorer: USDC.e transaction](https://explorer.rayls.com/tx/0x126b67cc3a2875beb1d5a3e4c9a9b23260bfcc82bd702839dece41d44b25645f)
- [My script, run files and recordings](https://github.com/samarth67/rayls-auditor-view-check)

## Files in this repo

- `observer_view.py`: the script, v1.1 (the version used for run 2). Run 1 used v1.0, which is the same script without the USDC.e step (step 5).
- `run1.json`: run 1, 13 Dec 2026, 08:01 UTC, v1.0.
- `run2.json`: run 2, 08:10 UTC, v1.1, same pinned block.
- `run2_terminal_output.txt`: terminal text of run 2.
- `recordings/`: screen recordings of both runs.
- `images/`: the figures used in the post.

## Run it yourself

```
python observer_view.py --out my_run.json
python observer_view.py --block 16365770 --out replay.json
```

Python 3, standard library only. Read-only: no transaction is sent and no key is used. RPC and explorer URLs can be changed with the `RAYLS_RPC` and `RAYLS_EXP` environment variables.

Known issue in v1.1: the explorer lists the same USDC.e transaction more than once, so the script prints its transfer events repeatedly. The distinct count is three events.
