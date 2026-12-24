import assert from "node:assert/strict";
import test from "node:test";
import {
  candidates,
  PythonDiscoveryError,
  retryTransientSpawn,
  startWithPython,
  type PythonCommand,
} from "../src/python-discovery.js";

const startFailure = new Error("bridge-restarted");
const failToStart = async (): Promise<string> => { throw startFailure; };

function spawnError(code: string) {
  return Object.assign(new Error(`spawn failed: ${code}`), { code, syscall: "spawn python" });
}

test("Python candidate order is stable on each platform", () => {
  assert.deepEqual(candidates("win32"), [
    { command: "py", prefixArgs: ["-3"] },
    { command: "python", prefixArgs: [] },
    { command: "py", prefixArgs: ["-3.11"] },
  ]);
  assert.deepEqual(candidates("linux"), [{ command: "python3", prefixArgs: [] }, { command: "python", prefixArgs: [] }]);
});

test("a candidate that starts is used without a separate version probe", async () => {
  let probes = 0;
  const started = await startWithPython("linux", async (candidate) => candidate.command, {
    probe: async () => { probes += 1; return "3.11"; },
    override: "",
  });
  assert.equal(started, "python3");
  assert.equal(probes, 0);
});

test("explicit override is one executable without shell parsing", async () => {
  const seen: PythonCommand[] = [];
  await startWithPython("win32", async (candidate) => { seen.push(candidate); }, { override: "C:/Python/python.exe --bad" });
  assert.deepEqual(seen, [{ command: "C:/Python/python.exe --bad", prefixArgs: [] }]);
});

test("a repeated Router failure on a supported Python is reported without trying another interpreter", async () => {
  const seen: string[] = [];
  await assert.rejects(
    startWithPython("linux", async (candidate) => { seen.push(candidate.command); return await failToStart(); }, {
      probe: async () => "3.12",
      override: "",
    }),
    (error: unknown) => error === startFailure,
  );
  assert.deepEqual(seen, ["python3", "python3"]);
});

test("a bridge that exits once before the handshake is started again", async () => {
  let starts = 0;
  const started = await startWithPython("linux", async (candidate) => {
    starts += 1;
    return starts === 1 ? await failToStart() : candidate.command;
  }, { probe: async () => "3.12", override: "" });
  assert.equal(started, "python3");
  assert.equal(starts, 2);
});

test("a startup timeout is reported without a second full wait", async () => {
  let starts = 0;
  await assert.rejects(
    startWithPython("linux", async () => { starts += 1; throw new Error("bridge-startup-timeout"); }, {
      probe: async () => "3.12",
      override: "",
    }),
    /bridge-startup-timeout/,
  );
  assert.equal(starts, 1);
});

test("an unsupported Python is skipped and only then receives typed guidance", async () => {
  await assert.rejects(
    startWithPython("linux", failToStart, { probe: async () => "3.10", override: "" }),
    { name: "PythonDiscoveryError", message: "python-3.11-unavailable" },
  );
  await assert.rejects(
    startWithPython("linux", failToStart, { probe: async () => "3.10", override: "" }),
    PythonDiscoveryError,
  );
  await assert.rejects(
    startWithPython("linux", failToStart, { probe: async () => "not-a-version", override: "" }),
    /python-version-probe-invalid/,
  );
});

test("OS execution errors survive when no candidate can run", async () => {
  for (const code of ["ENOENT", "EACCES", "EPERM"]) {
    const executionError = spawnError(code);
    await assert.rejects(
      startWithPython("linux", failToStart, { probe: async () => { throw executionError; }, override: "" }),
      (error: unknown) => error === executionError,
      code,
    );
  }
});

test("discovery keeps searching after one candidate cannot execute", async () => {
  const seen: string[] = [];
  const started = await startWithPython("linux", async (candidate) => {
    seen.push(candidate.command);
    if (candidate.command === "python3") throw spawnError("ENOENT");
    return candidate.command;
  }, { probe: async () => { throw spawnError("ENOENT"); }, override: "" });

  assert.deepEqual(seen, ["python3", "python"]);
  assert.equal(started, "python");
});

test("transient spawn denials are retried within a fixed bound", async () => {
  let attempts = 0;
  const recovered = await retryTransientSpawn(async () => {
    attempts += 1;
    if (attempts < 3) throw spawnError("EPERM");
    return "started";
  }, [0, 0, 0]);
  assert.equal(recovered, "started");
  assert.equal(attempts, 3);

  attempts = 0;
  await assert.rejects(
    retryTransientSpawn(async () => { attempts += 1; throw spawnError("EPERM"); }, [0, 0, 0]),
    /spawn failed: EPERM/,
  );
  assert.equal(attempts, 4);
});

test("permanent failures and non-spawn permission errors are not retried", async () => {
  for (const failure of [
    spawnError("ENOENT"),
    new Error("bridge-restarted"),
    Object.assign(new Error("mkdir denied"), { code: "EACCES", syscall: "mkdir" }),
  ]) {
    let attempts = 0;
    await assert.rejects(
      retryTransientSpawn(async () => { attempts += 1; throw failure; }, [0, 0, 0]),
      (error: unknown) => error === failure,
    );
    assert.equal(attempts, 1);
  }
});
