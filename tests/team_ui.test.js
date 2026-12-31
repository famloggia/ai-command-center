const test = require("node:test");
const assert = require("node:assert/strict");
const {warning} = require("../acc/team_ui.js");
const plan = {ceiling:5000, sizing:{provisional:false}};
const choice = {tokens:[2500,4200], excluded_by:[]};

test("developer budget must cover the upper estimate within the original cap", () => {
  for (const n of [4200, 5000]) assert.equal(warning(plan, choice, n), "");
  for (const n of [NaN, -1, 4199, 4200.5, 5001]) assert.ok(warning(plan, choice, n));
});

test("incomplete inputs block approval", () => {
  assert.ok(warning({...plan, ceiling:null}, choice, 5000));
  assert.ok(warning({...plan, sizing:{provisional:true}}, choice, 5000));
  assert.ok(warning(plan, {...choice, tokens:null}, 5000));
});

test("budget cannot override exclusions", () => {
  for (const reason of ["owner_limit", "cpu_slots", "memory", "token_budget", "unknown_capacity_or_tokens"])
    assert.ok(warning(plan, {...choice, excluded_by:[reason]}, 5000));
});
