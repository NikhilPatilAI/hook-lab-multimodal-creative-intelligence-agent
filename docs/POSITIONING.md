# Hook Lab positioning

Milestone 1 draft, 2026-12-09. Hook Lab is planned work: the product is not built yet, and nothing here describes a shipped feature. Competitor facts and their sources live in [research/COMPETITORS.md](research/COMPETITORS.md). Every Hook Lab number stays `TBD (run make eval)` until an eval script produces it.

## One line positioning

**Hook Lab will tell you, before you post, how many viewers are likely to still be watching at 5 seconds, show how sure it is, and suggest only the edits it has already tested.**

Category: **pre post hook testing for short video.** Hook Lab plays in the gap between two groups that exist today:

* clipping and caption tools with "virality" scores, which are cheap but publish no accuracy and no uncertainty ([2.1][m21], [gap a][gapa], [gap b][gapb]);
* ad creative pre testing, which publishes validation but measures eye tracking or needs a brand's paid ad history, at enterprise prices ([2.5][m25], [2.6][m26], [new gaps f and i][gapnew]).

Hook Lab's claim on that middle ground: a number trained on real viewing outcomes, sold at a creator price, Hinglish first.

## Target users and the job they hire Hook Lab for

| User | The job | What earns their trust |
|---|---|---|
| Indian creators, Hinglish first | "Before I post this Reel or Short, tell me if the opening will hold, where people will drop, and help me fix it in my own Hinglish." | Roman Hinglish by default with a Devanagari toggle; a free tier; works on a phone; predictions checked against their own channel |
| Small creator agencies | "Check every client's Shorts and hook lines quickly, and hand the client a number with evidence I can defend." | Workspaces, batch checks through MCP, share cards, intervals and timestamped evidence |
| D2C brands making short ads | "Pick which ad opening to run before spending on media, without an enterprise contract." | Verified edit suggestions, a measured brand checklist ([stretch S9][stretch]), cost per analysis in rupees |

## Alternatives they use today and where each falls short

| Alternative | Examples | Where it falls short | Evidence |
|---|---|---|---|
| Clipping tools with virality scores | Opus Clip, Vizard, Klap, Quso.ai | One number with no published accuracy and no interval; built to cut long videos, not to test a finished Short | [2.1][m21], [gap a][gapa], [gap b][gapb] |
| Caption editors | Submagic, CapCut, VEED, Instagram Edits | Devanagari works, Roman Hinglish mostly does not; nothing measures the opening | [2.2][m22], [2.7][m27], [gap d][gapd] |
| YouTube growth suites | vidIQ, TubeBuddy, 1of10 | Titles, thumbnails and outliers from past views; no prediction for the video's opening | [2.3][m23] |
| Hook generators | Sandcastles, Viral Hooks AI, Hookly | Text from templates; any score is unvalidated; nothing is rescored | [2.4][m24], [gap c][gapc] |
| Attention prediction | Dragonfly AI, Neurons, Attention Insight | Validated against eye tracking, not retention; demo or sales led pricing | [2.5][m25], [new gaps][gapnew] |
| Ad creative scoring | Vidmob, Pencil, AdCreative.ai, Motion | Rigour needs paid ad history and custom contracts; nothing for organic Reels | [2.6][m26], [gap e][gape] |
| A chatbot plus hand fixing | Edits or CapCut captions, then ChatGPT for Roman script | No measurement at all | [2.7][m27] |
| Closest neighbours | Higgsfield Virality Predictor, Retensis | A hold rate or drop off timestamps before posting, but no published accuracy, method or uncertainty | [2.1][m21], [new gaps][gapnew] |

## Differentiators

Each one is tied to a gap in COMPETITORS.md section 6, with its evidence. All are planned, with the milestone.

