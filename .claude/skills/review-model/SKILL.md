---
name: review-model
description: Review model and pricing changes in this repo (general/ and pricing/ JSON) before a PR. Verifies pricing values, entry structure, JSON schema, and the cents-per-token price format. Use when asked to "review", "verify", or "check" a model or pricing change, or before opening a PR that touches general/ or pricing/.
---

# Review Model Changes

Read-only review of changes to `general/*.json` and `pricing/*.json`. Report findings; don't edit unless asked.

## Step 1: Run the automated checks

```bash
jq empty general/{provider}.json pricing/{provider}.json
python3 scripts/check_duplicate_keys.py
npm run lint
python3 .claude/skills/review-model/scripts/validate_models.py --changed          # models changed vs origin/main
python3 .claude/skills/review-model/scripts/validate_models.py {provider} [...]   # or whole provider files
```

`validate_models.py` reports `ERROR` (must fix) and `WARN` (needs judgement). With `--changed` it only inspects entries that differ from `--base` (default `origin/main`), so legacy warnings elsewhere are ignored. It checks:

- **Schema**: `pricing_config` present, `pay_as_you_go` / `batch_config` are objects, every price is `{ "price": <non-negative number> }`, `type.primary` present, `params` is an array with no duplicate `key`, `minValue <= maxValue`, `default` untouched.
- **Cents format**: flags token prices above 0.1 cents (= $1000/1M), which usually means dollars were entered instead of cents.
- **Consistency**: batch price above standard (error) or far from ~50% (warn), cache-read above input (warn), pricing entry with no matching `general/` entry (warn).

## Step 2: Verify prices against the source

The script can't know the true price. For each changed price:

1. Open the official pricing source (ask the PR author for the URL if it isn't stated).
2. Recompute: `expected = dollars_per_million / 10000` (per-1K: `/ 10`). Compare to the JSON value.
3. Check every field: input, output, cache read/write, audio, image, batch, additional units. Look for fields the provider charges that are missing, and fields present that the provider doesn't charge.
4. Check tier/threshold models (long-context, regions) are modeled the way sibling entries do it.
5. Confirm it's the right price for the right model id, not a neighbouring variant (`-mini`, `-latest`, dated snapshot).

Quick reference: $0.15/1M → `0.000015`, $2.50/1M → `0.00025`, $10/1M → `0.001`, $75/1M → `0.0075`.

## Step 3: Structure and conventions

- Key is the exact provider model id; no duplicates; grouped with its model family.
- `default` entries unchanged; no unrelated edits in the diff (`git diff --stat`, look for reformatting noise).
- 2-space indentation, spaces inside braces (`npm run format` leaves no diff).
- `general/`: `type.primary` and `type.supported` match the model's real capabilities; `max_tokens` matches the documented output limit; params copied from a sibling are still correct for this model.
- Only `general/` and `pricing/` (plus new provider files) changed; no scripts or workflow changes slipped in.

## Step 4: Report

Output a short review:

```
## Review: [provider] <summary>
Automated: PASS/FAIL (list errors)
| Model | Field | In JSON | Expected (¢/token) | $/1M | Source | OK? |
Structure: ...
Concerns / questions: ...
Verdict: APPROVE / CHANGES REQUESTED
```

Mark any price you could not verify against an official source as **UNVERIFIED**, not OK.
