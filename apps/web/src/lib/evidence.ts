/**
 * Turns the measured evidence of a report into the findings list the report screen shows.
 *
 * Flags are presentation rules on measured values (a late first word, text under the app's
 * buttons), never a score. Every finding keeps the evidence ids it came from.
 */

export type EvidenceIn = {
  id: string;
  kind: string;
  label: string;
  t: number | null;
  value: number | null;
  unit: string;
  detail: string;
};

export type Flag = "warn" | "ok" | "info";

export type Finding = {
  ids: string[];
  t: number | null;
  flag: Flag;
  title: string;
  detail: string;
};

const LATE_S = 2;
const AA_CONTRAST = 4.5;
const SMALL_TEXT_PCT = 3;

export function formatSeconds(t: number): string {
  return `${t.toFixed(1)}s`;
}

function one(e: EvidenceIn, flag: Flag, title: string): Finding {
  return { ids: [e.id], t: e.t, flag, title, detail: e.detail };
}

function single(e: EvidenceIn): Finding {
  const v = e.value;
  switch (e.kind) {
    case "first_word":
      if (v === null) return one(e, "info", "No speech found");
      return one(e, v >= LATE_S ? "warn" : "ok", `First word at ${formatSeconds(v)}`);
    case "first_text":
      if (v === null) return one(e, "info", "No on-screen text");
      return one(e, v >= LATE_S ? "warn" : "ok", `First on-screen text at ${formatSeconds(v)}`);
    case "first_face":
      if (v === null) return one(e, "info", "No face in the video");
      return one(e, v >= LATE_S ? "warn" : "ok", `First face at ${formatSeconds(v)}`);
    case "leading_silence":
      if (v === null) return one(e, "info", "No audio track");
      return v >= 1
        ? one(e, "warn", `Silent for the first ${formatSeconds(v)}`)
        : one(e, "ok", "Sound starts right away");
    case "safe_zone":
      if (v === null) return one(e, "info", "No text to check against the safe area");
      return v > 0
        ? one(e, "warn", "Text outside the safe area")
        : one(e, "ok", "Text inside the safe area");
    case "text_contrast":
      if (v === null) return one(e, "info", "No text to check for contrast");
      return one(e, v < AA_CONTRAST ? "warn" : "ok", `Text contrast ${v.toFixed(1)}:1`);
    case "text_size":
      if (v === null) return one(e, "info", "No text to measure");
      return one(e, v < SMALL_TEXT_PCT ? "warn" : "ok", `Smallest text is ${v.toFixed(1)}% of the frame height`);
    case "speech_rate":
      return one(e, "info", v === null ? "No speech to time" : `Speech rate ${v.toFixed(1)} words per second`);
    case "cuts_5s":
      return one(e, "info", v === null ? "Cuts not measured" : `${v.toFixed(0)} cut${v === 1 ? "" : "s"} in the first 5s`);
    case "motion_5s":
      return one(e, "info", v === null ? "Motion not measured" : `Motion level ${v.toFixed(3)}`);
    case "loudness_ramp":
      return one(e, "info", v === null ? "Loudness not measured" : `Loudness changes ${v >= 0 ? "+" : ""}${v.toFixed(1)} dB per second`);
    default:
      return one(e, "info", e.label);
  }
}

const ORDER: Record<Flag, number> = { warn: 0, ok: 1, info: 2 };

export function findings(evidence: EvidenceIn[], windowS: number): Finding[] {
  const out: Finding[] = [];
  const dead = evidence
    .filter((e) => e.kind === "dead_window" && e.t !== null)
    .sort((a, b) => (a.t ?? 0) - (b.t ?? 0));
  let run: EvidenceIn[] = [];
  const flush = () => {
    const first = run[0];
    const last = run[run.length - 1];
    if (!first || !last || first.t === null || last.t === null) return;
    out.push({
      ids: run.map((e) => e.id),
      t: first.t,
      flag: "warn",
      title: `Nothing happens from ${formatSeconds(first.t)} to ${formatSeconds(last.t + windowS)}`,
      detail: "No speech, no on-screen text, no face and almost no motion.",
    });
    run = [];
  };
  for (const e of dead) {
    const prev = run[run.length - 1];
    if (prev && prev.t !== null && e.t !== null && Math.abs(e.t - prev.t - windowS) > 1e-6) flush();
    run.push(e);
  }
  flush();
  evidence.filter((e) => e.kind !== "dead_window").forEach((e) => out.push(single(e)));
  return out
    .map((f, i) => ({ f, i }))
    .sort((a, b) => {
      const byFlag = ORDER[a.f.flag] - ORDER[b.f.flag];
      if (byFlag !== 0) return byFlag;
      const at = a.f.t ?? Number.POSITIVE_INFINITY;
      const bt = b.f.t ?? Number.POSITIVE_INFINITY;
      return at !== bt ? at - bt : a.i - b.i;
    })
    .map(({ f }) => f);
}