1. **A score with a public track record** (gap a, confirmed). Today's scores document inputs, not accuracy [opus2]; the closest pre post predictor publishes no accuracy, method or training data [higgs2]. Hook Lab will train on an outcome label, the share of viewers who watched at least 5 seconds [snaphtml], publish held out rank correlation with bootstrap intervals, and compare it with the public VQualA 2025 leaderboard [vquala]. (M3, M5)
2. **Uncertainty on every number** (gap b, confirmed). Scores today are single values [opus2] [klap2] [higgs1]; the nearest thing is Pencil's "Insufficient data" state [pe1]. Hook Lab will show a 90% conformal interval and an out of distribution warning beside every score. (M6)
3. **Edits proven before they are shown** (gap c, confirmed). Tools rank variants [pe5] [ac1] or apply changes automatically [me3] [me4]; none rescores an applied edit before recommending it. Hook Surgeon will render each edit, rescore it, and recommend it only when the lower bound of the predicted gain is above zero. (M9)
4. **Hinglish first** (gap d, partly confirmed; confirmed for Roman Hinglish and for hooks). Submagic states it cannot write Roman Hinglish [sub2]; Indian users and editors ask for it [cc5] [hc4]; no Hinglish hook scoring or rewriting was found. Hook Lab will rewrite hooks in Roman Hinglish by default, plus Devanagari and English, in the creator's own voice. (M10)
5. **Checked against your real retention** (gap e, partly confirmed; confirmed for organic creators). Outcome links exist for paid ads [vm1] [pe1], not for organic Reels and Shorts. The Prediction Ledger will store each prediction before posting and compare it with YouTube retention afterwards [ytreports]. (M12)
6. **Retention, not eye tracking** (gap f, confirmed). Attention vendors validate where eyes land [df2] [neur2] [atin1]. Hook Lab will predict whether viewers stay. (M3)
7. **The 5 second hold, before posting** (gap g, partly confirmed). Instagram reports a first 3 seconds skip rate only after posting [pl6] [pl7]; Higgsfield shows a hold rate before posting without evidence [higgs1] [higgs2]. Hook Lab's target is the pre post 5 second hold, with evidence. (M4)
8. **Rigour at a creator price** (gap i, confirmed). Validated scoring is custom priced or demo only [vm3] [pe2] [df8]. Hook Lab plans a free tier and rupee pricing. (M13)

## Proof we must earn before claiming it

No claim below appears on the landing page, in the README or in a pitch until its number exists in `evals/results/`.

| Claim we want to make | Number that must exist | Value |
|---|---|---|
| The Hook Score ranks videos by their 5 second hold | SROCC on the held out test split, with a 95% bootstrap interval | TBD (run make eval) |
| The Hook Score is close in absolute terms | PLCC and RMSE on the test split | TBD (run make eval) |
| It is competitive with published research | Hook Lab SROCC beside the published challenge results, with protocol differences stated | TBD (run make eval) |
| It beats simply asking an LLM | Zero shot API baseline SROCC, cost and latency beside the trained tiers | TBD (run make eval) |
| It beats a naive guess | Predict the median and metadata only baselines (stretch S1) | TBD (run make eval) |
| "We show how sure we are" | Empirical coverage of the 90% interval on the test split | TBD (run make eval) |
| "We warn you when a video is unusual" | OOD detection rate on obviously out of distribution inputs | TBD (run make eval) |
| "Every suggested edit is tested" | Share of recommended edits that also win in the Arena | TBD (run make eval) |
| "We leave strong openings alone" | Share of strong start videos with no edit recommended | TBD (run make eval) |
| "It works for Indian creators" | Ledger Spearman correlation on Indian creators' own Shorts, with n and an interval | TBD (run make eval) |
| "Rewrites sound like you" | Blind "sounds like me" win rate and Krippendorff's alpha from the Arena | TBD (run make eval) |
| "Hinglish transcripts are right" | Word error rate on Hinglish test clips | TBD (run make eval) |
| "Fast on a laptop" | p50 and p95 latency for a 60 second video on CPU | TBD (run make eval) |
| "Cheap per analysis" | Cost per analysis in rupees | TBD (run make eval) |
| "Text inside a video cannot change its score" | Red team attack success rate | TBD (run make eval) |

## Messaging pillars

1. **Measured, not guessed.** Every number comes from a model trained on real viewing outcomes, and its accuracy is published on /science.
2. **Know before you post.** The opening is tested while it can still be changed.
3. **Every edit is proven.** Suggestions are rendered and rescored first; when nothing helps, Hook Lab says so.
4. **Your Hinglish, your voice.** Roman Hinglish by default, Devanagari when you want it, written the way you talk.
5. **Checked against your channel.** Predictions are compared with your own retention after you post, shown even when the sample is small.

## Landing page outline

Original copy written for Hook Lab. It never promises reach or virality and does not reuse any rival's phrasing.

1. **Hero.** Headline options:
   * "Your first 5 seconds, tested before you post."
   * "Pehle 5 second. Post se pehle check karo."
   * "See where viewers will leave, and fix it before they do."

   Sub line: "Hook Lab predicts how many viewers stay past 5 seconds, shows the range it is sure about, and only suggests edits it has already tested." Call to action: "Test a Short free".
