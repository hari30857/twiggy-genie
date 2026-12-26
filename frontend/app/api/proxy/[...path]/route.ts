import { NextRequest, NextResponse } from "next/server";

const ALLOWED_METHODS = new Set(["GET", "POST", "PUT", "PATCH", "DELETE"]);

const ALLOWED_ROOT_SEGMENTS = new Set([
  "auth",
  "profile",
  "restaurants",
  "cart",
  "orders",
  "chat",
]);

const ALLOWED_FORWARD_REQUEST_HEADERS = [
  "cookie",
  "origin",
  "x-requested-with",
  "content-type",
  "accept",
];

function getUpstreamOrigin(): string | null {
  const raw =
    process.env.API_ORIGIN ||
    (process.env.NODE_ENV !== "production" ? "http://127.0.0.1:8000" : "");
  if (!raw.trim()) return null;
  try {
    const parsed = new URL(raw.trim());
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      return null;
    }
    return parsed.origin;
  } catch {
    return null;
  }
}

function isAllowedApiPath(segments: string[]): boolean {
  if (!segments || segments.length === 0) return false;

  for (const seg of segments) {
    if (!seg || seg === "." || seg === "..") return false;
    if (seg.includes("/") || seg.includes("\\")) return false;
    if (/%(2e|2f|5c)/i.test(seg)) return false;
    if (/[\u0000-\u001f\u007f]/.test(seg)) return false;
  }

  const root = segments[0];
  if (!ALLOWED_ROOT_SEGMENTS.has(root)) return false;

  if (root === "auth") {
    return (
      segments.length === 2 &&
      (segments[1] === "signup" ||
        segments[1] === "login" ||
        segments[1] === "logout")
    );
  }
  if (root === "profile") {
    return segments.length === 1;
  }
  if (root === "restaurants") {
    return (
      segments.length === 1 ||
      segments.length === 2 ||
      (segments.length === 3 && segments[2] === "menu")
    );
  }
  if (root === "cart") {
    return (
      segments.length === 1 ||
      (segments.length === 2 && segments[1] === "items") ||
      (segments.length === 3 && segments[1] === "items")
    );
  }
  if (root === "orders") {
    return (
      segments.length === 1 ||
      segments.length === 2 ||
      (segments.length === 3 && segments[2] === "cancel")
    );
  }
  if (root === "chat") {
    return (
      segments.length === 1 ||
      (segments.length === 2 && segments[1] === "sessions") ||
      (segments.length === 3 && segments[1] === "sessions")
    );
  }

  return false;
}

const NO_STORE_HEADERS = {
  "cache-control": "no-store, private",
  vary: "Cookie",
} as const;

function jsonError(detail: string, status: number): NextResponse {
  return NextResponse.json(
    { detail },
    {
      status,
      headers: NO_STORE_HEADERS,
    }
  );
}

async function handleProxy(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
): Promise<NextResponse> {
  const method = req.method.toUpperCase();
  if (!ALLOWED_METHODS.has(method)) {
    return jsonError("Method not allowed.", 405);
  }

  const { path: segments } = await context.params;
  if (!isAllowedApiPath(segments)) {
    return jsonError("Not found.", 404);
  }

  const upstreamOrigin = getUpstreamOrigin();
  if (!upstreamOrigin) {
    return jsonError("API proxy is not configured.", 503);
  }

  const encodedPath = segments.map((s) => encodeURIComponent(s)).join("/");
  const search = req.nextUrl.search || "";
  const targetUrl = `${upstreamOrigin}/api/${encodedPath}${search}`;

  const forwardHeaders = new Headers();
  for (const name of ALLOWED_FORWARD_REQUEST_HEADERS) {
    const value = req.headers.get(name);
    if (value !== null) {
      forwardHeaders.set(name, value);
    }
  }

  const hasBody = method !== "GET" && method !== "HEAD";
  const body = hasBody ? await req.arrayBuffer() : undefined;

  let upstream: Response;
  try {
    upstream = await fetch(targetUrl, {
      method,
      headers: forwardHeaders,
      body: body && body.byteLength > 0 ? body : undefined,
      cache: "no-store",
      redirect: "manual",
    });
  } catch {
    return jsonError("Upstream API service is unavailable.", 502);
  }

  const responseHeaders = new Headers();
  responseHeaders.set("cache-control", NO_STORE_HEADERS["cache-control"]);
  responseHeaders.set("vary", NO_STORE_HEADERS.vary);

  const contentType = upstream.headers.get("content-type");
  if (contentType) {
    responseHeaders.set("content-type", contentType);
  }
  const retryAfter = upstream.headers.get("retry-after");
  if (retryAfter) {
    responseHeaders.set("retry-after", retryAfter);
  }

  // Forward all Set-Cookie headers unchanged (preserves HttpOnly, Secure, SameSite, Path, Max-Age)
  const setCookies = upstream.headers.getSetCookie?.() ?? [];
  if (setCookies.length > 0) {
    for (const cookie of setCookies) {
      responseHeaders.append("set-cookie", cookie);
    }
  } else {
    const singleSetCookie = upstream.headers.get("set-cookie");
    if (singleSetCookie) {
      responseHeaders.append("set-cookie", singleSetCookie);
    }
  }

  if (upstream.status === 204 || upstream.status === 304) {
    return new NextResponse(null, {
      status: upstream.status,
      headers: responseHeaders,
    });
  }

  const responseBody = await upstream.arrayBuffer();
  return new NextResponse(responseBody, {
    status: upstream.status,
    headers: responseHeaders,
  });
}

export const GET = handleProxy;
export const POST = handleProxy;
export const PUT = handleProxy;
export const PATCH = handleProxy;
export const DELETE = handleProxy;
