import "server-only";

import { readFile } from "node:fs/promises";
import path from "node:path";

/** Committed eval outputs. Every number on /science is read from here, never typed in. */
const DIR = process.env.HOOKLAB_RESULTS_DIR ?? path.resolve(process.cwd(), "..", "..", "evals", "results");

async function load<T>(name: string): Promise<T | null> {
  try {
    // Read at request time from the repo (or HOOKLAB_RESULTS_DIR), so it is not traced into the bundle.
    return JSON.parse(await readFile(path.join(/*turbopackIgnore: true*/ DIR, name), "utf-8")) as T;
  } catch {
    return null;
  }
}

type KindStats = { n: number; mean_cer: number; exact_match: number };
export type OcrBenchmark = {
  date: string;
  machine: string;
  n_cases: number;
  engines: Record<string, { by_kind: Record<string, KindStats>; latency_s: { median: number; p90: number } }>;
  models: Record<string, string>;
};
export type PerceptionTimings = {
  date: string;
  machine: string;
  asr_model: string;
  median_total_s: number;
  median_s_per_video_s: number;
  runs: { fixture: string; duration_s: number; total_s: number }[];
};
export type ApiRoundtrip = {
  measured_at: string;
  machine: string;
  video: string;
  first_upload: { upload_accepted_s: number; report_ready_s: number };
  re_upload: { upload_accepted_s: number; report_ready_s: number; cached_stages: string[] };
};

export const results = {
  ocr: () => load<OcrBenchmark>("ocr_benchmark.json"),
  timings: () => load<PerceptionTimings>("perception_timings.json"),
  roundtrip: () => load<ApiRoundtrip>("api_roundtrip.json"),
  hookScore: () => load<Record<string, unknown>>("hook_score.json"),
};
