#!/usr/bin/env python3
"""Deterministic checks for model/pricing JSON in this repo.

Usage:
  python3 .claude/skills/review-model/scripts/validate_models.py openai anthropic
  python3 .claude/skills/review-model/scripts/validate_models.py --changed [--base origin/main]

Exit code 1 if any ERROR is found. WARN items need human judgement.
Prices are CENTS PER TOKEN: cents = dollars_per_million / 10000.
"""
import argparse
import json
import os
import subprocess
import sys

TOKEN_FIELDS = {
    "request_token", "response_token", "cache_write_input_token", "cache_read_input_token",
    "request_audio_token", "response_audio_token", "request_image_token", "response_image_token",
    "request_text_token", "response_text_token", "reasoning_token",
    "cache_read_image_input_token", "cache_read_audio_input_token", "cache_read_text_input_token",
    "cached_image_input_token", "cached_text_input_token",
}
# 0.1 cents/token = $1000 per 1M tokens. Nothing legitimate per-token is this high,
# so a hit almost always means a dollars-vs-cents mistake.
SUSPICIOUS_TOKEN_PRICE = 0.1
KNOWN_PRIMARY = {
    "chat", "text", "embedding", "image", "audio", "moderation", "video", "responses",
    "rerank", "3d", "ocr", "decision", "image_generation",
}

errors, warns = [], []


def err(f, m, msg):
    errors.append(f"ERROR {f} [{m}] {msg}")


def warn(f, m, msg):
    warns.append(f"WARN  {f} [{m}] {msg}")


def load(path, ref=None):
    try:
        if ref:
            out = subprocess.run(["git", "show", f"{ref}:{path}"], capture_output=True, text=True)
            return json.loads(out.stdout) if out.returncode == 0 else {}
        with open(path) as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError) as e:
        err(path, "-", f"cannot parse JSON: {e}")
        return None


def check_price(f, m, path, node):
    if not isinstance(node, dict) or "price" not in node:
        err(f, m, f"{path}: expected {{ \"price\": <number> }}")
        return None
    p = node["price"]
    if isinstance(p, bool) or not isinstance(p, (int, float)):
        err(f, m, f"{path}.price must be a number, got {p!r}")
        return None
    if p < 0:
        err(f, m, f"{path}.price is negative ({p})")
    return p


def check_block(f, m, name, block):
    prices = {}
    for k, v in block.items():
        if k in TOKEN_FIELDS:
            p = check_price(f, m, f"{name}.{k}", v)
            if p is None:
                continue
            prices[k] = p
            if p > SUSPICIOUS_TOKEN_PRICE:
                warn(f, m, f"{name}.{k}={p} cents/token (= ${p * 10000:g}/1M). Dollars instead of cents?")
        elif k == "additional_units":
            if not isinstance(v, dict):
                err(f, m, f"{name}.additional_units must be an object")
                continue
            for uk, uv in v.items():
                check_price(f, m, f"{name}.additional_units.{uk}", uv)
    if {"request_token", "cache_read_input_token"} <= prices.keys() and \
            prices["cache_read_input_token"] > prices["request_token"]:
        warn(f, m, f"{name}: cache read price is higher than input price")
    return prices


def check_pricing_entry(f, m, entry):
    if not isinstance(entry, dict) or "pricing_config" not in entry:
        err(f, m, 'missing "pricing_config"')
        return
    pc = entry["pricing_config"]
    if pc is None:
        return
    if not isinstance(pc, dict):
        err(f, m, "pricing_config must be an object or null")
        return
    std = {}
    if "pay_as_you_go" in pc:
        if not isinstance(pc["pay_as_you_go"], dict):
            err(f, m, "pay_as_you_go must be an object")
        else:
            std = check_block(f, m, "pay_as_you_go", pc["pay_as_you_go"])
    if "batch_config" in pc and isinstance(pc["batch_config"], dict):
        batch = check_block(f, m, "batch_config", pc["batch_config"])
        for k, bp in batch.items():
            sp = std.get(k)
            if sp and bp > sp:
                err(f, m, f"batch_config.{k} ({bp}) is higher than standard ({sp})")
            elif sp and not 0.15 <= bp / sp <= 0.75:
                warn(f, m, f"batch_config.{k} is {bp / sp:.0%} of standard (usually ~50%, embeddings ~20% off). Confirm against the source.")
    if "currency" in pc and pc["currency"] != "USD":
        warn(f, m, f"currency is {pc['currency']!r}; repo convention is USD (or omitted)")


