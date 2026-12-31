const test = require("node:test");
const assert = require("node:assert/strict");
const {createQueue} = require("../acc/approvals.js");
const config = {issue:1, slot:2, ttl:60, limit:3, allowed:["inspect","draft","check"],
                scopes:{review:[], read:["inspect"], draft:["inspect","draft"]}};
const target = {issue:1, slot:2, action:"draft"};
const states = (q, now=0) => q.snapshot(now).rows.map(r => r.state);

test("manual grants require the owner and are exact and single-use", () => {
  const q = createQueue(config);
  const id = q.request("draft", 0);
  assert.equal(q.decide(id, "developer", "approve", 1), false);
  assert.equal(q.decide(id, "owner", "approve", 2), true);
  for (const change of [{slot:3}, {issue:2}, {action:"inspect"}])
    assert.equal(q.consume(id, {...target,...change}, 3), false);
  assert.equal(q.consume(id, target, 4), true);
  assert.equal(q.consume(id, target, 5), false);
  assert.equal(q.snapshot(5).used, 1);
});

test("rejection is final and costs no quota", () => {
  const q = createQueue(config);
  const id = q.request("draft", 0);
  assert.ok(q.decide(id, "owner", "reject", 1));
  assert.equal(q.decide(id, "owner", "approve", 2), false);
  assert.equal(q.snapshot(2).used, 0);
});

test("expiry covers pending and approved requests at the exact boundary", () => {
  const q = createQueue(config);
  const id = q.request("draft", 0);
  const other = q.request("check", 0);
  assert.ok(q.decide(id, "owner", "approve", 59));
  assert.equal(q.consume(id, target, 60), false);
  assert.equal(q.decide(other, "owner", "approve", 60), false);
  assert.deepEqual(states(q, 60), ["expired", "expired"]);
  assert.throws(() => q.snapshot(59));
});

test("mode change revokes open grants without resetting the limit", () => {
  const q = createQueue(config);
  const id = q.request("draft", 0);
  q.request("check", 0);
  q.decide(id, "owner", "approve", 0);
  q.change("read", 0);
  assert.deepEqual(states(q), ["revoked", "revoked"]);
  assert.equal(q.consume(id, target, 0), false);
  assert.equal(q.snapshot(0).used, 1);
});

test("automatic scopes never include checks", () => {
  for (const mode of ["review", "read", "draft"]) {
    const q = createQueue(config);
    q.change(mode, 0);
    for (const action of config.allowed) q.request(action, 0);
    assert.deepEqual(states(q), config.allowed.map(a => config.scopes[mode].includes(a) ? "used" : "pending"));
  }
});

test("deny risks and unknown actions across modes", () => {
  for (const mode of ["review", "read", "draft"]) {
    const q = createQueue(config);
    q.change(mode, 0);
    for (const action of ["publish", "delete", "spend", "permissions", "export", "unknown-input"]) {
      const id = q.request(action, 0);
      assert.equal(q.decide(id, "owner", "approve", 0), false);
    }
    assert.ok(states(q).every(s => s === "blocked"));
    assert.ok(!JSON.stringify(q.snapshot(0)).includes("unknown-input"));
  }
});

test("quota covers automatic and owner decisions and outstanding requests", () => {
  const q = createQueue({...config, limit:2});
  q.change("read", 0);
  const a = q.request("draft", 0);
  const b = q.request("check", 0);
  q.request("inspect", 0);
  assert.ok(q.decide(a, "owner", "approve", 0));
  assert.equal(q.decide(b, "owner", "approve", 0), false);
  q.request("inspect", 0);
  assert.deepEqual(states(q), ["approved", "blocked", "used", "blocked"]);
  assert.equal(q.snapshot(0).used, 2);
});

test("role scope overrides mode and duplicate requests cannot grant twice", () => {
  const q = createQueue({...config, allowed:["inspect","check"]});
  q.change("draft", 0);
  for (const a of ["draft","check","check"]) q.request(a, 0);
  assert.deepEqual(states(q), ["blocked","pending","blocked"]);
  assert.throws(() => q.change("unknown", 0));
  assert.throws(() => createQueue({...config, ttl:0}));
});
