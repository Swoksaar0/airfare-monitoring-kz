import { parseTriggerDelivery } from "@neon/functions/triggers";

const DEFAULT_REPO = "Swoksaar0/airfare-monitoring-kz";
const DEFAULT_WORKFLOW_FILE = "collect_prices.yml";
const DEFAULT_REF = "main";
const DEFAULT_MODE = "hybrid";
const DISPATCH_TIMEOUT_MS = 15_000;

/** Trim whitespace and strip matching surrounding quotes from an env value. */
function cleanEnvValue(value: string | undefined): string {
  const trimmed = (value ?? "").trim();
  if (
    trimmed.length >= 2 &&
    ((trimmed.startsWith('"') && trimmed.endsWith('"')) ||
      (trimmed.startsWith("'") && trimmed.endsWith("'")))
  ) {
    return trimmed.slice(1, -1).trim();
  }
  return trimmed;
}

/**
 * Verify a Neon Function Trigger schedule delivery and trigger the
 * GitHub Actions airfare collection workflow via workflow_dispatch.
 */
export async function handleTriggerRequest(
  request: Request,
  env: Record<string, string | undefined> = process.env,
  fetchImpl: typeof fetch = fetch,
): Promise<Response> {
  const url = new URL(request.url);
  if (url.pathname !== "/trigger") {
    return Response.json({ ok: false, error: "not_found" }, { status: 404 });
  }
  if (request.method !== "POST") {
    return Response.json(
      { ok: false, error: "method_not_allowed" },
      { status: 405, headers: { Allow: "POST" } },
    );
  }

  const parsed = await parseTriggerDelivery(request);
  if (!parsed.ok) {
    const status = parsed.error === "invalid_body" ? 400 : 401;
    return Response.json({ ok: false, error: parsed.error }, { status });
  }

  if (parsed.invocation.type !== "schedule") {
    return Response.json(
      { ok: false, error: "unsupported_trigger_type" },
      { status: 400 },
    );
  }

  const invocationId = parsed.invocation.invocationId;
  const scheduledAt = parsed.invocation.data.scheduledAt;
  const triggerName = parsed.invocation.trigger.name;

  const token = cleanEnvValue(env.GITHUB_DISPATCH_TOKEN);
  const repo = cleanEnvValue(env.GITHUB_REPO) || DEFAULT_REPO;
  const workflowFile =
    cleanEnvValue(env.GITHUB_WORKFLOW_FILE) || DEFAULT_WORKFLOW_FILE;
  const ref = cleanEnvValue(env.GITHUB_REF) || DEFAULT_REF;
  const mode = cleanEnvValue(env.COLLECTION_MODE) || DEFAULT_MODE;

  if (!token) {
    console.error(
      JSON.stringify({
        event: "missing_github_dispatch_token",
        invocationId,
      }),
    );
    return Response.json(
      { ok: false, error: "missing_github_dispatch_token" },
      { status: 500 },
    );
  }

  const dispatchUrl = `https://api.github.com/repos/${repo}/actions/workflows/${encodeURIComponent(workflowFile)}/dispatches`;

  let response: Response;
  try {
    response = await fetchImpl(dispatchUrl, {
      method: "POST",
      headers: {
        Accept: "application/vnd.github+json",
        Authorization: `Bearer ${token}`,
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
        "User-Agent": "airfare-monitoring-kz-neon-cron",
      },
      body: JSON.stringify({
        ref,
        inputs: { mode },
      }),
      signal: AbortSignal.timeout(DISPATCH_TIMEOUT_MS),
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    console.error(
      JSON.stringify({
        event: "github_dispatch_network_error",
        invocationId,
        message,
      }),
    );
    return Response.json(
      { ok: false, error: "github_dispatch_network_error" },
      { status: 502 },
    );
  }

  if (response.status === 204 || response.ok) {
    console.log(
      JSON.stringify({
        event: "github_workflow_dispatched",
        invocationId,
        triggerName,
        scheduledAt,
        repo,
        workflowFile,
        ref,
        mode,
        githubStatus: response.status,
      }),
    );
    return Response.json(
      {
        ok: true,
        invocationId,
        scheduledAt,
        githubStatus: response.status,
      },
      { status: 200 },
    );
  }

  const upstreamBody = (await response.text()).slice(0, 500);
  console.error(
    JSON.stringify({
      event: "github_dispatch_failed",
      invocationId,
      githubStatus: response.status,
      upstreamBody,
    }),
  );
  return Response.json(
    {
      ok: false,
      error: "github_dispatch_failed",
      githubStatus: response.status,
    },
    { status: 502 },
  );
}

export default {
  async fetch(request: Request): Promise<Response> {
    return handleTriggerRequest(request);
  },
};
