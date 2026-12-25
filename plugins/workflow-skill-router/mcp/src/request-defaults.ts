import { createHash, randomUUID } from "node:crypto";

type Arguments = Record<string, unknown>;

const sha256 = (value: string) => createHash("sha256").update(value, "utf8").digest("hex");

const canonical = (value: unknown): string => {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value !== null && typeof value === "object") {
    const entries = Object.entries(value).filter(([, item]) => item !== undefined);
    return `{${entries.sort(([left], [right]) => (left < right ? -1 : 1))
      .map(([key, item]) => `${JSON.stringify(key)}:${canonical(item)}`).join(",")}}`;
  }
  return JSON.stringify(value);
};

/** The same workspace always gets the same session, so a later process can continue a plan. */
export function workspaceSessionId(trustedRoots: readonly string[], cwd = process.cwd()) {
  return `workspace-${sha256(trustedRoots.length > 0 ? trustedRoots.join("\n") : cwd).slice(0, 16)}`;
}

/**
 * Fills the bookkeeping fields a caller left out. Values the caller did send are never
 * changed, and none of these defaults grants authority.
 */
export function applyRequestDefaults(
  name: string,
  arguments_: Arguments,
  accepts: ReadonlySet<string>,
  sessionId: string,
  newId: () => string = randomUUID,
): Arguments {
  const result: Arguments = { ...arguments_ };
  result.context = {
    session_id: sessionId,
    actor: "local-user",
    runtime_policy_snapshot_id: "host-default",
    ...(arguments_.context as Arguments | undefined),
  };
  if (name === "propose_support_consent" || name === "transition_support_consent") {
    // Both calls derive the same scope and fingerprint from the Phase, so consent still
    // expires when the Phase, the scope, or a revision changes.
    const prefix = name === "propose_support_consent" ? "" : "current_";
    result[`${prefix}scope_anchor_id`] ??= result[`${prefix}phase_id`];
    result[`${prefix}context_fingerprint`] ??= `sha256:${sha256(
      `${result[`${prefix}phase_id`]}\0${result[`${prefix}scope_anchor_id`]}`,
    )}`;
  }
  const observation = arguments_.observation;
  if (name === "record_work_event" && observation !== null && typeof observation === "object"
    && "transition" in observation) {
    // The schema already rejected a submit that does not say which checks were completed.
    result.observation = { check_ids: [], ...observation };
  }
  if (accepts.has("idempotency_key") && result.idempotency_key === undefined) {
    // A command bound to a state version is a retry when it repeats exactly, so it must replay
    // instead of running twice. Without that binding (a new plan, a rollback) the same words
    // can be a new request, and replaying would return an outdated result.
    result.idempotency_key = accepts.has("expected_state_version") && name !== "plan_work"
      ? `auto-${sha256(canonical({ name, ...result, correlation_id: undefined })).slice(0, 40)}`
      : `auto-${newId()}`;
  }
  if (accepts.has("correlation_id")) result.correlation_id ??= result.idempotency_key;
  return result;
}
