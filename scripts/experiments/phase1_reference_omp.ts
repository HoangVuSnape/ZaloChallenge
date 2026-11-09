/* Development-only OMP SDK transport. Requires Bun and @oh-my-pi/pi-coding-agent
 * 18.18.3 installed in the directory supplied as the first argument. The SDK
 * declares Bun >=1.4.4; Bun 1.3.12 can import it locally but is unsupported.
 * stdin is the question prompt; stdout is a JSONL event and request stream.
 */
import { readFileSync } from "node:fs";
import { resolve, join } from "node:path";
import { pathToFileURL } from "node:url";

const [sdkRootArg, modelSelector, thinking, systemPath] = process.argv.slice(2);
if (!sdkRootArg || !modelSelector || !thinking || !systemPath) {
  throw new Error("Expected SDK root, provider/model, thinking level, system prompt file");
}
if (!/^openai-codex\/gpt-[a-zA-Z0-9.-]+$/.test(modelSelector)) {
  throw new Error("Only exact openai-codex GPT models are supported");
}
const sdkRoot = resolve(sdkRootArg);
const packagePath = join(sdkRoot, "node_modules/@oh-my-pi/pi-coding-agent/package.json");
const packageInfo = JSON.parse(readFileSync(packagePath, "utf8"));
if (packageInfo.version !== "18.18.3") throw new Error("OMP SDK version must be 18.18.3");
// SDK location is selected by the operator and stays outside the inference image.
const sdk = await import(pathToFileURL(resolve(sdkRoot, "node_modules/@oh-my-pi/pi-coding-agent", packageInfo.main)).href);
const { createAgentSession, discoverAuthStorage, ModelRegistry, SessionManager, Settings } = sdk;
const authStorage = await discoverAuthStorage();
const modelRegistry = new ModelRegistry(authStorage);
await modelRegistry.refresh();
const model = modelRegistry.getAvailable().find((m: {provider: string; id: string}) => `${m.provider}/${m.id}` === modelSelector);
if (!model) throw new Error("Requested exact model is not available with discovered authentication");
const systemPrompt = readFileSync(systemPath, "utf8");
const prompt = await Bun.stdin.text();
const settings = Settings.isolated({"retry.enabled": false, "compaction.enabled": false});
const sessionManager = SessionManager.inMemory();
let captured = 0;
const emit = (event: unknown) => process.stdout.write(JSON.stringify(event) + "\n");
// Restricted sessions bind only explicitly prepared factories; no ambient hooks.
const capture = {
  path: "<reference-payload-capture>",
  resolvedPath: "<reference-payload-capture>",
  error: null,
  factory: (pi: {on: (name: string, handler: (event: {payload: unknown}) => unknown) => void}) => {
    pi.on("before_provider_request", event => {
      emit({type: "provider_request", payload: event.payload});
      captured++;
      return event.payload;
    });
  },
};
const { session, extensionsResult } = await createAgentSession({
  authStorage, modelRegistry, model, thinkingLevel: thinking, settings, sessionManager,
  systemPrompt, toolNames: [], restrictToolNames: true, enableMCP: false, enableLsp: false,
  disableExtensionDiscovery: true, noContextFiles: true, skills: [], rules: [],
  contextFiles: [], promptTemplates: [], slashCommands: [], preloadedPreparedExtensions: [capture],
  disableModelFallback: true, disableServerSideFallback: true, cacheWarming: false,
  assertDispatchModel: (actual: {provider: string; id: string}) => {
    if (`${actual.provider}/${actual.id}` !== modelSelector) throw new Error("Unexpected dispatch model");
  },
});
if (extensionsResult.errors.length || extensionsResult.extensions.length !== 1) {
  await session.dispose();
  throw new Error("Could not install isolated request capture");
}
const unsubscribe = session.subscribe((event: unknown) => emit(event));
try {
  await session.prompt(prompt);
  if (!captured) throw new Error("No provider request captured; discard this result");
} finally {
  emit({type: "date_cwd_reminders", entries: sessionManager.getBranchView().filter(
    (entry: {type: string; customType?: string}) => entry.type === "custom" && entry.customType === "date-cwd-reminder",
  )});
  unsubscribe();
  await session.dispose();
}
