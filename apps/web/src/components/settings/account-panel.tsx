"use client";

import { Download, Loader2, Trash2 } from "lucide-react";
import { useActionState } from "react";

import { type DeleteState, deleteAccountAction } from "@/app/settings/actions";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/field";

const initial: DeleteState = { error: null };

/** Export everything as a ZIP of JSON files, or delete the account for good. */
export function AccountPanel() {
  const [state, action, pending] = useActionState(deleteAccountAction, initial);
  return (
    <div className="grid gap-5">
      <section aria-labelledby="export-h" className="glass rounded-[var(--radius-glass)] p-4 sm:p-5">
        <h2 id="export-h" className="text-base font-semibold">Export your data</h2>
        <p className="mt-1 text-[14px] leading-relaxed text-ink-2">
          A ZIP of JSON files: your account, workspaces, videos, reports, Hook Surgeon and Script Doctor runs,
          voices, agent threads and spend. No passwords or key hashes. Video files are listed with their
          download paths rather than copied in.
        </p>
        <a className={buttonVariants({ variant: "glass", size: "sm", className: "mt-3" })} href="/api/hl/v1/account/export" download>
          <Download className="size-4" aria-hidden="true" />
          Download my data
        </a>
      </section>

      <section aria-labelledby="delete-h" className="rounded-[var(--radius-glass)] border border-dead/30 bg-dead-soft/40 p-4 sm:p-5">
        <h2 id="delete-h" className="text-base font-semibold text-[#9b1c2c]">Delete your account</h2>
        <p className="mt-1 text-[14px] leading-relaxed text-ink-2">
          Removes your account, every workspace only you are in, its videos, reports and runs. Workspaces you share
          with someone else stay for them. This cannot be undone, so export first if you want a copy.
        </p>
        <form action={action} className="mt-4 grid gap-3 sm:max-w-md">
          <div>
            <Label htmlFor="del-password">Password</Label>
            <Input id="del-password" name="password" type="password" autoComplete="current-password" required className="mt-1.5" />
          </div>
          <div>
            <Label htmlFor="del-confirm">Type &quot;delete my account&quot;</Label>
            <Input id="del-confirm" name="confirm" autoComplete="off" required className="mt-1.5" />
          </div>
          {state.error && <p role="alert" className="text-[13px] font-medium text-dead">{state.error}</p>}
          <Button type="submit" variant="ink" className="justify-self-start bg-dead hover:bg-[#b4192e]" disabled={pending}>
            {pending ? <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" /> : <Trash2 className="size-4" aria-hidden="true" />}
            Delete my account
          </Button>
        </form>
      </section>
    </div>
  );
}
