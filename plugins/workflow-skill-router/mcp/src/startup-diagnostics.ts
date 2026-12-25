import { HostConfigurationError } from "./host.js";
import { PythonDiscoveryError } from "./python-discovery.js";

export const PYTHON_STARTUP_FAILURE = "Workflow Skill Router：Python runtime 不可用；MCP server 無法啟動。請改用獨立安裝的 Skill-only 模式。\n";
export const HOST_STARTUP_FAILURE = "Workflow Skill Router：WORKFLOW_SKILL_ROUTER_HOST 不受支援；MCP server 無法啟動。請設定為 codex 或 claude-code，或移除這個變數。\n";
export const GENERIC_STARTUP_FAILURE = "Workflow Skill Router：MCP 啟動失敗。請確認本機狀態目錄、檔案系統權限與 Plugin 安裝設定後再試。\n";

// 只有這份清單內的原因會輸出；其他錯誤訊息可能含本機路徑，一律記為 unclassified。
const PUBLIC_REASONS = new Set([
  "bridge-closed",
  "bridge-protocol-error",
  "bridge-readiness-failed",
  "bridge-restarted",
  "bridge-startup-timeout",
  "python-launch-failed",
  "python-probe-failed",
  "python-probe-timeout",
  "python-version-probe-invalid",
  "state-path-inside-plugin",
]);

export function startupReasonCode(error: unknown): string {
  if (error instanceof HostConfigurationError) return "host-unsupported";
  if (error instanceof PythonDiscoveryError) return "python-3.11-unavailable";
  if (!(error instanceof Error)) return "unclassified";
  const { code, syscall } = error as NodeJS.ErrnoException;
  if (code && /^E[A-Z]{2,15}$/.test(code)) {
    return `${syscall?.startsWith("spawn") ? "spawn" : "filesystem"}-${code.toLowerCase()}`;
  }
  return PUBLIC_REASONS.has(error.message) ? error.message : "unclassified";
}

export const BRIDGE_UNAVAILABLE = "bridge-unavailable";

/** The server keeps running, because the Python process may start on the next attempt. */
export function startupPostponedMessage(error: unknown) {
  return "Workflow Skill Router: Python was refused by the operating system or did not answer in time. "
    + `The next tool call tries again. Reason code: ${startupReasonCode(error)}\n`;
}

/** Public-safe tool error: a reason code and the next step, never a local path. */
export function bridgeUnavailableDetails(error: unknown) {
  return {
    code: BRIDGE_UNAVAILABLE,
    reason_code: startupReasonCode(error),
    fallback_action: "Retry once. If it fails again, report skill-only-fallback and continue without durable state.",
  };
}

export function startupFailureMessage(error: unknown) {
  const message = error instanceof HostConfigurationError
    ? HOST_STARTUP_FAILURE
    : error instanceof PythonDiscoveryError ? PYTHON_STARTUP_FAILURE : GENERIC_STARTUP_FAILURE;
  return `${message}Workflow Skill Router: MCP server could not start. Reason code: ${startupReasonCode(error)}\n`;
}
