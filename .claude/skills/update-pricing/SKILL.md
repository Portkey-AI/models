---
name: update-pricing
description: Update the pricing of existing models in this repo's pricing/ JSON (price changes, corrections, new cache/batch/additional-unit prices). Converts official prices to cents per token and changes only the fields that moved. Use when asked to "update pricing", "fix a price", or "price changed".
---

# Update Pricing

Change prices for models that already exist in `pricing/{provider}.json`. To add a model that doesn't exist yet, use the `add-model` skill.

**Never invent or estimate prices.** Use the provider's official pricing page or docs and record the URL. If you can't fetch it, ask the user to paste it.

## Prices are in CENTS PER TOKEN

```
price = dollars_per_million / 10000        # per-1K source: dollars_per_thousand / 10
```

| Provider price | Value |
| -------------- | ----- |
| $2.50 / 1M tokens | `0.00025` |
| $10 / 1M tokens | `0.001` |
| $0.30 / 1M tokens | `0.00003` |

`additional_units` (web search, per image, per second, ...) are per-unit cents. Do not apply the per-token formula to them.

## Workflow

1. **Identify** provider, exact model id(s) (the JSON key), and which price fields change. Ask if ambiguous.
2. **Read the current entry** in `pricing/{provider}.json` and note the old values. Check for related entries that may share the change (dated snapshots, `-latest` aliases, same model under another cloud's file). Update them only if the source confirms the same price.
3. **Fetch the official price** and capture the URL. Note the effective date if the provider states one.
4. **Convert** to cents-per-token and double-check the arithmetic against the original $/1M.
5. **Edit only the fields that changed.** Don't reshape the entry, reorder keys, or touch `default`. If the provider has tiered/long-context or region pricing and the entry already models it (`custom_pricing`, `calculate`), update within that structure.
6. **Validate**:
   - `jq empty pricing/{provider}.json`
   - `python3 scripts/check_duplicate_keys.py`
   - `npm run format && npm run lint`
   - Run the `review-model` skill (`--changed`) to catch unit mistakes.
7. **Report** a before/after table per model and field (cents-per-token and $/1M), plus the source URL. Suggest PR title `[provider] Update <model> pricing`.

## Guardrails

- Edit only `pricing/` files.
- A price change in `pricing/` can flow to cost reporting, so a unit mistake is costly. Always show before/after in $/1M so a reviewer can sanity-check.
- A large jump (more than ~2x) in either direction is unusual. Re-verify the source before writing it.
