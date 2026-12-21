import { NextResponse, type NextRequest } from "next/server";

import {
  ACCESS_TOKEN_COOKIE,
  REFRESH_TOKEN_COOKIE,
  setAuthCookies,
} from "@/lib/auth";
import { errorEnvelope, isAllowedOrigin } from "@/lib/bff";
import { refreshTokensSingleFlight } from "@/lib/refresh";

const API_URL = process.env.API_URL ?? "http://localhost:8000";
const UNSAFE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

interface RouteContext {
  params: Promise<{ path?: string[] }>;
}

function buildHeaders(
  request: NextRequest,
  token: string | undefined
): Headers {
  const headers = new Headers();
  const contentType = request.headers.get("content-type");
  if (contentType) {
    headers.set("Content-Type", contentType);
  }
  headers.set("Accept", request.headers.get("accept") ?? "application/json");

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (process.env.BFF_SHARED_SECRET) {
    headers.set("X-BFF-Secret", process.env.BFF_SHARED_SECRET);
  }
  const forwardedFor = request.headers.get("x-forwarded-for");
  if (forwardedFor) {
    headers.set("X-Forwarded-For", forwardedFor);
  }
  return headers;
}

async function forward(request: NextRequest, context: RouteContext): Promise<Response> {
  const method = request.method.toUpperCase();
  if (UNSAFE_METHODS.has(method) && !isAllowedOrigin(request)) {
    return errorEnvelope("Origin not allowed.", 403);
  }

  const { path = [] } = await context.params;
  const target = new URL(`/api/v1/${path.join("/")}`, API_URL);
  target.search = request.nextUrl.search;

  const hasBody = method !== "GET" && method !== "HEAD";
  const body = hasBody ? await request.arrayBuffer() : undefined;

  let token = request.cookies.get(ACCESS_TOKEN_COOKIE)?.value;

  const callUpstream = () =>
    fetch(target, {
      method,
      headers: buildHeaders(request, token),
      body,
      redirect: "manual",
      cache: "no-store",
    });

  let upstream: Response;
  try {
    upstream = await callUpstream();
  } catch {
    return NextResponse.json(
      {
        success: false,
        message: "The API service is unavailable. Please try again shortly.",
        errors: [
          {
            field: "non_field_errors",
            message: "Could not reach the API server.",
          },
        ],
      },
      { status: 502 }
    );
  }

  if (upstream.status === 401) {
    const refresh = request.cookies.get(REFRESH_TOKEN_COOKIE)?.value;
    if (refresh) {
      const tokens = await refreshTokensSingleFlight(refresh);
      if (tokens) {
        token = tokens.access;
        await setAuthCookies({ access: tokens.access, refresh: tokens.refresh });
        try {
          upstream = await callUpstream();
        } catch {
          return NextResponse.json(
            {
              success: false,
              message: "The API service is unavailable. Please try again shortly.",
              errors: [
                {
                  field: "non_field_errors",
                  message: "Could not reach the API server.",
                },
              ],
            },
            { status: 502 }
          );
        }
      }
    }
  }

  const responseHeaders = new Headers();
  for (const header of ["content-type", "content-disposition", "cache-control", "etag"]) {
    const value = upstream.headers.get(header);
    if (value) {
      responseHeaders.set(header, value);
    }
  }

  return new NextResponse(upstream.body, {
    status: upstream.status,
    headers: responseHeaders,
  });
}

export const GET = forward;
export const POST = forward;
export const PUT = forward;
export const PATCH = forward;
export const DELETE = forward;
export const OPTIONS = forward;
