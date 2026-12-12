"use client";

import { Loader2, Trash2, Upload } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/field";
import type { Voice } from "@/lib/api/types";
import { ACCEPT, MAX_DOCS, validateDoc, voiceApi } from "@/lib/script";

function pct(x: number): string {
  return `${Math.round(x * 100)}%`;
}

/** Creator Voice: upload past scripts or caption files; Hook Lab counts the style in code (no
 * model) and keeps the lines to show the rewriter as examples. */
export function VoiceManager({ initial }: { initial: Voice[] }) {
  const [voices, setVoices] = useState<Voice[]>(initial);
  const [name, setName] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    if (files.length === 0) return setError("Choose at least one file.");
    if (files.length > MAX_DOCS) return setError(`At most ${MAX_DOCS} files per voice.`);
    setBusy(true);
    try {
      const documents = [];
      for (const file of files) {
        const text = await file.text();
        const problem = validateDoc(file.name, text.length);
        if (problem) throw new Error(problem);
        documents.push({ name: file.name, text });
      }
      const voice = await voiceApi.create(name.trim() || "My voice", documents);
      setVoices((v) => [voice, ...v]);
      setName("");
      setFiles([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    setError(null);
    try {
      await voiceApi.remove(id);
      setVoices((v) => v.filter((x) => x.id !== id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete this voice.");
    }
  }

  return (
    <div className="mt-8 grid gap-5">
      <form onSubmit={create} className="glass grid gap-4 rounded-[var(--radius-glass)] p-4 sm:p-5">
        <div className="grid gap-2">
          <Label htmlFor="voice-name">Name</Label>
          <Input id="voice-name" value={name} onChange={(e) => setName(e.target.value)} maxLength={80} placeholder="My channel" />
        </div>
        <div className="grid gap-2">
          <Label htmlFor="voice-files">Past scripts or caption files</Label>
          <input
            id="voice-files"
            type="file"
            multiple
            accept={ACCEPT}
            onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
            className="text-sm text-ink-2 file:mr-3 file:rounded-full file:border-0 file:bg-ink file:px-4 file:py-2 file:text-sm file:font-semibold file:text-white"
          />
          <p className="text-xs text-ink-3">.txt, .md, .srt or .vtt, up to {MAX_DOCS} files. Your own words only; they stay in this workspace.</p>
        </div>
        <div>
          <Button type="submit" disabled={busy || files.length === 0}>
            {busy ? <Loader2 className="size-4 motion-safe:animate-spin" aria-hidden="true" /> : <Upload className="size-4" aria-hidden="true" />}
            Build my voice
          </Button>
        </div>
        {error && <p className="text-sm text-dead" role="alert">{error}</p>}
      </form>

      {voices.length === 0 ? (
        <p className="text-sm text-ink-2">No voices yet. Upload a few past scripts to start.</p>
      ) : (
        <ul className="grid gap-3">
          {voices.map((v) => (
            <li key={v.id} className="glass rounded-[var(--radius-glass)] p-4 sm:p-5" data-testid="voice">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold tracking-[-0.01em]">{v.name}</h2>
                  <p className="mt-1 text-[13px] tabular-nums text-ink-3">
                    {v.profile.line_count} lines, {pct(v.profile.hindi_share)} Hindi words, {v.profile.mean_words_per_line.toFixed(1)} words a line, questions in {pct(v.profile.question_rate)} of lines
                  </p>
                </div>
                <Button size="sm" variant="ghost" onClick={() => void remove(v.id)} aria-label={`Delete ${v.name}`}>
                  <Trash2 className="size-4" aria-hidden="true" /> Delete
                </Button>
              </div>
              {v.profile.signature_phrases.length > 0 && (
                <ul className="mt-3 flex flex-wrap gap-1.5" aria-label="Signature phrases">
                  {v.profile.signature_phrases.map((p) => (
                    <li key={p} className="rounded-full bg-accent-soft/70 px-2.5 py-0.5 text-xs font-medium text-ink">{p}</li>
                  ))}
                </ul>
              )}
              {v.profile.sample_lines.length > 0 && (
                <ul className="mt-3 grid gap-1 border-l-2 border-white/70 pl-3">
                  {v.profile.sample_lines.map((line) => (
                    <li key={line} className="text-[13px] leading-snug text-ink-2">{line}</li>
                  ))}
                </ul>
              )}
              <p className="mt-3 text-xs text-ink-3">
                {v.blind_tests.answered === 0
                  ? "No blind tests yet."
                  : `Blind tests: ${v.blind_tests.answered} answered, your voice picked ${v.blind_tests.picked_voiced} times.`}
              </p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
