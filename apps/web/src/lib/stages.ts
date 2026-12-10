/** Live analysis progress, folded from the job's Server-Sent Events. */

export type StageState = "waiting" | "running" | "done" | "cached" | "degraded" | "skipped" | "failed";

export const STAGES = [
  { key: "validate", label: "Checking the file" },
  { key: "normalize", label: "Preparing the video" },
  { key: "audio", label: "Measuring the sound" },
  { key: "visual", label: "Reading motion and cuts" },
  { key: "asr", label: "Transcribing speech" },
  { key: "keyframes", label: "Reading on-screen text and faces" },
  { key: "score", label: "Hook Score" },
  { key: "examples", label: "Finding similar videos" },
] as const;

export type StageKey = (typeof STAGES)[number]["key"];
export type StageEvent = { stage: string; status: string; detail: string };
export type Stage = { key: StageKey; label: string; state: StageState; detail: string };
export type Progress = { job: string; stages: Stage[]; finished: number };

const FINISHED: ReadonlySet<StageState> = new Set(["done", "cached", "degraded", "skipped", "failed"]);

export function initialProgress(): Progress {
  return { job: "queued", stages: STAGES.map((s) => ({ ...s, state: "waiting", detail: "" })), finished: 0 };
}

function stateOf(status: string): StageState {
  const s = status.toLowerCase();
  if (s.startsWith("ok")) return s.includes("cached") ? "cached" : "done";
  if (s === "degraded") return "degraded";
  if (s === "skipped" || s === "unavailable") return "skipped";
  if (s === "running" || s === "started") return "running";
  return "failed";
}

export function applyEvent(progress: Progress, event: StageEvent): Progress {
  if (event.stage === "job") return { ...progress, job: event.status };
  if (!STAGES.some((s) => s.key === event.stage)) return progress;
  const stages = progress.stages.map((s) =>
    s.key === event.stage ? { ...s, state: stateOf(event.status), detail: event.detail } : s,
  );
  return { ...progress, stages, finished: stages.filter((s) => FINISHED.has(s.state)).length };
}
