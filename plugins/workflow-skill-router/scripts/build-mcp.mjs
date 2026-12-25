import { build } from "esbuild";
import fs from "node:fs";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "..");
const tests = process.argv.includes("--tests");
const outputIndex = process.argv.indexOf("--output");
const explicitOutput = outputIndex === -1 ? null : process.argv[outputIndex + 1];
const sdkServerIndex = path.join(
  root,
  "node_modules",
  "@modelcontextprotocol",
  "sdk",
  "dist",
  "esm",
  "server",
  "index.js",
);
const cfWorkerProvider = path.join(root, "mcp", "src", "cfworker-json-schema-provider.ts");
if (outputIndex !== -1 && !explicitOutput) throw new Error("--output requires a path");
if (tests && explicitOutput) throw new Error("--output cannot be combined with --tests");
// Read from disk so a new test file can never be skipped silently.
const testDirectory = path.join(root, "mcp", "test");
const testSources = tests
  ? fs.readdirSync(testDirectory).filter((name) => /\.test\.(ts|js)$/.test(name)).sort()
  : [];
const entries = tests
  ? testSources.map((name) => ({ in: path.join(testDirectory, name), out: path.join(root, ".test-build", name.replace(/\.(ts|js)$/, ".mjs")) }))
  : [{ in: path.join(root, "mcp", "src", "server.ts"), out: explicitOutput ? path.resolve(explicitOutput) : path.join(root, "mcp", "server.bundle.mjs") }];
for (const entry of entries) {
  fs.mkdirSync(path.dirname(entry.out), { recursive: true });
  await build({
    entryPoints: [entry.in],
    outfile: entry.out,
    platform: "node",
    format: "esm",
    target: "node24",
    bundle: true,
    // SDK Client transport uses cross-spawn; keep that test-only dependency
    // in its native Node module format instead of bundling CommonJS into ESM.
    external: tests && fs.readFileSync(entry.in, "utf8").includes("@modelcontextprotocol/sdk/client/") ? ["@modelcontextprotocol/sdk/*"] : [],
    sourcemap: false,
    logLevel: "warning",
    plugins: [{
      name: "replace-mcp-sdk-ajv-provider",
      setup(buildContext) {
        buildContext.onResolve({ filter: /ajv-provider\.js$/ }, (args) => (
          args.importer === sdkServerIndex ? { path: cfWorkerProvider } : undefined
        ));
      },
    }],
  });
}
