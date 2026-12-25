import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { mkdir, mkdtemp, rm, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";
import { applyRequestDefaults, workspaceSessionId } from "../src/request-defaults.js";

const versioned = new Set(["expected_state_version", "idempotency_key", "correlation_id"]);
const unversioned = new Set(["idempotency_key", "correlation_id"]);

test("values the caller sent are never changed", () => {
  const given = {
    context: { session_id: "mine", actor: "me", runtime_policy_snapshot_id: "policy" },
    idempotency_key: "key", correlation_id: "trace", current_phase_id: "p",
    current_scope_anchor_id: "scope", current_context_fingerprint: "sha256:given",
  };
  assert.deepEqual(applyRequestDefaults("transition_support_consent", given, versioned, "other"), given);
  assert.deepEqual(applyRequestDefaults("get_next_work", { context: { actor: "me" } }, new Set(), "s"), {
    context: { session_id: "s", actor: "me", runtime_policy_snapshot_id: "host-default" },
  });
});

test("only an exact retry of a version-bound command replays", () => {
  const key = (name: string, arguments_: Record<string, unknown>, accepts: Set<string>) =>
    applyRequestDefaults(name, arguments_, accepts, "s").idempotency_key;
  const event = { workflow_run_id: "w", expected_state_version: 1 };
  assert.equal(key("record_work_event", event, versioned), key("record_work_event", { ...event }, versioned));
  assert.notEqual(
    key("record_work_event", event, versioned),
    key("record_work_event", { ...event, expected_state_version: 2 }, versioned),
  );
  assert.notEqual(key("record_work_event", event, versioned), key("evaluate_gate", event, versioned));
  const plan = { objective: "Fix it", expected_state_version: 0 };
  assert.notEqual(key("plan_work", plan, versioned), key("plan_work", plan, versioned));
  const rollback = { source_revision_id: "r" };
  assert.notEqual(
    key("rollback_profile_revision", rollback, unversioned),
    key("rollback_profile_revision", rollback, unversioned),
  );
});

test("derived consent scope matches between proposal and decision and follows the Phase", () => {
  const proposal = applyRequestDefaults("propose_support_consent", { phase_id: "design" }, versioned, "s");
  const decide = (phase: string) =>
    applyRequestDefaults("transition_support_consent", { current_phase_id: phase }, versioned, "s");
  assert.match(String(proposal.context_fingerprint), /^sha256:[0-9a-f]{64}$/);
  assert.equal(proposal.context_fingerprint, decide("design").current_context_fingerprint);
  assert.equal(proposal.scope_anchor_id, decide("design").current_scope_anchor_id);
  assert.notEqual(proposal.context_fingerprint, decide("build").current_context_fingerprint);
});

test("the default session is stable per workspace and does not reveal its path", () => {
  assert.equal(workspaceSessionId(["/work/a"]), workspaceSessionId(["/work/a"], "/elsewhere"));
  assert.notEqual(workspaceSessionId(["/work/a"]), workspaceSessionId(["/work/b"]));
  assert.match(workspaceSessionId([], "/private/name"), /^workspace-[0-9a-f]{16}$/);
});

const connect = async (state: string, extra: Record<string, string> = {}) => {
  const parent = path.resolve(import.meta.dirname, "..");
  const pluginRoot = path.basename(parent) === "mcp" ? path.resolve(parent, "..") : parent;
  const { WORKFLOW_SKILL_ROUTER_TOOLS: _ignored, ...inherited } = process.env;
  const client = new Client({ name: "request-defaults-test", version: "1.0.0" });
  await client.connect(new StdioClientTransport({
    command: process.execPath, args: [path.join(pluginRoot, "mcp/server.bundle.mjs")], cwd: pluginRoot,
    env: { ...inherited as Record<string, string>, WORKFLOW_SKILL_ROUTER_DATA_DIR: state, ...extra },
    stderr: "pipe",
  }));
  const call = async (name: string, arguments_: Record<string, unknown>) => {
    const result = await client.callTool({ name, arguments: arguments_ });
    assert.notEqual(result.isError, true, JSON.stringify(result));
    return result.structuredContent as Record<string, any>;
  };
  return { client, call };
};

test("a plan runs, resumes in a new process, and passes its gate from required fields only", { timeout: 60_000 }, async () => {
  const root = await mkdtemp(path.join(os.tmpdir(), "wsr-defaults-"));
  let connection = await connect(root);
  try {
    const plan = await connection.call("plan_work", { objective: "Fix the typo in the README" });
    const workflow_run_id = plan.workflow_run_id;
    const ready = await connection.call("get_next_work", { workflow_run_id });
    assert.equal(ready.status, "ready");
    const { work_item_id, phase_id } = ready.work_item;
    const record = (transition: string, version: number, more: Record<string, unknown> = {}) => ({
      workflow_run_id, phase_id, expected_state_version: version,
      observation: { work_item_id, transition, ...more },
    });
    const started = await connection.call("record_work_event", record("start", ready.state_version));
    const retried = await connection.call("record_work_event", record("start", ready.state_version));
    assert.equal(retried.replayed, true);
    assert.equal(retried.resulting_state_version, started.resulting_state_version);

    await connection.client.close();
    connection = await connect(root);
    const resumed = await connection.call("get_next_work", { workflow_run_id });
    assert.equal(resumed.status, "in-progress");
    assert.equal(resumed.work_item.work_item_id, work_item_id);
    assert.equal(resumed.state_version, started.resulting_state_version);

    const silent = await connection.client.callTool({
      name: "record_work_event", arguments: record("submit", resumed.state_version),
    });
    assert.equal(silent.isError, true, "a submit must state which checks were completed");
    const submitted = await connection.call(
      "record_work_event", record("submit", resumed.state_version, { check_ids: resumed.required_check_ids }),
    );
    const gate = await connection.call("evaluate_gate", {
      workflow_run_id, phase_id, expected_state_version: submitted.resulting_state_version,
    });
    assert.equal(gate.passed, true);
    assert.equal(gate.host_transition_authorized, false);
  } finally {
    await connection.client.close();
    await rm(root, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  }
});

test("staged work runs to the end from phase IDs alone", { timeout: 60_000 }, async () => {
  const root = await mkdtemp(path.join(os.tmpdir(), "wsr-phases-"));
  const { client, call } = await connect(root);
  try {
    const objective = "Fix the date parser, then add regression tests";
    const unplanned = await call("plan_work", { objective });
    assert.equal(unplanned.routing_envelope, "phased");
    const blocked = await call("get_next_work", { workflow_run_id: unplanned.workflow_run_id });
    assert.equal(blocked.status, "decomposition-required");

    const { workflow_run_id, planned_skill_tree } = await call("plan_work", { objective, phases: ["fix", "test"] });
    assert.deepEqual(planned_skill_tree.map((phase: any) => [phase.phase_id, phase.primary_skill_id]), [["fix", null], ["test", null]]);
    for (const phase_id of ["fix", "test"]) {
      const ready = await call("get_next_work", { workflow_run_id });
      assert.equal(ready.work_item.phase_id, phase_id);
      const record = (transition: string, version: number, more = {}) => call("record_work_event", {
        workflow_run_id, phase_id, expected_state_version: version,
        observation: { work_item_id: ready.work_item.work_item_id, transition, ...more },
      });
      const started = await record("start", ready.state_version);
      const submitted = await record("submit", started.resulting_state_version, { check_ids: ready.required_check_ids });
      const gate = await call("evaluate_gate", {
        workflow_run_id, phase_id, expected_state_version: submitted.resulting_state_version,
      });
      assert.equal(gate.passed, true);
    }
    assert.equal((await call("get_next_work", { workflow_run_id })).status, "no-ready-work");
  } finally {
    await client.close();
    await rm(root, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  }
});

test("Memory tools appear only after the user adds a policy", { timeout: 60_000 }, async () => {
  const root = await mkdtemp(path.join(os.tmpdir(), "wsr-toolset-"));
  const count = async (extra?: Record<string, string>) => {
    const { client } = await connect(root, extra);
    try { return (await client.listTools()).tools.length; } finally { await client.close(); }
  };
  try {
    assert.equal(await count(), 7);
    assert.equal(existsSync(path.join(root, "memory")), false);
    assert.equal(await count({ WORKFLOW_SKILL_ROUTER_TOOLS: "all" }), 20);
    await mkdir(path.join(root, "config"));
    await writeFile(path.join(root, "config", "workflow-memory.yaml"), "mode: disabled\n");
    assert.equal(await count(), 15);
  } finally {
    await rm(root, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  }
});
