import type { Metadata } from "next";

import { results, type Tier0Eval, type Tier1Eval, type Tier2Eval, type TierMetrics, type ZeroShotEval } from "@/lib/results";

export const metadata: Metadata = { title: "Science" };
export const dynamic = "force-dynamic";

const TBD = "TBD (run make eval)";

const ci = (m: { value: number; ci_low: number; ci_high: number }, d = 2) => `${m.value.toFixed(d)} [${m.ci_low.toFixed(d)}, ${m.ci_high.toFixed(d)}]`;

/** Claims about the model reports are scored with: Tier 0 + Tier 1 when Tier 1 is measured, else Tier 0. */
/** The LLM comparison is worded as a win only when the two 95% intervals do not overlap. */
function llmClaim(served: TierMetrics | undefined, zs: ZeroShotEval | null): { claim: string; metric: string; value: string } {
  const m = zs && typeof zs.metrics !== "string" ? zs.metrics : null;
  if (!served || !zs || !m) return { claim: "It beats simply asking an LLM", metric: "Zero-shot LLM baseline on the same split", value: TBD };
  const wins = served.srocc.ci_low > m.srocc.ci_high;
  return {
    claim: wins ? "It beats simply asking an LLM" : "Compared with simply asking an LLM",
    metric: `Spearman, Hook Rank vs ${zs.model.replace(/^azure\//, "")} shown the same first 5 seconds (${zs.videos_scored} of ${zs.test_videos_eligible} test videos scored by the LLM)`,
    value: `${ci(served.srocc)} vs ${ci(m.srocc)}; the LLM costs Rs ${zs.mean_cost_per_video_inr.toFixed(2)} and ${zs.median_latency_s.toFixed(1)} s a video`,
  };
}

/** Tier 2 is a measured research result, not the served model: worded as a gain only when its paired interval is above zero. */
function tier2Claim(t2: Tier2Eval | null): { claim: string; metric: string; value: string } {
  if (!t2) return { claim: "A fine-tuned vision language model on top", metric: "Paired Spearman gain over the served model, same test videos", value: TBD };
  const g = t2.srocc_gain_from_tier2_paired;
  const sign = (x: number) => `${x >= 0 ? "+" : ""}${x.toFixed(3)}`;
  return {
    claim: g.ci_low > 0 ? "A fine-tuned vision language model adds more (measured, not yet served: it needs a GPU)" : "A fine-tuned vision language model adds nothing measurable yet",
    metric: `Paired Spearman gain of ${t2.tier2_config.model} stacked on the served model, same test videos`,
    value: `${sign(g.value)} [${sign(g.ci_low)}, ${sign(g.ci_high)}]; ${ci(t2.tiers.stacked_tier0_tier1_same_rows.srocc)} to ${ci(t2.tiers.stacked_tier0_tier1_tier2.srocc)}`,
  };
}

function claims(t0: Tier0Eval | null, t1: Tier1Eval | null, zs: ZeroShotEval | null, t2: Tier2Eval | null): { claim: string; metric: string; value: string }[] {
  const t = t0?.tiers;
  const served = t1 ? t1.tiers.stacked_tier0_tier1 : t?.tier0_lightgbm;
  const interval = t1
    ? { coverage: t1.conformal.stacked_test_coverage, halfwidth: t1.conformal.stacked_halfwidth }
    : t0 && { coverage: t0.conformal.test_coverage, halfwidth: t0.conformal.halfwidth };
  return [
    { claim: "The Hook Rank orders videos the way Spotlight viewers did", metric: "Spearman rank correlation on held-out videos, with a 95% bootstrap interval", value: served ? ci(served.srocc) : TBD },
    { claim: "It is close in absolute terms", metric: "Pearson correlation, and RMSE in rank points (0 to 100)", value: served ? `${ci(served.plcc)}; RMSE ${served.rmse.value.toFixed(1)}` : TBD },
    { claim: "It beats a naive guess", metric: "Metadata-only model (Spearman) and training median (RMSE)", value: t ? `${ci(t.baseline_metadata_only.srocc)}; RMSE ${t.baseline_train_median.rmse.toFixed(1)}` : TBD },
    { claim: "Looking and listening adds to the hook features", metric: "Spearman of hook features alone vs with embeddings, same test videos", value: t1 ? `${ci(t1.tiers.tier0_same_rows.srocc)} vs ${ci(t1.tiers.stacked_tier0_tier1.srocc)}` : TBD },
    { claim: "Its 90% interval holds 90% of the time", metric: "Split conformal, calibrated on validation, coverage on test", value: interval ? `${(interval.coverage * 100).toFixed(1)}% (plus or minus ${interval.halfwidth.toFixed(0)})` : TBD },
    llmClaim(served, zs),
    tier2Claim(t2),
  ];
}

