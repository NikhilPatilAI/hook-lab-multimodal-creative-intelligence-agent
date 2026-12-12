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

type Interval = { value: number; ci_low: number; ci_high: number };
export type TierMetrics = { n: number; srocc: Interval; krcc: Interval; plcc: Interval; rmse: Interval };
export type Tier0Eval = {
  measured_at: string;
  model_version: string;
  rows: { train: number; val: number; test: number };
  tiers: {
    tier0_lightgbm: TierMetrics;
    baseline_metadata_only: TierMetrics;
    baseline_train_median: { n: number; rmse: number };
  };
  conformal: { target: number; halfwidth: number; test_coverage: number };
};

export type Tier1Eval = {
  measured_at: string;
  model_version: string;
  stacked_with: string;
  blend_weight_tier1: number;
  tiers: { tier1_fusion: TierMetrics; stacked_tier0_tier1: TierMetrics; tier0_same_rows: TierMetrics };
  conformal: { target: number; stacked_halfwidth: number; stacked_test_coverage: number };
  ood: { threshold: number; test_flagged_share: number };
};

export type ZeroShotEval = {
  measured_at: string;
  model: string;
  videos_scored: number;
  test_videos_eligible: number;
  mean_cost_per_video_inr: number;
  median_latency_s: number;
  /** Bootstrap metrics, or a TBD sentence when too few videos were scored to rank. */
  metrics: TierMetrics | string;
};

/** Tier 2 (ADR 0016): measured offline on a GPU; reports are still scored by Tier 0 + Tier 1. */
export type Tier2Eval = {
  measured_at: string;
  tier2_config: { model: string };
  blend_weight_tier2: number;
  tiers: { tier2_alone: TierMetrics; stacked_tier0_tier1_tier2: TierMetrics; stacked_tier0_tier1_same_rows: TierMetrics };
  srocc_gain_from_tier2_paired: Interval;
  gpu_seconds_per_video: number | null;
};

export const results = {
  ocr: () => load<OcrBenchmark>("ocr_benchmark.json"),
  timings: () => load<PerceptionTimings>("perception_timings.json"),
  roundtrip: () => load<ApiRoundtrip>("api_roundtrip.json"),
  tier0: () => load<Tier0Eval>("tier0.json"),
  tier1: () => load<Tier1Eval>("tier1.json"),
  zeroshot: () => load<ZeroShotEval>("zeroshot.json"),
  tier2: () => load<Tier2Eval>("tier2.json"),
};