2. **The problem.** Options: "A score with no track record is a guess." or "Most hook scores never show their homework."
3. **How it works.** Upload, X-Ray, Surgeon, Ledger. Headline: "Upload. See the drop. Fix it. Check it later."
4. **Hook X-Ray.** "Every half second of your opening, explained with timestamps."
5. **Hook Surgeon.** "We suggest an edit only after we have tested it." Before and after players with the score change and its range.
6. **Hinglish.** "Hooks in the language you actually speak." Roman and Devanagari side by side.
7. **Proof.** "Our accuracy, published." Live numbers from /science; until they exist the section shows `TBD (run make eval)`, never a placeholder number.
8. **For agencies and brands.** "Check every client hook from the tools you already use." MCP, workspaces, share cards, brand checklist.
9. **Pricing.** Free (5 analyses a month), Creator and Agency, priced in rupees, with the cost shown before each run.
10. **FAQ.** "Does a high score mean more views? Not necessarily. Hook Lab predicts one thing, the share of viewers still watching at 5 seconds, and tells you how sure it is." Also: what data trained the model, how predictions are checked, what happens to my video (DPDP Act 2023).
11. **Footer.** /science, data card, model card, privacy, data export and account deletion.

## What Hook Lab will never claim

* That a video will go viral, get more views or earn more money. It predicts the 5 second hold only.
* Any accuracy, correlation, lift, latency or cost number that is not in `evals/results/`.
* That a prediction is guaranteed. The UI always says "predicted, not guaranteed".
* That it reads brains, emotions or attention like eye tracking. No neuroscience vocabulary.
* That it was trained on Indian creators. SnapUGC is Snapchat Spotlight content [snappdf]; transfer to Indian creators is unmeasured until the Ledger shows it.
* That SnapUGC's ECR equals YouTube or Instagram retention. They are different quantities ([section 8][metrics]).
* That an LLM judged or adjusted a score. LLMs only explain, plan and rewrite.
* That it beats a named rival, unless both were measured on the same protocol.
* That it knows who is in a video. Face presence only, never recognition or identity.

## Risks to this positioning

* **A close rival adds evidence.** Higgsfield already shows a pre post hold rate and hook score [higgs1], and Retensis shows drop off timestamps [ret1]. If either publishes validation, differentiators 1 and 7 narrow. Response: compete on verified edits, Hinglish and the public Ledger.
* **Incumbents add uncertainty or validation.** Opus already validates an LLM judge internally [opus3]; adding a band around a number is cheap for Opus, Vizard or Klap. Response: the edit verification loop and the own channel Ledger are harder to copy.
* **Platforms build it in.** Instagram and YouTube already report retention after posting [pl7] [pl5], and Spotter closed its public Studio while its CEO said big platforms are racing to build ideation into their own ecosystems [spot1]. Response: stay platform neutral and before posting.
* **Dataset licensing.** SnapUGC has no license file, terms or commercial use statement [snapgh] [snapreadme]. If commercial use is refused, the paid product needs another labelled source. Response: settle terms before M3 and keep the trainer dataset agnostic.
* **Non Indian training data.** Indian Hinglish videos may sit outside the SnapUGC distribution [snappdf]. Response: OOD warnings, the coverage note ([stretch S2][stretch]), and Ledger results published even when unflattering.
* **Label mismatch.** ECR is not YouTube's audienceWatchRatio or Instagram's 3 second skip rate [snaphtml] [ytmetrics] [pl6]. Response: lead with Spearman and state the mapping.
* **Platform metric changes.** YouTube changed Shorts view counting and adds co views to public counts from November 16, 2026 [ytrev]; Instagram labels metrics "in development" [pl6].
* **Goodhart.** Hook Surgeon can learn to please the model rather than people. Response: cap edits, and let the Arena and Ledger check that approved edits win with humans and real data.
* **Small n.** A creator's Ledger may hold a handful of Shorts, so intervals will be wide. Response: the sample size planner ([stretch S8][stretch]) and n shown on every chart.
* **Free alternatives and price sensitivity.** CapCut and Edits are free [cc3] [ed2] and indie Hinglish caption tools run free betas [hc2].
* **Hinglish ASR quality.** Wrong transcripts weaken features and rewrites. Sarvam is one engine option [sasaaras]; the error rate must be measured, not assumed.

