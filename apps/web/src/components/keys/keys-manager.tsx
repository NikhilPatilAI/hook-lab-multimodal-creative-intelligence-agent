"use client";

import { Check, Copy, KeyRound, Loader2 } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/field";
import { claudeCodeCommand, desktopConfig, keysApi, lastUsed } from "@/lib/api-keys";
import type { ApiKey, ApiKeyCreated } from "@/lib/api/types";

type Props = { initial: ApiKey[]; mcpUrl: string };

function CopyBlock({ label, text }: { label: string; text: string }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  }
  return (
    <div className="mt-4">
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm font-semibold text-ink">{label}</p>
        <Button type="button" size="sm" variant="ghost" onClick={() => void copy()} aria-label={`Copy ${label}`}>
          {copied ? <Check className="size-4" aria-hidden="true" /> : <Copy className="size-4" aria-hidden="true" />}
          {copied ? "Copied" : "Copy"}
        </Button>
      </div>
      <pre className="mt-1.5 overflow-x-auto rounded-2xl bg-ink px-4 py-3 font-mono text-[13px] leading-relaxed text-white">{text}</pre>
    </div>
  );
}

/** Create, show once, list and revoke the keys MCP clients use. */
export function KeysManager({ initial, mcpUrl }: Props) {
  const [keys, setKeys] = useState<ApiKey[]>(initial);
  const [name, setName] = useState("");
  const [fresh, setFresh] = useState<ApiKeyCreated | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function create(event: FormEvent) {
    event.preventDefault();
    const label = name.trim();
    if (!label) return;
    setBusy("create");
    setError(null);
    try {
      const made = await keysApi.create(label);
      setFresh(made);
      setKeys((all) => [made, ...all]);
      setName("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create the key. Try again.");
    } finally {
      setBusy(null);
    }
  }

  async function revoke(key: ApiKey) {
    if (!window.confirm(`Revoke "${key.name}"? Anything using it stops working right away.`)) return;
    setBusy(key.id);
    setError(null);
    try {
      await keysApi.revoke(key.id);
      setKeys((all) => all.filter((k) => k.id !== key.id));
      if (fresh?.id === key.id) setFresh(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not revoke the key. Try again.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="mt-8 grid grid-cols-[minmax(0,1fr)] gap-5">
      <form onSubmit={create} className="glass rounded-[var(--radius-glass)] p-4 sm:p-5">
        <Label htmlFor="key-name">Name this key</Label>
        <div className="mt-2 flex flex-col gap-2 sm:flex-row">
          <Input
            id="key-name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={80}
            placeholder="For example: Claude Desktop on my laptop"
          />
          <Button type="submit" className="shrink-0" disabled={!name.trim() || busy !== null}>
            {busy === "create" && <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" />}
            Create key
          </Button>
        </div>
        {error && <p role="alert" className="mt-3 text-[13px] font-medium text-dead">{error}</p>}
      </form>

      {fresh && (
        <section aria-labelledby="fresh-h" className="glass rounded-[var(--radius-glass)] p-4 sm:p-5" data-testid="new-key">
          <h2 id="fresh-h" className="text-base font-semibold">Copy your key now</h2>
          <p className="mt-1 text-[13px] leading-snug text-ink-2">
            Hook Lab keeps only a hash, so this is the only time the full key is shown.
          </p>
          <CopyBlock label="Key" text={fresh.key} />
          <CopyBlock label="Claude Code" text={claudeCodeCommand(fresh.key, mcpUrl)} />
          <CopyBlock label="Claude Desktop config" text={desktopConfig(fresh.key, mcpUrl)} />
          <p className="mt-3 text-[13px] leading-snug text-ink-3">
            Claude Desktop reaches Hook Lab through mcp-remote, which needs Node.js. Paste the block into
            claude_desktop_config.json and restart the app.
          </p>
        </section>
      )}

      <section aria-labelledby="keys-h" className="glass rounded-[var(--radius-glass)] p-4 sm:p-5">
        <h2 id="keys-h" className="text-base font-semibold">Your keys</h2>
        {keys.length === 0 ? (
          <p className="mt-2 text-[15px] text-ink-2">No keys yet. Create one above to connect an MCP client.</p>
        ) : (
          <ul className="mt-2 divide-y divide-ink/[0.07]">
            {keys.map((key) => (
              <li key={key.id} className="flex items-center gap-3 py-3" data-testid="api-key">
                <span className="grid size-10 shrink-0 place-items-center rounded-2xl bg-accent-soft text-accent">
                  <KeyRound className="size-5" aria-hidden="true" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-semibold">{key.name}</span>
                  <span className="block text-[13px] text-ink-3">
                    <span className="font-mono">{key.prefix}…</span> · {lastUsed(key)}
                  </span>
                </span>
                <Button size="sm" variant="ghost" disabled={busy !== null} onClick={() => void revoke(key)} aria-label={`Revoke ${key.name}`}>
                  {busy === key.id && <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" />}
                  Revoke
                </Button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
