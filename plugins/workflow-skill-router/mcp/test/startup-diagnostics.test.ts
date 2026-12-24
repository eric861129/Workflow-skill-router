import assert from "node:assert/strict";
import test from "node:test";
import { HostConfigurationError } from "../src/host.js";
import { PythonDiscoveryError } from "../src/python-discovery.js";
import {
  GENERIC_STARTUP_FAILURE,
  HOST_STARTUP_FAILURE,
  PYTHON_STARTUP_FAILURE,
  startupFailureMessage,
} from "../src/startup-diagnostics.js";

function expected(guidance: string, reason: string) {
  return `${guidance}Workflow Skill Router: MCP server could not start. Reason code: ${reason}\n`;
}

test("only a typed Python discovery failure receives Python guidance", () => {
  assert.equal(
    startupFailureMessage(new PythonDiscoveryError()),
    expected(PYTHON_STARTUP_FAILURE, "python-3.11-unavailable"),
  );
});

test("spawn OS errors receive generic startup remediation and a reason code", () => {
  for (const code of ["ENOENT", "EACCES", "EPERM"]) {
    const error = Object.assign(new Error(`spawn failed: ${code}`), {
      code,
      syscall: "spawn python",
    });
    assert.equal(
      startupFailureMessage(error),
      expected(GENERIC_STARTUP_FAILURE, `spawn-${code.toLowerCase()}`),
    );
  }
});

test("an unsupported host receives host configuration guidance", () => {
  assert.equal(
    startupFailureMessage(new HostConfigurationError("claude")),
    expected(HOST_STARTUP_FAILURE, "host-unsupported"),
  );
});

test("startup diagnostics never echo local paths or unknown error text", () => {
  const filesystem = Object.assign(new Error("EACCES: permission denied, mkdir '/home/someone/private'"), {
    code: "EACCES",
    syscall: "mkdir",
    path: "/home/someone/private",
  });
  assert.equal(startupFailureMessage(filesystem), expected(GENERIC_STARTUP_FAILURE, "filesystem-eacces"));
  for (const error of [new Error("failed at /home/someone/private"), "/home/someone/private", undefined]) {
    assert.equal(startupFailureMessage(error), expected(GENERIC_STARTUP_FAILURE, "unclassified"));
  }
});
