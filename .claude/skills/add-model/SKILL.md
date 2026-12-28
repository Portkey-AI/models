---
name: add-model
description: Add a new model's config and pricing for any provider in this repo. Converts official pricing to the repo's cents-per-token format, edits both general/ and pricing/ JSON, and validates. Use when asked to "add a model" or "add support for <model>".
---

# Add Model

Add a new model to `general/{provider}.json` (configuration) and `pricing/{provider}.json` (pricing), following repo conventions. To change prices of an existing model, use the `update-pricing` skill instead.

**Never invent or estimate prices.** Every price must come from the provider's official pricing page or docs. If you can't fetch it, ask the user to paste it. Record the source URL.

## Repository map

- `general/{provider}.json`: params, modality, capabilities. May begin with `name`/`description` metadata, then a `default` entry. Never modify `default`.
- `pricing/{provider}.json`: token costs, batch, additional units. `default` is first; never modify it (its `calculate` block stays untouched).
- Models are keyed by the **exact provider model id**. A model usually appears in both files. Config-only is fine when a provider/cloud lists a model without a published price (don't back-fill with another provider's price). Pricing-only is fine when the model needs no config override.
- Provider filenames are lowercase-with-hyphens (`together-ai.json`). If aliases exist (e.g. `openai.json` / `open-ai.json`), match the one the user means or ask.

## Prices are in CENTS PER TOKEN

```
price = dollars_per_million / 10000
```

| Provider price | Value |
| -------------- | ----- |
| $2.50 / 1M tokens | `0.00025` |
| $10 / 1M tokens | `0.001` |
| $1.25 / 1M tokens | `0.000125` |
| $0.03 / 1K tokens (= $30/1M) | `0.003` |

Per-1K source: `price = dollars_per_thousand / 10`. `additional_units` (e.g. `web_search`, per-image, per-second) are per-unit prices in cents, not per-token (e.g. $10 per 1K searches = `1`).

Sanity check against an existing model from the same provider before writing.

## Pricing entry

```json
"model-id": {
  "pricing_config": {
    "pay_as_you_go": {
      "request_token": { "price": 0.00025 },
      "response_token": { "price": 0.001 },
      "cache_read_input_token": { "price": 0.000125 }
    },
    "batch_config": {
      "request_token": { "price": 0.000125 },
      "response_token": { "price": 0.0005 }
    }
  }
}
```

Include only fields the provider actually charges: `request_token`, `response_token`, `cache_write_input_token`, `cache_read_input_token`, `request_audio_token`, `response_audio_token`, `image` (quality → size → `price`), `additional_units`. `batch_config` uses exact published batch prices. `currency: "USD"` is optional (most entries omit it). Only use `custom_pricing` (regions / execution modes) if sibling models in the same file already do and the provider needs it.

## Config entry

```json
"model-id": {
  "params": [{ "key": "max_tokens", "maxValue": 16384 }],
  "type": { "primary": "chat", "supported": ["tools", "image"] }
}
```

- `type.primary`: use a value already present in the repo (`chat`, `text`, `embedding`, `image`, `audio`, `video`, `responses`, `rerank`, `moderation`, ...).
- `type.supported`: only capabilities the model truly supports (`tools`, `image`, `pdf`, `cache_control`, ...).
- `params`: overrides only; `default` supplies the rest. No duplicate `key`s within a model.
- Use the closest sibling model in the same file as the template, then adjust for the real context window and capabilities.

## Workflow

1. **Parse the request**: provider, exact model id(s), modality. Ask one concise question if ambiguous.
2. **Locate files** and read them. If the provider is new, create both files with a `default` entry modeled on a similar provider (zero prices in `pricing/`).
3. **Get official pricing and specs**; note source URLs.
4. **Convert** every price to cents-per-token; keep the original $/1M for your report.
5. **Insert** the entry grouped with its model family. Keep 2-space indentation and spaces inside braces (`{ "price": 0 }`).
6. **Validate**:
   - `jq empty general/{provider}.json pricing/{provider}.json`
   - `python3 scripts/check_duplicate_keys.py`
   - `npm run format && npm run lint`
   - Run the `review-model` skill on the result.
7. **Report**: files changed, model id(s), prices as cents-per-token AND original $/1M, source URL. Suggest PR title `[provider] Add <model>`.

## Guardrails

- Edit only `general/` and `pricing/`. Don't touch `default`, scripts, or workflows.
- Prefer minimal, convention-matching entries over speculative fields.
