import type { components } from "./schema";

type S = components["schemas"];

type RawReport = S["ReportOut"]["report"];
type RawScore = RawReport["score"];

/**
 * The report every screen renders. The 90% interval is widened to number[] because the
 * OpenAPI tuple [lo, hi] reaches openapi-fetch as an array; screens read both ends defensively.
 */
export type ScoreResult = Omit<RawScore, "interval_90"> & { interval_90?: number[] | null };
export type Report = Omit<RawReport, "score"> & { score: ScoreResult };
export type ReportOut = S["ReportOut"];
export type ReportSummary = S["ReportSummaryOut"];
export type Timeline = S["Timeline"];
export type Window = S["Window"];
export type Evidence = S["Evidence"];
export type UploadOut = S["UploadOut"];
export type TokenOut = S["TokenOut"];
export type AgentRun = S["AgentRunOut"];
export type AgentThread = S["AgentThreadOut"];
export type TraceEvent = S["TraceEventOut"];
export type ChatTurn = S["ChatTurnOut"];
export type Interrupt = S["InterruptOut"];
export type AnalysisResult = S["AnalysisResultOut"];
export type ApiKey = S["ApiKeyOut"];
export type ApiKeyCreated = S["ApiKeyCreatedOut"];
export type SurgeonRun = S["SurgeonRunOut"];
export type Captions = S["CaptionsOut"];
export type CaptionWord = S["CaptionWordOut"];
export type CaptionTerm = S["TermIO"];
export type SurgeonResult = S["SurgeonReport"];
export type SurgeonVariant = S["VariantOut"];
export type ScriptRun = S["ScriptRunOut"];
export type ScriptRunSummary = S["ScriptRunSummary"];
export type DoctorResult = S["DoctorResult"];
export type RankedRewrite = S["RankedRewrite"];
export type TextScore = S["TextScore"];
export type BlindTest = S["BlindTestOut"];
export type Voice = S["VoiceOut"];
export type Plan = S["PlanOut"];
export type Meter = S["MeterOut"];
export type Preview = S["PreviewOut"];
export type Usage = S["UsageOut"];
export type Order = S["OrderOut"];
export type ShareLink = S["ShareLinkOut"];
export type ShareLinkCreated = S["ShareLinkCreatedOut"];
// The interval tuple reaches openapi-fetch as an array, as on the report (see ScoreResult).
export type PublicReport = Omit<S["PublicReportOut"], "interval_90"> & { interval_90?: number[] | null };
export type Moment = S["MomentOut"];
export type Checklist = S["ChecklistOut"];
export type ChecklistItem = S["ChecklistItemOut"];
export type Ledger = S["LedgerOut"];
export type LedgerEntry = S["LedgerEntryOut"];
export type LedgerCalibration = S["LedgerCalibrationOut"];
export type Correlation = S["CorrelationOut"];
export type Shorts = S["ShortsOut"];
export type Short = S["ShortOut"];
export type Poll = S["PollOut"];
export type PollCreated = S["PollCreatedOut"];
export type PollItem = S["PollItemOut"];
export type PollResults = S["PollResultsOut"];
export type Beat = S["BeatOut"];
export type PublicPoll = S["PublicPollOut"];
export type PublicPollItem = S["PublicPollItemOut"];
