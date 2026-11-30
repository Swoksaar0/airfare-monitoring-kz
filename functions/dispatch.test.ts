import test from "node:test";
import assert from "node:assert/strict";
import { handleTriggerRequest } from "./dispatch.ts";

function buildValidTriggerRequest(overrides: {
  url?: string;
  method?: string;
  headerInvocationId?: string | null;
  body?: unknown;
} = {}): Request {
  const url = overrides.url ?? "https://example.neon.tech/trigger";
  const method = overrides.method ?? "POST";
  const body =
    overrides.body ??
    {
      version: 1,
      invocation_id: "inv-123",
      trigger: {
        type: "schedule",
        id: "trg-1",
        name: "collect-schedule",
      },
      data: {
        scheduled_at: "2026-12-01T04:23:00Z",
      },
    };

  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (overrides.headerInvocationId !== null) {
    headers["x-neon-trigger-invocation-id"] =
      overrides.headerInvocationId ?? "inv-123";
  }

  return new Request(url, {
    method,
    headers,
    body: method === "GET" ? undefined : JSON.stringify(body),
  });
}

test("rejects non-POST request on /trigger with 405", async () => {
  const req = buildValidTriggerRequest({ method: "GET" });
  const res = await handleTriggerRequest(req, {});
  assert.equal(res.status, 405);
  assert.equal(res.headers.get("Allow"), "POST");
  const json = await res.json();
  assert.equal(json.ok, false);
  assert.equal(json.error, "method_not_allowed");
});

test("rejects unknown path with 404", async () => {
  const req = buildValidTriggerRequest({
    url: "https://example.neon.tech/other",
  });
  const res = await handleTriggerRequest(req, {});
  assert.equal(res.status, 404);
  const json = await res.json();
  assert.equal(json.ok, false);
  assert.equal(json.error, "not_found");
});

test("rejects request missing x-neon-trigger-invocation-id header with 401", async () => {
  const req = buildValidTriggerRequest({ headerInvocationId: null });
  const res = await handleTriggerRequest(req, {
    GITHUB_DISPATCH_TOKEN: "pat_test_123",
  });
  assert.equal(res.status, 401);
  const json = await res.json();
  assert.equal(json.ok, false);
  assert.equal(json.error, "missing_header");
});

test("rejects mismatched invocation_id with 401", async () => {
  const req = buildValidTriggerRequest({ headerInvocationId: "inv-other" });
  const res = await handleTriggerRequest(req, {
    GITHUB_DISPATCH_TOKEN: "pat_test_123",
  });
  assert.equal(res.status, 401);
  const json = await res.json();
  assert.equal(json.ok, false);
  assert.equal(json.error, "invocation_id_mismatch");
});

test("dispatches GitHub workflow_dispatch on valid schedule delivery", async () => {
  const captured: Array<{ url: string; init: RequestInit | undefined }> = [];
  const mockFetch: typeof fetch = async (input, init) => {
    captured.push({ url: String(input), init });
    return new Response(null, { status: 204 });
  };

  const req = buildValidTriggerRequest();
  const res = await handleTriggerRequest(
    req,
    {
      GITHUB_DISPATCH_TOKEN: ' "pat_test_123" ',
    },
    mockFetch,
  );

  assert.equal(res.status, 200);
  const json = await res.json();
  assert.deepEqual(json, {
    ok: true,
    invocationId: "inv-123",
    scheduledAt: "2026-12-01T04:23:00Z",
    githubStatus: 204,
  });

  assert.equal(captured.length, 1);
  assert.equal(
    captured[0].url,
    "https://api.github.com/repos/Swoksaar0/airfare-monitoring-kz/actions/workflows/collect_prices.yml/dispatches",
  );
  assert.equal(captured[0].init?.method, "POST");
  const sentHeaders = new Headers(captured[0].init?.headers);
  assert.equal(sentHeaders.get("Authorization"), "Bearer pat_test_123");
  assert.equal(sentHeaders.get("Accept"), "application/vnd.github+json");
  assert.equal(sentHeaders.get("X-GitHub-Api-Version"), "2022-11-28");
  assert.equal(
    captured[0].init?.body,
    JSON.stringify({ ref: "main", inputs: { mode: "hybrid" } }),
  );
});

test("returns 502 when GitHub dispatch responds with non-2xx", async () => {
  const mockFetch: typeof fetch = async () =>
    new Response(JSON.stringify({ message: "Resource not accessible by personal access token" }), {
      status: 403,
      headers: { "Content-Type": "application/json" },
    });

  const req = buildValidTriggerRequest();
  const res = await handleTriggerRequest(
    req,
    { GITHUB_DISPATCH_TOKEN: "pat_test_123" },
    mockFetch,
  );

  assert.equal(res.status, 502);
  const json = await res.json();
  assert.deepEqual(json, {
    ok: false,
    error: "github_dispatch_failed",
    githubStatus: 403,
  });
});

test("returns 500 without calling fetch when GITHUB_DISPATCH_TOKEN is missing", async () => {
  let called = false;
  const mockFetch: typeof fetch = async () => {
    called = true;
    return new Response(null, { status: 204 });
  };

  const req = buildValidTriggerRequest();
  const res = await handleTriggerRequest(req, {}, mockFetch);

  assert.equal(called, false);
  assert.equal(res.status, 500);
  const json = await res.json();
  assert.deepEqual(json, {
    ok: false,
    error: "missing_github_dispatch_token",
  });
});
