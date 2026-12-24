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

export function startupFailureMessage(error: unknown) {
  const message = error instanceof HostConfigurationError
    ? HOST_STARTUP_FAILURE
    : error instanceof PythonDiscoveryError ? PYTHON_STARTUP_FAILURE : GENERIC_STARTUP_FAILURE;
  return `${message}Workflow Skill Router: MCP server could not start. Reason code: ${startupReasonCode(error)}\n`;
}
