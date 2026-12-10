import type { Metadata } from "next";

import { AuthCard } from "@/components/auth/auth-card";
import { AuthForm } from "@/components/auth/auth-form";
import { safeNext } from "@/lib/session";

import { signupAction } from "../actions";

export const metadata: Metadata = { title: "Create your account" };

export default async function SignupPage({ searchParams }: { searchParams: Promise<{ next?: string }> }) {
  const { next } = await searchParams;
  return (
    <AuthCard title="Create your account" lede="Check your first video in about a minute. Your uploads stay private to your workspace.">
      <AuthForm mode="signup" action={signupAction} next={safeNext(next)} />
    </AuthCard>
  );
}