[m21]: research/COMPETITORS.md#21-clipping-and-virality-scoring
[m22]: research/COMPETITORS.md#22-captions-and-editing
[m23]: research/COMPETITORS.md#23-youtube-growth
[m24]: research/COMPETITORS.md#24-hook-and-script-tools
[m25]: research/COMPETITORS.md#25-attention-prediction
[m26]: research/COMPETITORS.md#26-ad-creative-analytics
[m27]: research/COMPETITORS.md#27-india-specific
[gapa]: research/COMPETITORS.md#gap-a-virality-scores-with-no-published-accuracy
[gapb]: research/COMPETITORS.md#gap-b-no-uncertainty
[gapc]: research/COMPETITORS.md#gap-c-no-verification-of-suggested-edits
[gapd]: research/COMPETITORS.md#gap-d-weak-hindi-and-hinglish-support
[gape]: research/COMPETITORS.md#gap-e-no-link-between-predictions-and-real-outcomes
[gapnew]: research/COMPETITORS.md#new-gaps-the-research-revealed
[stretch]: research/COMPETITORS.md#52-accepted-as-stretch-items-from-research
[metrics]: research/COMPETITORS.md#8-platform-native-metrics
[opus2]: https://help.opus.pro/docs/article/virality-score
[opus3]: https://medium.com/opus-engineering/a-scalable-llm-as-a-judge-framework-for-video-quality-evaluation-74612034bd1e
[klap2]: https://klap.app/alternatives
[higgs1]: https://higgsfield.ai/apps/virality-predictor
[higgs2]: https://www.blurstudio.ai/knowledge/higgsfield-virality-predictor
[ret1]: https://retensis.com/tools
[sub2]: https://www.submagic.co/auto-subtitle-generator/hindi
[cc3]: https://flexialabs.com/en/ai-video-providers/capcut
[cc5]: https://www.reddit.com/r/IndianTeenagers/comments/1i8wkaq/auto_caption_generator_app_for_a_beginner/
[spot1]: https://www.tubefilter.com/2025/10/22/spotter-studio-shutdown-layoffs/
[df2]: https://dragonflyai.co/faqs
[df8]: https://dragonflyai.co/pricing
[neur2]: https://knowledge.neuronsinc.com/how-neurons-attention-prediction
[atin1]: https://attentioninsight.com/technology/
[me3]: https://starti.ai/news/meta-advantage-creative-enhancements-what-each-one-changes
[me4]: https://ppc.land/reis-ai-bike-ad-fiasco-reveals-a-meta-auto-enrollment-setting-brands-missed/
[ed2]: https://www.facebook.com/fb-answers/which-is-the-best-auto-caption-video-app-for-indian-creators/
[ac1]: https://www.adcreative.ai/creative-scoring
[vm1]: https://www.businesswire.com/news/home/20260930743099/en/New-Study-from-Kroger-Vidmob-and-MMA-Global-Finds-Predictive-Creative-Scoring-Can-Forecast-E-commerce-Conversion
[vm3]: https://vidmob.com/pricing
[pe1]: https://help.trypencil.com/en/articles/9669079-how-does-the-media-performance-score-work
[pe2]: https://trypencil.com/pricing
[pe5]: https://adlibrary.com/posts/pencil-ai-review-2026
[hc2]: https://www.reddit.com/r/indianyoutubers/comments/1s8rbow/built_an_ai_caption_tool_with_proper_hinglish/
[hc4]: https://www.reddit.com/r/premiere/comments/1o5ifqq/hinglish_captions_indian_editors_how_do_you_do_it/
[sasaaras]: https://docs.sarvam.ai/api/api-guides-tutorials/models/saaras
[pl5]: https://support.google.com/youtube/answer/9314415
[pl6]: https://developers.facebook.com/docs/instagram-platform/reference/instagram-media/insights
[pl7]: https://www.socialmediatoday.com/news/instagram-adds-retention-insights-reels/758464/
[snapgh]: https://github.com/dasongli1/SnapUGC_Engagement
[snapreadme]: https://github.com/dasongli1/SnapUGC_Engagement/blob/main/dataset/readme.md
[snappdf]: https://arxiv.org/pdf/2410.00289
[snaphtml]: https://arxiv.org/html/2410.00289v1
[vquala]: https://arxiv.org/abs/2509.02969
[ytreports]: https://developers.google.com/youtube/analytics/channel_reports#audience-retention-reports
[ytmetrics]: https://developers.google.com/youtube/analytics/metrics
[ytrev]: https://developers.google.com/youtube/reporting/revision_history