const KINDS: [string, string][] = [["latin", "English"], ["devanagari", "Devanagari"], ["hinglish", "Roman Hinglish"], ["mixed", "Mixed"], ["all", "All"]];

function Panel({ title, source, children }: { title: string; source: string; children: React.ReactNode }) {
  return (
    <section className="glass rounded-[2rem] p-6 sm:p-8" aria-label={title}>
      <h2 className="text-xl font-semibold tracking-[-0.02em]">{title}</h2>
      <div className="mt-4">{children}</div>
      <p className="mt-5 text-[12px] text-ink-3">Source: <code className="font-mono">{source}</code></p>
    </section>
  );
}

export default async function SciencePage() {
  const [ocr, timings, roundtrip, tier0, tier1, zeroshot, tier2] = await Promise.all([results.ocr(), results.timings(), results.roundtrip(), results.tier0(), results.tier1(), results.zeroshot(), results.tier2()]);
  const chosen = ocr?.engines["rapidocr-dual"];
  return (
    <div className="mx-auto mt-14 max-w-4xl px-4 sm:mt-20">
      <h1 className="text-[clamp(2.2rem,6vw,3.5rem)] font-bold leading-[1.03] tracking-[-0.04em]">The science, measured</h1>
      <p className="mt-4 max-w-[52ch] text-[17px] leading-relaxed text-ink-2">
        Every number here is read from an evaluation file in the repository. Where a number does not exist yet, this page says so instead of guessing.
      </p>

      <div className="mt-10 grid gap-5">
        <Panel title="Hook Score accuracy" source={[tier1 && "evals/results/tier1.json", "evals/results/tier0.json", zeroshot && "evals/results/zeroshot.json", tier2 && "evals/results/tier2.json"].filter(Boolean).join(", ")}>
          {tier0 === null ? (
            <p className="mb-4 max-w-[62ch] rounded-2xl bg-[#fff2d6] px-4 py-3 text-sm text-[#7a4b00]">
              No score model has been evaluated yet, so every accuracy number below is still to be measured.
            </p>
          ) : (
            <p className="mb-4 max-w-[62ch] text-[15px] leading-relaxed text-ink-2">
              {tier1 ? (
                <>Hook features and what the first 5 seconds look, sound and read like (<span className="font-mono text-[13px]">{tier1.model_version}</span> stacked on <span className="font-mono text-[13px]">{tier1.stacked_with}</span>) on {tier1.tiers.stacked_tier0_tier1.n} held-out Snapchat Spotlight videos.</>
              ) : (
                <>Tier 0 (<span className="font-mono text-[13px]">{tier0.model_version}</span>) on {tier0.tiers.tier0_lightgbm.n} held-out Snapchat Spotlight videos.</>
              )} The dataset publishes each video&apos;s rank, not its raw retention, so the score is a rank from 0 to 100, not a share of viewers. Mostly English videos: accuracy on Reels and Hinglish is still to be measured.
            </p>
          )}
          <div className="overflow-x-auto">
            <table className="w-full min-w-[520px] text-left text-[14px]">
              <thead className="text-ink-3"><tr><th className="pb-2 pr-4 font-medium">What we want to claim</th><th className="pb-2 pr-4 font-medium">How it is measured</th><th className="pb-2 font-medium">Value</th></tr></thead>
              <tbody className="divide-y divide-white/70">
                {claims(tier0, tier1, zeroshot, tier2).map((c) => (
                  <tr key={c.claim}><td className="py-3 pr-4 font-medium">{c.claim}</td><td className="py-3 pr-4 text-ink-2">{c.metric}</td><td className="py-3 font-mono text-[13px] text-ink-2">{c.value}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>

        <Panel title="Reading on-screen text" source="evals/results/ocr_benchmark.json">
          {ocr && chosen ? (
            <>
              <p className="max-w-[52ch] text-[15px] leading-relaxed text-ink-2">
                {ocr.n_cases} synthetic 9:16 frames with known text, measured {ocr.date} on {ocr.machine}. Character error rate: lower is better.
                Hook Lab uses <span className="font-semibold text-ink">rapidocr-dual</span> ({ocr.models["rapidocr-dual"]}).
              </p>
              <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-5">
                {KINDS.map(([key, label]) => {
                  const k = chosen.by_kind[key];
                  return k ? (
                    <div key={key} className="rounded-2xl bg-white/60 p-3.5">
                      <p className="text-[12px] font-medium text-ink-3">{label}</p>
                      <p className="mt-1 text-2xl font-bold tracking-[-0.03em] tabular-nums">{(k.mean_cer * 100).toFixed(1)}%</p>
                      <p className="text-[12px] text-ink-3 tabular-nums">{Math.round(k.exact_match * 100)}% exact, n={k.n}</p>
                    </div>
                  ) : null;
                })}
              </div>
              <p className="mt-3 text-[13px] text-ink-3 tabular-nums">Median {chosen.latency_s.median.toFixed(2)} s per frame, p90 {chosen.latency_s.p90.toFixed(2)} s.</p>
            </>
          ) : <p className="font-mono text-sm text-ink-2">{TBD}</p>}
        </Panel>

        <Panel title="Analysis speed" source="evals/results/perception_timings.json, evals/results/api_roundtrip.json">
          {timings && roundtrip ? (
            <div className="grid gap-2.5 sm:grid-cols-3">
              <div className="rounded-2xl bg-white/60 p-4">
                <p className="text-[12px] font-medium text-ink-3">Upload to finished report</p>
                <p className="mt-1 text-3xl font-bold tracking-[-0.03em] tabular-nums">{roundtrip.first_upload.report_ready_s.toFixed(1)} s</p>
                <p className="text-[12px] text-ink-3">{roundtrip.video}, {roundtrip.machine}</p>
              </div>
              <div className="rounded-2xl bg-white/60 p-4">
                <p className="text-[12px] font-medium text-ink-3">Same file uploaded again</p>
                <p className="mt-1 text-3xl font-bold tracking-[-0.03em] tabular-nums">{roundtrip.re_upload.report_ready_s.toFixed(1)} s</p>
                <p className="text-[12px] text-ink-3">{roundtrip.re_upload.cached_stages.length} stages reused from cache</p>
              </div>
              <div className="rounded-2xl bg-white/60 p-4">
                <p className="text-[12px] font-medium text-ink-3">Perception, median per video</p>
                <p className="mt-1 text-3xl font-bold tracking-[-0.03em] tabular-nums">{timings.median_total_s.toFixed(1)} s</p>
                <p className="text-[12px] text-ink-3">{timings.runs.length} test videos, CPU only, speech model {timings.asr_model}</p>
              </div>
            </div>
          ) : <p className="font-mono text-sm text-ink-2">{TBD}</p>}
        </Panel>

        <Panel title="What the analysis is tested on" source="tests/fixtures (synthetic, generated by script)">
          <p className="max-w-[52ch] text-[15px] leading-relaxed text-ink-2">
            Every test video is synthetic: generated with FFmpeg and offline text to speech. No real person&apos;s video is used in tests. Faces are only detected as present, never recognised.
          </p>
        </Panel>
      </div>
    </div>
  );
}