def check_general_entry(f, m, entry):
    if not isinstance(entry, dict):
        return  # some providers keep non-object helper keys
    t = entry.get("type")
    if t is None:
        warn(f, m, 'missing "type"')
    elif isinstance(t, dict):
        prim = t.get("primary")
        if prim is None:
            err(f, m, 'type.primary missing')
        elif prim not in KNOWN_PRIMARY:
            warn(f, m, f"type.primary {prim!r} not seen elsewhere in the repo")
        if "supported" in t and not isinstance(t["supported"], list):
            err(f, m, "type.supported must be an array")
    params = entry.get("params")
    if params is not None:
        if not isinstance(params, list):
            err(f, m, "params must be an array")
        else:
            keys = [p.get("key") for p in params if isinstance(p, dict)]
            dup = {k for k in keys if keys.count(k) > 1}
            if dup:
                err(f, m, f"duplicate params keys: {sorted(dup)}")
            for p in params:
                if isinstance(p, dict) and "minValue" in p and "maxValue" in p and p["minValue"] > p["maxValue"]:
                    err(f, m, f"param {p.get('key')}: minValue > maxValue")


def validate(provider, only=None, ref=None):
    docs = {}
    for kind, check in (("pricing", check_pricing_entry), ("general", check_general_entry)):
        path = f"{kind}/{provider}.json"
        if not os.path.exists(path):
            continue
        data = load(path)
        if data is None:
            continue
        docs[kind] = data
        if not isinstance(data, dict) or not data:
            err(path, "-", "root must be a non-empty object")
            continue
        if "default" not in data:
            err(path, "-", 'missing "default" entry')
        elif kind == "pricing" and next(iter(data)) != "default":
            # general/ files may start with "name"/"description" metadata before "default"
            warn(path, "-", '"default" is not the first key')
        old = load(path, ref) if only else {}
        for m, entry in data.items():
            if m == "default":
                if only and old.get("default") != entry:
                    err(path, m, '"default" entry was modified')
                continue
            if only and old.get(m) == entry:
                continue
            check(path, m, entry)
    if "pricing" in docs and "general" in docs:
        for m in docs["pricing"]:
            if only and load(f"pricing/{provider}.json", ref).get(m) == docs["pricing"][m]:
                continue
            if m not in docs["general"] and m != "default":
                warn(f"pricing/{provider}.json", m, "no matching entry in general/ (fine only if intentionally pricing-only)")


def changed_providers(base):
    out = subprocess.run(["git", "diff", "--name-only", f"{base}...HEAD", "--", "pricing", "general"],
                         capture_output=True, text=True).stdout.split()
    wt = subprocess.run(["git", "diff", "--name-only", "HEAD", "--", "pricing", "general"],
                        capture_output=True, text=True).stdout.split()
    return sorted({os.path.splitext(os.path.basename(p))[0] for p in out + wt})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("providers", nargs="*", help="provider file stems, e.g. openai x-ai")
    ap.add_argument("--changed", action="store_true", help="only check providers/models changed vs --base")
    ap.add_argument("--base", default="origin/main")
    a = ap.parse_args()
    providers = changed_providers(a.base) if a.changed else a.providers
    if not providers:
        print("No providers to check.")
        return 0
    for p in providers:
        validate(p, only=a.changed, ref=a.base if a.changed else None)
    print("\n".join(errors + warns) or "OK: no findings")
    print(f"\n{len(errors)} error(s), {len(warns)} warning(s) across: {', '.join(providers)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
