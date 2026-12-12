"use server";

import { redirect } from "next/navigation";

import { api } from "@/lib/api/server";
import { clearSession, getToken } from "@/lib/session";

export type DeleteState = { error: string | null };

const CONFIRM = "delete my account";

/**
 * Delete the account: the API checks the password and the typed confirmation, removes the
 * account and every workspace only this person is in, then the session cookie goes too.
 */
export async function deleteAccountAction(_prev: DeleteState, form: FormData): Promise<DeleteState> {
  const password = form.get("password");
  const confirm = form.get("confirm");
  if (typeof password !== "string" || !password) return { error: "Enter your password." };
  if (typeof confirm !== "string" || confirm.trim().toLowerCase() !== CONFIRM) {
    return { error: `Type "${CONFIRM}" to confirm.` };
  }
  const token = await getToken();
  if (!token) redirect("/login?next=/settings");
  let status: number;
  try {
    const { response } = await api(token).POST("/v1/account/delete", { body: { password, confirm: CONFIRM } });
    status = response.status;
  } catch {
    return { error: "Hook Lab's API is not reachable right now. Try again in a moment." };
  }
  if (status === 401) redirect("/login?next=/settings");
  if (status === 403) return { error: "That password is not right." };
  if (status === 429) return { error: "Too many account changes today. Try again tomorrow." };
  if (status < 200 || status >= 300) return { error: "The account could not be deleted. Try again." };
  await clearSession();
  redirect("/?deleted=1");
}
