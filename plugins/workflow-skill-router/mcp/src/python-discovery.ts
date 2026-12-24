import { spawn } from "node:child_process";

export type PythonCommand = Readonly<{ command: string; prefixArgs: readonly string[] }>;
export type Probe = (candidate: PythonCommand) => Promise<string>;

export class PythonDiscoveryError extends Error {
  constructor() {
    super("python-3.11-unavailable");
    this.name = "PythonDiscoveryError";
  }
}

export function candidates(platform: NodeJS.Platform): readonly PythonCommand[] {
  return platform === "win32"
    ? [{ command: "py", prefixArgs: ["-3.11"] }, { command: "python", prefixArgs: [] }]
    : [{ command: "python3", prefixArgs: [] }, { command: "python", prefixArgs: [] }];
}

const TRANSIENT_SPAWN_CODES = new Set(["EACCES", "EAGAIN", "EBUSY", "EPERM"]);
const SPAWN_RETRY_DELAYS_MS = [60, 180, 400, 800, 1_500] as const;

function isTransientSpawnError(error: unknown) {
  const { code, syscall } = (error ?? {}) as NodeJS.ErrnoException;
  return TRANSIENT_SPAWN_CODES.has(code ?? "") && Boolean(syscall?.startsWith("spawn"));
}

/**
 * Windows 的即時防護會短暫拒絕建立行程（EPERM）。Host 只在 session 開始時啟動一次 MCP
 * server，所以一次暫時失敗會讓整個 session 沒有 Router；這裡做有上限的重試。
 */
export async function retryTransientSpawn<T>(
  operation: () => Promise<T>,
  delays: readonly number[] = SPAWN_RETRY_DELAYS_MS,
): Promise<T> {
  for (const delay of delays) {
    try {
      return await operation();
    } catch (error) {
      if (!isTransientSpawnError(error)) throw error;
      await new Promise((resolve) => setTimeout(resolve, delay));
    }
  }
  return await operation();
}

export async function defaultProbe(candidate: PythonCommand): Promise<string> {
  return await retryTransientSpawn(() => probeVersion(candidate));
}

async function probeVersion(candidate: PythonCommand): Promise<string> {
  return await new Promise((resolve, reject) => {
    const child = spawn(candidate.command, [...candidate.prefixArgs, "-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"],
      { shell: false, stdio: ["ignore", "pipe", "ignore"] });
    let output = "";
    let timer: NodeJS.Timeout | undefined;
    const rejectProbe = (error: Error) => { if (timer) clearTimeout(timer); reject(error); };
    timer = setTimeout(() => { child.kill(); reject(new Error("python-probe-timeout")); }, 3000);
    child.stdout.setEncoding("utf8"); child.stdout.on("data", (chunk) => { output += chunk; });
    child.once("error", rejectProbe);
    child.once("close", (code) => { if (timer) clearTimeout(timer); code === 0 ? resolve(output.trim()) : reject(new Error("python-probe-failed")); });
  });
}

type PythonStartOptions = Readonly<{ probe?: Probe; override?: string }>;

/**
 * 直接用候選 Python 執行 `start`；成功就代表版本可用，不必另開行程詢問版本。
 * 只有失敗時才探測，用來分辨是直譯器不合適（換下一個）還是 Router 本身的錯誤（往外拋）。
 */
export async function startWithPython<T>(
  platform: NodeJS.Platform,
  start: (candidate: PythonCommand) => Promise<T>,
  { probe = defaultProbe, override = process.env.WORKFLOW_SKILL_ROUTER_PYTHON }: PythonStartOptions = {},
): Promise<T> {
  const choices = override ? [{ command: override, prefixArgs: [] as string[] }] : candidates(platform);
  let confirmedUnsupported = false;
  let lastFailure: Error | undefined;
  for (const choice of choices) {
    try {
      return await start(choice);
    } catch (startFailure) {
      let version: string;
      try {
        version = await probe(choice);
      } catch (error) {
        lastFailure = error instanceof Error ? error : new Error("python-probe-failed");
        continue;
      }
      const [major, minor] = version.split(".").map(Number);
      if (!Number.isInteger(major) || !Number.isInteger(minor)) {
        lastFailure = new Error("python-version-probe-invalid");
      } else if (major > 3 || (major === 3 && minor >= 11)) {
        // 直譯器沒問題但 bridge 在交握前結束：可能只是檔案或 DLL 暫時被鎖住，再試一次。
        if (startFailure instanceof Error && startFailure.message === "bridge-startup-timeout") throw startFailure;
        return await start(choice);
      } else {
        confirmedUnsupported = true;
      }
    }
  }
  if (confirmedUnsupported) throw new PythonDiscoveryError();
  throw lastFailure ?? new Error("python-probe-failed");
}
