"use client";

import Link from "next/link";
import { useActionState } from "react";

import type { AuthState } from "@/app/(auth)/actions";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/field";

type Props = {
  mode: "signup" | "login";
  action: (prev: AuthState, form: FormData) => Promise<AuthState>;
  next: string;
};

export function AuthForm({ mode, action, next }: Props) {
  const [state, formAction, pending] = useActionState(action, { error: null, email: "" });
  const signup = mode === "signup";
  return (
    <form action={formAction} className="grid gap-4" noValidate={false}>
      <input type="hidden" name="next" value={next} />
      <div className="grid gap-1.5">
        <Label htmlFor="email">Email</Label>
        <Input id="email" name="email" type="email" autoComplete="email" required maxLength={320} defaultValue={state.email} placeholder="you@example.com" />
      </div>
      <div className="grid gap-1.5">
        <Label htmlFor="password">Password</Label>
        <Input
          id="password"
          name="password"
          type="password"
          autoComplete={signup ? "new-password" : "current-password"}
          required
          minLength={signup ? 10 : undefined}
          maxLength={256}
          aria-describedby={signup ? "password-hint" : undefined}
        />
        {signup && <p id="password-hint" className="text-[13px] text-ink-3">At least 10 characters.</p>}
      </div>
      {state.error && (
        <p role="alert" className="rounded-2xl bg-dead-soft px-4 py-3 text-sm font-medium text-[#9b1c2c]">{state.error}</p>
      )}
      <Button type="submit" size="lg" disabled={pending} className="mt-1 w-full">
        {pending ? (signup ? "Creating your account…" : "Logging in…") : signup ? "Create account" : "Log in"}
      </Button>
      <p className="text-center text-sm text-ink-2">
        {signup ? "Already have an account? " : "New to Hook Lab? "}
        <Link className="font-semibold text-accent hover:underline underline-offset-4" href={`${signup ? "/login" : "/signup"}?next=${encodeURIComponent(next)}`}>
          {signup ? "Log in" : "Create an account"}
        </Link>
      </p>
    </form>
  );
}
