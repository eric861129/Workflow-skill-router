import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdtemp, rm } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import test from "node:test";

const parent = path.resolve(import.meta.dirname, "..");
const pluginRoot = path.basename(parent) === "mcp" ? path.resolve(parent, "..") : parent;
const line = (message: Record<string, unknown>) => JSON.stringify({ jsonrpc: "2.0", ...message }) + "\n";

test("the server answers every request, then ends by itself and releases its files", { timeout: 60_000 }, async () => {
  const root = await mkdtemp(path.join(os.tmpdir(), "wsr-shutdown-"));
  const child = spawn(process.execPath, [path.join(pluginRoot, "mcp/server.bundle.mjs")], {
    cwd: pluginRoot, env: { ...process.env, WORKFLOW_SKILL_ROUTER_DATA_DIR: root }, stdio: ["pipe", "pipe", "pipe"],
  });
  try {
    let output = "";
    child.stdout.setEncoding("utf8").on("data", (chunk) => { output += chunk; });
    const exited = new Promise<number | null>((resolve) => { child.once("exit", resolve); });
    const flushed = new Promise((resolve) => { child.stdout.once("close", resolve); });
    // The Host sends everything and disconnects before the first answer exists.
    child.stdin.end(
      line({ id: 1, method: "initialize", params: {
        protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "shutdown-test", version: "1.0.0" },
      } })
      + line({ method: "notifications/initialized", params: {} })
      + line({ id: 2, method: "tools/call", params: { name: "plan_work", arguments: { objective: "Fix the typo" } } }),
    );
    assert.equal(await exited, 0);
    await flushed;
    const plan = output.trim().split("\n").map((text) => JSON.parse(text)).find((message) => message.id === 2);
    assert.match(plan.result.structuredContent.workflow_run_id, /^workflow/);
  } finally {
    child.kill();
    await rm(root, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  }
});
