import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import os from "node:os";
import path from "node:path";
import { CfWorkerJsonSchemaValidator } from "./cfworker-json-schema-provider.js";
import { CoreBridgeError, CoreClient } from "./core-client.js";
import { resolveHost } from "./host.js";
import { applyRequestDefaults, workspaceSessionId } from "./request-defaults.js";
import { isRecoverableStartError } from "./python-discovery.js";
import { bridgeUnavailableDetails, startupPostponedMessage, startupFailureMessage } from "./startup-diagnostics.js";
import { TOOLSET_ENVIRONMENT_VARIABLE, selectToolDefinitions } from "./tool-definitions.js";
import { defaultDataDir, isMemoryInUse } from "./state-path.js";
import { TOOL_OUTPUT_SCHEMAS } from "./tool-output-schemas.js";
import { MEMORY_INPUT_SCHEMAS, isMemoryTool } from "./memory-tool-schemas.js";
import { PLAN_WORK_INPUT_SCHEMA } from "./tool-schemas.js";
import {
  WorkspaceRootTrustError,
  bindPlanWorkWorkspaceRoot,
  bindMemoryWorkspaceRoot,
  collectTrustedWorkspaceRoots,
} from "./workspace-roots.js";

export const MCP_SERVER_VERSION = "2.1.2";

const core = new CoreClient();
// Host 設定錯誤時在啟動 Python bridge 前 fail closed；Python core 也會再驗證一次。
try { resolveHost(); await core.start(); } catch (error) {
  if (!isRecoverableStartError(error)) {
    process.stderr.write(startupFailureMessage(error));
    process.exit(78);
  }
  // Host 只啟動一次 MCP server；暫時的拒絕或逾時不該讓整個 session 失去 Router。
  process.stderr.write(startupPostponedMessage(error));
}
const server = new McpServer(
  { name: "workflow-skill-router", version: MCP_SERVER_VERSION },
  { jsonSchemaValidator: new CfWorkerJsonSchemaValidator() },
);
const trustedWorkspaceRoots = async () => {
  let clientRoots: { uri: string }[] = [];
  if (server.server.getClientCapabilities()?.roots) {
    try {
      clientRoots = (await server.server.listRoots(undefined, { timeout: 2_000 })).roots;
    } catch {
      clientRoots = [];
    }
  }
  const configured = (process.env.WORKFLOW_SKILL_ROUTER_WORKSPACE_ROOTS ?? "")
    .split(path.delimiter)
    .filter(Boolean);
  return collectTrustedWorkspaceRoots(clientRoots, configured);
};
// Host 關閉 stdin 就代表 session 結束。完成進行中的呼叫後關閉 bridge，行程便會自行結束並釋放
// 資料庫檔案；若不處理，Host 只能等逾時後強制終止。
let hostDisconnected = false;
let activeCalls = 0;
const closeWhenIdle = () => { if (hostDisconnected && activeCalls === 0) void core.close(); };
process.stdin.once("end", () => { hostDisconnected = true; setImmediate(closeWhenIdle); });
// 同一個行程內固定不變：roots 之後即使改變，也不會讓進行中的 plan 換到另一個 session。
let sessionId: Promise<string> | undefined;
const defaultSessionId = () => (sessionId ??= trustedWorkspaceRoots().then((roots) => workspaceSessionId(roots)));
const memoryInUse = isMemoryInUse(defaultDataDir(process.platform, process.env, os.homedir()));
for (const definition of selectToolDefinitions(process.env[TOOLSET_ENVIRONMENT_VARIABLE], { memoryInUse })) {
  const acceptedFields = new Set(Object.keys(definition.inputSchema));
  server.registerTool(definition.name, {
    title: definition.title,
    description: definition.description,
    inputSchema: isMemoryTool(definition.name) ? MEMORY_INPUT_SCHEMAS[definition.name] : definition.inputSchema,
    outputSchema: definition.outputSchema,
    annotations: definition.annotations,
  },
    async (rawArguments: unknown) => {
      activeCalls += 1;
      try {
        const given = (rawArguments ?? {}) as Record<string, unknown>;
        const givenSession = (given.context as { session_id?: string } | undefined)?.session_id;
        const arguments_ = applyRequestDefaults(
          definition.name, given, acceptedFields, givenSession ?? await defaultSessionId(),
        );
        const boundArguments = definition.name === "plan_work"
          ? bindPlanWorkWorkspaceRoot(
            arguments_,
            await trustedWorkspaceRoots(),
          )
          : isMemoryTool(definition.name)
            ? bindMemoryWorkspaceRoot(definition.name, MEMORY_INPUT_SCHEMAS[definition.name].parse(arguments_), await trustedWorkspaceRoots())
            : arguments_;
        // MCP SDK registration accepts object shapes; parse after root binding to
        // enforce plan_work cross-field constraints declared with superRefine.
        const validatedArguments = definition.name === "plan_work"
          ? PLAN_WORK_INPUT_SCHEMA.parse(boundArguments)
          : isMemoryTool(definition.name)
            ? MEMORY_INPUT_SCHEMAS[definition.name].parse(boundArguments)
            : boundArguments;
        try {
          await core.start();
        } catch (error) {
          return {
            isError: true,
            content: [{ type: "text" as const, text: JSON.stringify(bridgeUnavailableDetails(error)) }],
          };
        }
        const rawResult = await core.call(definition.name, validatedArguments);
        const result = TOOL_OUTPUT_SCHEMAS[definition.name].parse(rawResult);
        return {
          content: [{ type: "text" as const, text: JSON.stringify(result) }],
          structuredContent: result as Record<string, unknown>,
        };
      } catch (error) {
        if (error instanceof CoreBridgeError && (error.code === "capability-unavailable" || error.code === "invalid-arguments")) {
          // Both carry a public-safe payload: a code and a reason, never the rejected input.
          return {
            isError: true,
            content: [{ type: "text" as const, text: JSON.stringify(error.details) }],
          };
        }
        if (error instanceof WorkspaceRootTrustError) {
          return {
            isError: true,
            content: [{ type: "text" as const, text: JSON.stringify({
              code: error.code,
              message: error.message,
              fallback_action: "Use an MCP Client root, configure WORKFLOW_SKILL_ROUTER_WORKSPACE_ROOTS, or omit workspace_root.",
            }) }],
          };
        }
        throw error;
      } finally {
        activeCalls -= 1;
        closeWhenIdle();
      }
    });
}
process.once("SIGINT", async () => { await core.close(); process.exit(0); });
process.once("SIGTERM", async () => { await core.close(); process.exit(0); });
await server.connect(new StdioServerTransport());
