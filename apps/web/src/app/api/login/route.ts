import { NextResponse } from "next/server";
import { checkPassword, createSession, sessionCookie } from "@/lib/auth";

export async function POST(request: Request) {
  let password = "";
  try {
    const body = (await request.json()) as { password?: string };
    password = body.password ?? "";
  } catch {
    return NextResponse.json({ error: "bad request" }, { status: 400 });
  }

  if (!password || !checkPassword(password)) {
    // Deliberate delay: this endpoint is the only way in.
    await new Promise((r) => setTimeout(r, 600));
    return NextResponse.json({ error: "wrong password" }, { status: 401 });
  }

  const response = NextResponse.json({ ok: true });
  response.cookies.set(sessionCookie.name, await createSession(), sessionCookie.options);
  return response;
}
