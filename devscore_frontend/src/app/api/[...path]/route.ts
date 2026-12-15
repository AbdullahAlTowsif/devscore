import { NextResponse, type NextRequest } from "next/server";

import { ACCESS_TOKEN_COOKIE } from "@/lib/auth";

const API_URL = process.env.API_URL ?? "http://localhost:8000";

interface RouteContext {
  params: Promise<{ path?: string[] }>;
}

async function forward(request: NextRequest, context: RouteContext): Promise<Response> {
  const { path = [] } = await context.params;
  const target = new URL(`/api/v1/${path.join("/")}`, API_URL);
  target.search = request.nextUrl.search;

  const headers = new Headers();
  const contentType = request.headers.get("content-type");
  if (contentType) {
    headers.set("Content-Type", contentType);
  }
  headers.set("Accept", request.headers.get("accept") ?? "application/json");

  const token = request.cookies.get(ACCESS_TOKEN_COOKIE)?.value;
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

  const method = request.method.toUpperCase();
  const hasBody = method !== "GET" && method !== "HEAD";
  const body = hasBody ? await request.arrayBuffer() : undefined;

  const upstream = await fetch(target, {
    method,
    headers,
    body,
    redirect: "manual",
    cache: "no-store",
  });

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
