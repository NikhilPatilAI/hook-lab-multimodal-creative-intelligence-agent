"use server";

import { headers } from "next/headers";
import { redirect } from "next/navigation";

import { api } from "@/lib/api/server";
import { clearSession, getToken, safeNext, setSession } from "@/lib/session";

export type AuthState = { error: string | null; email: string };

const UNREACHABLE = "Hook Lab's API is not reachable right now. Try again in a moment.";

function field(form: FormData, name: string): string {
  const value = form.get(name);
  return typeof value === "string" ? value : "";
}

function detailOf(body: unknown): string | null {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
  }
  return null;
}

async function visitorIp(): Promise<string | null> {
  return (await headers()).get("x-forwarded-for");
}

export async function signupAction(_prev: AuthState, form: FormData): Promise<AuthState> {
  const email = field(form, "email").trim();
  const password = field(form, "password");
  let token: string;
  let days: number;
  try {
    const { data, error, response } = await api(null, await visitorIp()).POST("/v1/auth/signup", { body: { email, password, workspace_name: "My workspace" } });
    if (!data) {
      if (response.status === 409) return { error: "An account with this email already exists. Log in instead.", email };
      if (response.status === 422) return { error: detailOf(error) ?? "Use a valid email and a password of at least 10 characters.", email };
      if (response.status === 503) return { error: "Hook Lab is not connected to its database yet.", email };
      return { error: detailOf(error) ?? "Sign up failed. Try again.", email };
    }
    token = data.token;
    days = data.expires_in_days;
  } catch {
    return { error: UNREACHABLE, email };
  }
  await setSession(token, days);
  redirect(safeNext(form.get("next")));
}

export async function loginAction(_prev: AuthState, form: FormData): Promise<AuthState> {
  const email = field(form, "email").trim();
  const password = field(form, "password");
  let token: string;
  let days: number;
  try {
    const { data, error, response } = await api(null, await visitorIp()).POST("/v1/auth/login", { body: { email, password } });
    if (!data) {
      if (response.status === 401) return { error: "That email and password don't match an account.", email };
      return { error: detailOf(error) ?? "Log in failed. Try again.", email };
    }
    token = data.token;
    days = data.expires_in_days;
  } catch {
    return { error: UNREACHABLE, email };
  }
  await setSession(token, days);
  redirect(safeNext(form.get("next")));
}

export async function logoutAction(): Promise<void> {
  const token = await getToken();
  if (token) {
    try {
      await api(token).POST("/v1/auth/logout");
    } catch {
      // The cookie goes either way; an unreachable API cannot keep someone signed in here.
    }
  }
  await clearSession();
  redirect("/");
}
