import { NextRequest, NextResponse } from "next/server";

const ALLOWED_GET_PATHS = new Set(["stats", "documents", "etl/runs", "search"]);
const ALLOWED_POST_PATHS = new Set(["etl/run"]);

async function forwardRequest(
  request: NextRequest,
  pathSegments: string[]
): Promise<NextResponse> {
  const joined = pathSegments.join("/");
  const allowedSet =
    request.method === "POST" ? ALLOWED_POST_PATHS : ALLOWED_GET_PATHS;

  if (!allowedSet.has(joined)) {
    return NextResponse.json(
      { error: { code: "NOT_ALLOWED", message: "Endpoint no permitido" } },
      { status: 404 }
    );
  }

  const baseUrl = (process.env.API_INTERNAL_URL || "http://localhost:8000").replace(/\/$/, "");
  const targetUrl = `${baseUrl}/api/v1/${joined}${request.nextUrl.search}`;

  try {
    const upstream = await fetch(targetUrl, {
      method: request.method,
      headers: { Accept: "application/json" },
      cache: "no-store",
      signal: AbortSignal.timeout(10000),
    });

    const text = await upstream.text();
    return new NextResponse(text, {
      status: upstream.status,
      headers: {
        "Content-Type": upstream.headers.get("content-type") || "application/json",
        "X-Content-Type-Options": "nosniff",
      },
    });
  } catch {
    return NextResponse.json(
      {
        error: {
          code: "UPSTREAM_UNAVAILABLE",
          message: "No fue posible conectar con el servicio DocuLens API",
        },
      },
      { status: 502 }
    );
  }
}

export async function GET(
  request: NextRequest,
  context: { params: { path: string[] } }
) {
  return forwardRequest(request, context.params.path);
}

export async function POST(
  request: NextRequest,
  context: { params: { path: string[] } }
) {
  return forwardRequest(request, context.params.path);
}
