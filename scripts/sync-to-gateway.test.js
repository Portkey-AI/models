const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');

function sync(t, before, after) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'pricing-sync-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const gateway = path.join(root, 'gateway');
  const target = path.join(gateway, 'src/services/winky/configs');
  const script = path.join(root, 'scripts/sync-to-gateway.js');
  for (const dir of [target, path.dirname(script), path.join(root, 'pricing')]) {
    fs.mkdirSync(dir, { recursive: true });
  }
  fs.copyFileSync(path.join(__dirname, 'sync-to-gateway.js'), script);
  fs.writeFileSync(path.join(target, 'example.json'), JSON.stringify(before));
  fs.writeFileSync(path.join(root, 'pricing/example.json'), JSON.stringify(after));
  execFileSync(process.execPath, [script, gateway]);
  assert.deepEqual(JSON.parse(fs.readFileSync(path.join(target, 'example.json'), 'utf8')), after);
  return fs.readFileSync(path.join(gateway, 'SYNC_CHANGELOG.md'), 'utf8');
}

test('itemizes standard and batch rates separately in catalog units', (t) => {
  const config = (regular, batch) => ({
    chat: {
      pricing_config: {
        pay_as_you_go: { request_token: { price: regular }, response_token: { price: 1 } },
        batch_config: { request_token: { price: batch } },
      },
    },
  });
  const log = sync(t, config(0.0004, 0.0002), config(0.0005, 0.00025));
  assert.ok(log.includes('| Old (cents) | New (cents) |'));
  assert.ok(log.includes('| pay_as_you_go.request_token | 0.0004 | 0.0005 |'));
  assert.ok(log.includes('| batch_config.request_token | 0.0002 | 0.00025 |'));
  assert.ok(!log.includes('response_token'));
});

test('distinguishes a free unit from a missing unit, including nested image pricing', (t) => {
  const before = { vision: { pricing_config: { pay_as_you_go: { additional_units: { search: { price: 0 } } } } } };
  const after = { vision: { pricing_config: { pay_as_you_go: { image: { hd: { large: { price: 0 } } } } } } };
  const log = sync(t, before, after);
  assert.ok(log.includes('| pay_as_you_go.additional_units.search | 0 | - |'));
  assert.ok(log.includes('| pay_as_you_go.image.hd.large | - | 0 |'));
});

test('keeps the config-only fallback and handles null pricing', (t) => {
  const before = { chat: { pricing_config: null }, embed: { pricing_config: { currency: 'USD' } } };
  const after = {
    chat: { pricing_config: { fixed_cost: { request: { price: 0.5 } } } },
    embed: { pricing_config: {} },
  };
  const log = sync(t, before, after);
  assert.ok(log.includes('| fixed_cost.request | - | 0.5 |'));
  assert.ok(log.includes('| `embed` | (config changed) | - | - |'));
});
