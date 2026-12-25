import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { chmod, mkdtemp, rm, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";
import { isRecoverableStartError, pythonExitError, startWithPython } from "../src/python-discovery.js";
import { startupReasonCode } from "../src/startup-diagnostics.js";

const denial = () => Object.assign(new Error("spawn EPERM"), { code: "EPERM", syscall: "spawn python" });

test("a refused start skips the version probe and tries the other interpreters", async () => {
  const tried: string[] = [];
  const result = await startWithPython("win32", async (candidate) => {
    tried.push([candidate.command, ...candidate.prefixArgs].join(" "));
    if (candidate.command === "py") throw denial();
    return "started";
  }, { override: "", probe: async () => { throw new Error("must not probe"); } });
  assert.equal(result, "started");
  assert.deepEqual(tried, ["py -3", "python"]);
});

test("a refusal outranks an unsupported interpreter, because it can be temporary", async () => {
  await assert.rejects(startWithPython("win32", async (candidate) => {
    if (candidate.command === "py") throw denial();
    throw new Error("bridge-restarted");
  }, { override: "", probe: async () => "3.9" }), { code: "EPERM" });
});

test("only refusals and timeouts keep the server running without Python", () => {
  assert.equal(isRecoverableStartError(denial()), true);
  assert.equal(isRecoverableStartError(new Error("bridge-startup-timeout")), true);
  for (const permanent of ["bridge-restarted", "python-3.11-unavailable", "state-path-inside-plugin"]) {
    assert.equal(isRecoverableStartError(new Error(permanent)), false, permanent);
  }
  assert.equal(isRecoverableStartError(Object.assign(new Error("x"), { code: "EPERM", syscall: "mkdir" })), false);
});

test("a Windows launcher that cannot create the Python process counts as a refusal", () => {
  const refused = pythonExitError(101, "bridge-restarted", "win32");
  assert.equal(isRecoverableStartError(refused), true);
  assert.equal(startupReasonCode(refused), "python-launch-failed");
  for (const [code, platform] of [[101, "linux"], [1, "win32"], [0, "win32"], [null, "win32"]] as const) {
    const other = pythonExitError(code, "bridge-restarted", platform);
    assert.equal(other.message, "bridge-restarted", `${platform} ${code}`);
    assert.equal(isRecoverableStartError(other), false, `${platform} ${code}`);
  }
});

test("the server stays available when only the Windows launcher starts", { timeout: 60_000, skip: process.platform !== "win32" }, async () => {
  const parent = path.resolve(import.meta.dirname, "..");
  const pluginRoot = path.basename(parent) === "mcp" ? path.resolve(parent, "..") : parent;
  const root = await mkdtemp(path.join(os.tmpdir(), "wsr-launcher-"));
  // 用 Node 扮演啟動器：行程建立成功，但和 py.exe 開不了 Python 時一樣以 101 結束。
  const preload = path.join(root, "launcher.cjs");
  await writeFile(preload, 'if (process.argv.includes("serve-jsonl")) process.exit(101);\n');
  const client = new Client({ name: "launcher-denied-test", version: "1.0.0" });
  try {
    await client.connect(new StdioClientTransport({
      command: process.execPath, args: [path.join(pluginRoot, "mcp/server.bundle.mjs")], cwd: pluginRoot,
      env: { ...process.env as Record<string, string>, WORKFLOW_SKILL_ROUTER_DATA_DIR: path.join(root, "state"),
        WORKFLOW_SKILL_ROUTER_PYTHON: process.execPath, NODE_OPTIONS: `--require "${preload.replaceAll("\\", "/")}"` },
      stderr: "pipe",
    }));
    const refused = await client.callTool({ name: "plan_work", arguments: { objective: "Fix the typo" } });
    assert.equal(refused.isError, true);
    const details = JSON.parse((refused.content as { text: string }[])[0].text);
    assert.equal(details.code, "bridge-unavailable");
    assert.equal(details.reason_code, "python-launch-failed");
  } finally {
    await client.close();
    await rm(root, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  }
});

test("the server stays available while Python is refused and explains the next step", { timeout: 60_000 }, async () => {
  const parent = path.resolve(import.meta.dirname, "..");
  const pluginRoot = path.basename(parent) === "mcp" ? path.resolve(parent, "..") : parent;
  const root = await mkdtemp(path.join(os.tmpdir(), "wsr-denied-"));
  const windows = process.platform === "win32";
  const interpreter = path.join(root, windows ? "python-denied.exe" : "python-denied");
  await writeFile(interpreter, windows ? "" : "#!/bin/sh\nexec python3 \"$@\"\n", { mode: 0o644 });
  // S-1-1-0 is Everyone; the name itself is localized.
  if (windows) execFileSync("icacls", [interpreter, "/deny", "*S-1-1-0:(X)"], { stdio: "ignore" });
  const client = new Client({ name: "startup-denied-test", version: "1.0.0" });
  try {
    await client.connect(new StdioClientTransport({
      command: process.execPath, args: [path.join(pluginRoot, "mcp/server.bundle.mjs")], cwd: pluginRoot,
      env: { ...process.env as Record<string, string>, WORKFLOW_SKILL_ROUTER_DATA_DIR: path.join(root, "state"),
        WORKFLOW_SKILL_ROUTER_PYTHON: interpreter },
      stderr: "pipe",
    }));
    assert.ok((await client.listTools()).tools.some((tool) => tool.name === "plan_work"));
    const plan = () => client.callTool({ name: "plan_work", arguments: { objective: "Fix the typo" } });
    const refused = await plan();
    assert.equal(refused.isError, true);
    const details = JSON.parse((refused.content as { text: string }[])[0].text);
    assert.equal(details.code, "bridge-unavailable");
    assert.match(details.reason_code, /^spawn-e(perm|acces)$/);
    assert.match(details.fallback_action, /skill-only-fallback/);
    assert.ok(!JSON.stringify(refused).includes(root));
    if (!windows) {
      await chmod(interpreter, 0o755);
      assert.notEqual((await plan()).isError, true, "the same server recovers once Python may start");
    }
  } finally {
    await client.close();
    await rm(root, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  }
});
