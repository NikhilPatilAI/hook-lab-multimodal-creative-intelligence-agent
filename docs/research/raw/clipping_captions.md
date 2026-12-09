# Competitor research: clipping, virality scoring, captions and editing

Checked on 2026-12-09 with Firecrawl (official pricing and help pages first, then review sites). Reference numbers [n] are local to each product section. "Not found" means I looked and could not locate it; it is not a claim that the feature is absent. Technical guesses are labelled "(inferred)". Many pricing pages are served from a cache dated 2026-12-08 or 2026-12-09, so treat prices as "as seen today".

Products covered: Opus Clip, Vizard, Klap, Munch (now Munch Studio), 2short.ai, Submagic, Captions (company now Mirage), CapCut, Descript, VEED. Extra products found while researching: Quso.ai (formerly Vidyo.ai), Higgsfield Virality Predictor, Retensis (snippet level only).

Limits of this pass: roughly 50 tool calls. Review coverage is deepest for Opus Clip and Submagic. For Captions, CapCut, Descript, VEED, Klap, 2short and Munch I did not reach first hand user reviews, and I say so instead of guessing.

---

## 1. Opus Clip (opus.pro)

1. Status: exists. Pricing page headline now promotes "OpusClip 4.0" [1]. No rebrand or shutdown found. Also runs "Agent Opus" for AI video B roll [1].
2. Target user: podcasters, YouTubers and marketers repurposing long video into Shorts, Reels and TikToks; teams via Business tier. The pricing calculator offers categories such as podcast, marketing, crypto and gaming [1].
3. Core AI features:
   * Long to short clipping with "ClipAnything" prompt based moment search. Likely a transcript plus multimodal (frames, audio) analysis feeding an LLM that proposes spans (inferred): a third party review describes a four part analysis of visuals, audio sentiment, faces and emotional peaks [6].
   * Virality Score, 0 to 99, shown per clip, clips sorted by it. Official description: the AI rates hook, flow, value and trend [2]. Likely an LLM rubric judge over transcript plus sampled frames and audio, not a model trained on view counts (inferred): Opus engineering published a rubric based LLM as a Judge that uses video, audio and text signals, calibrated to human annotations [3]. I did not find a page that says this Judge is the score shown to users.
   * Auto hook, animated captions, auto emoji and keyword highlights, speaker tracking reframe, filler word and pause removal, bad takes removal, AI B roll, brand kit, scheduler, clip title and hashtag generator [1].
   * Public API, Scheduler API and an "MCP connector" are listed on the plan comparison; which tiers include them was not readable because tick marks were stripped [1].
4. Pricing (USD): Free $0, Starter $15 per month, Pro $29 per month, Business custom [1][6]. Credit based; a search excerpt of the page says unused credits roll over for 2 months on one tier [1]. Free tier: AI clipping with watermarked captions, no virality score, 9:16 only, media storage expires after 29 days, MP4 export limited to 30 days of access [1][2].
5. Reviews:
   * Praise: fast first pass at finding clip candidates; good customer support replies on Trustpilot (about 98 percent of negative reviews answered) [5].
   * Complaints: credits expiring or locked after cancelling, billing disputes and sign ups unable to cancel [5]; roughly 40 percent of generated clips discarded in one independent test and the score ranking not matching real performance [6]; a Reddit poster said it suggests useful ideas but often skips the best parts [7]. Trustpilot shows about 541 reviews with a 4 out of 5 score [5].
6. Evidence for scores: the help page explains inputs (hook, flow, value, trend) but publishes no accuracy, validation or uncertainty [2]. Opus engineering's blog shows rigorous human agreement testing for an LLM judge (for example sizing about 246 samples to confirm 80 percent agreement at 95 percent confidence) [3]. That measures agreement with human raters, not agreement with real watch time or views. Reviewers say the score is a shortlist aid, not a predictor [6].
7. Hindi and Hinglish: the public language changelog lists 20+ languages (English, German, Spanish, French, Portuguese and others) and Hindi is not in that list; the page is old and says more are coming [4]. The pricing page lists "multi language transcription" [1]. Hindi Devanagari: not found. Hinglish: not found.
8. Patent or proprietary: no patent found in Google Patents or Justia searches (search was limited). Proprietary: ClipAnything, the Judge pipeline and the score rubric. A Justia hit (US 2026/0278904, NLE workflow plus generative video) came up but I could not confirm its assignee, so treat as unverified.

References:
* [1] https://www.opus.pro/pricing
* [2] https://help.opus.pro/docs/article/virality-score
* [3] https://medium.com/opus-engineering/a-scalable-llm-as-a-judge-framework-for-video-quality-evaluation-74612034bd1e
* [4] https://opusclip.canny.io/changelog/20-languages-support
* [5] https://www.trustpilot.com/review/opus.pro
* [6] https://www.datastudios.org/post/opus-clip-clipanything-video-repurposing-virality-scoring-and-pricing
* [7] https://www.reddit.com/r/podcasting/comments/14zzbpk/how_do_yall_feel_about_opus_clips/

---

## 2. Vizard (vizard.ai)

1. Status: exists. Pricing page highlights a new "Vizard Agent" with model tiers (Flash, Pro, Max, Ultra) [1]. No rebrand found.
2. Target user: creators, podcasters, and teams (Business tier with brand kit and 20 social accounts) [1].
3. Core AI features:
   * AI clipping with highlight detection and vertical reframe. Likely transcript analysis by an LLM plus audio energy and speaker tracking (inferred): a review says the score reflects signals such as speech energy and topic changes [3].
   * Virality score per clip, with an auto post minimum score setting [3]. The vendor homepage quotes a user saying high score videos do well [1b]. No official methodology found.
   * Text based editing, subtitles, translation, scheduling, API, and MCP style connections to ChatGPT, Claude, Gemini and Cursor [5].
   * Vizard Agent: model tiered chat editing (details not read) [1].
4. Pricing (USD): Free $0 with 60 credits per month, no watermark, 720p, 3 day storage. Creator $29 per month, or $14.50 per month billed yearly ($174). Business $39, or $19.50 per month billed yearly ($234); extra seats $5 per month. Credits shared between clipping and the Agent [1].
5. Reviews: Vizard shows G2 4.7 and Capterra 4.9 on its own pricing page (self reported) [1]; G2 lists 460 reviews [4]. First hand praise or complaint text: not read. A competitor (Klap) calls Vizard's score "decorative" [6]; treat as marketing, not evidence.
6. Evidence for scores: nothing published. A third party tells users to treat the score as a sorting aid, not a forecast [3].
7. Hindi and Hinglish: a third party (Sqwart) says Vizard's help center lists about 40 transcription languages including Hindi, and 128 for subtitle translation [2]; I did not verify that on Vizard's own site. Hinglish: not found.
8. Patent or proprietary: none found. Proprietary AI and score.

References:
* [1] https://vizard.ai/pricing
* [1b] https://vizard.ai/
* [2] https://sqwart.com/vizard-alternative
* [3] https://www.content24.ai/blog/vizard-ai
* [4] https://www.g2.com/products/vizard-corp-vizard/reviews
* [5] https://vizard.ai/api
* [6] https://klap.app/alternatives/vizard-ai

---

## 3. Klap (klap.app)

1. Status: exists. Site shows 8.5M clips by 3.5M creators and prices "last updated on December 7, 2026" [1].
2. Target user: creators and brands turning long video (up to 3 hours) into Shorts, Reels and TikToks [1].
3. Core AI features: AI clipping with a virality score per clip, active speaker reframing, animated captions, an editor with B roll and hook titles, scheduling and publishing to five networks, post analytics, 99+ languages claimed [1]. Klap says the score looks for hooks, payoffs and emotional peaks, scores 0 to 100 and explains the score [2]. Likely an LLM reading transcript segments with a rubric (inferred: the explanation text is natural language and no visual model is mentioned). Self serve API at $0.44 per input video, $0.32 per short, $0.48 per export [1].
4. Pricing (USD): Basic $29 per month or $14.50 per month billed yearly ($174), 100 clips per month; Pro $59 or $29.50 yearly ($354), 300 clips; Pro+ $189 or $94.50 yearly ($1,134), 1,000 clips. Free: one video trial, no card, preview and edit only, downloading and posting need a paid plan [1].
5. Reviews: first hand reviews not read in this pass. Not found.
6. Evidence for scores: claims of an explained score but no published accuracy or validation. A comparison blog (ScaleReach) discusses Klap's score but the excerpt was truncated, so I cannot quote it [3].
7. Hindi and Hinglish: claims 99+ languages [1]. Hindi specifically not confirmed; Hinglish not found.
8. Patent or proprietary: none found.

References:
* [1] https://klap.app/pricing
* [2] https://klap.app/alternatives
* [3] https://www.scalereach.ai/blog/ai-clip-maker-feature-comparison/

---

## 4. Munch (getmunch.com, now Munch Studio)

1. Status: pivoted. getmunch.com/pricing now redirects to munchstudio.com and sells "Munch Studio", a done for you social content product with scripts, generated videos, posters and carousels, and video repurposing minutes [1]. Treat the old "clip and virality score" Munch as largely replaced; the old clipping score claim is not visible on the page.
2. Target user: businesses and agencies managing one to 15 brands [1].
3. Core AI features: trains on the brand's website, posts and materials ("business deep learning") [1] (likely retrieval over brand content feeding an LLM, inferred); weekly video scripts; video repurposing minutes; generated videos; smart content planner; performance dashboard; publishing to Instagram, Facebook, LinkedIn, YouTube, TikTok [1].
4. Pricing (USD, 7 day free trial): Essential $38 per month billed yearly ($456) or $68 monthly; Premium $60 yearly ($720) or $85 monthly; Studio $118 yearly or $148 monthly (5 brands); Scale $318 yearly or $398 monthly (15 brands). Quotas: repurposing 500, 1,000, 2,500, 7,500 minutes per month [1].
5. Reviews: not found in this pass.
6. Evidence for scores: no score found on the current pages. A competitor page rates Munch's virality score as "Basic" and lists 7 languages [2], which is competitor marketing, unverified.
7. Hindi and Hinglish: not found.
8. Patent or proprietary: none found.

References:
* [1] https://www.getmunch.com/pricing (redirects to https://www.munchstudio.com/pricing)
* [2] https://klap.app/alternatives/munch

---

## 5. 2short.ai

1. Status: exists. Pricing page highlights a Google Drive import update [1].
2. Target user: YouTubers repurposing spoken long videos into Shorts [1].
3. Core AI features: finds engaging moments from the caption track (the FAQ says it can only process videos that have captions, for example YouTube auto captions), facial tracking to centre the speaker, one click animated subtitles, brand presets [1]. Likely an LLM over the transcript to pick segments (inferred: it depends on supplied captions rather than running its own speech recognition). No virality score listed.
4. Pricing (USD per month): Starter free; Lite $9.90; Pro $19.90; Premium $49.90. Plans differ mainly by AI analysis hours: 30 minutes (the page text elsewhere says 15 minutes; inconsistent), 5, 15 and 50 hours [1].
5. Reviews: not found in this pass.
6. Evidence for scores: no score; n/a.
7. Hindi and Hinglish: the language list (Bulgarian to Ukrainian, 26 languages) does not include Hindi [1]. Hinglish: not supported as far as the page shows.
8. Patent or proprietary: none found.

References:
* [1] https://www.2short.ai/pricing

---

## 6. Submagic (submagic.co)

1. Status: exists and has grown into a credit based studio: Magic Clips, "Iris" chat editor, B roll, silence removal, API [1][4].
2. Target user: short form creators, with Business plan for teams and agencies [1].
3. Core AI features:
   * Animated captions in about 118 languages (the Magic Clips page says 118) [3]; homepage claims 99 percent accuracy [3b]. Likely a cloud speech recognition model such as a Whisper class model with word timestamps (inferred: word by word timing and highlighted low confidence words in the editor [2]).
   * Magic Clips: long to short with hook detection and a virality score, reframing and speaker tracking, source up to 3 hours [1][4]. The virality score claim comes from a third party review [4]; I did not see it on the pricing page.
   * AI hook title, bad take and silence removal, clean audio, eye contact correction, Storyblocks B roll, brand kit, custom dictionary of up to 1,000 words [1][2].
   * API with minute based packs [1].
4. Pricing (USD, yearly billing shown): Starter $12 per month ($144 per year), Pro $23 ($276), Business $41 ($492); struck through monthly prices $19, $39, $69. Credits 45, 120, 300 per month. Free: trial of 3 short videos [1][2]. API packs from $57 per month for 250 minutes [1].
5. Reviews: Trustpilot about 4.5 with 870 reviews per Submagic [1]. Praise: easy accurate captions and editing time saved [5][5b]. Complaints: a Trustpilot top mention calls it glitchy [5], a Reddit post says credits run out quickly under a subscription [6], and a G2 reviewer says Hungarian captions are about 95 percent accurate and need fixing [7].
6. Evidence for scores: captions accuracy claims are marketing (99 percent homepage, 98.8 percent in a review [4]). No methodology, no virality score validation found.
7. Hindi and Hinglish: strongest documentation of the set. Hindi captions are written in Devanagari; Submagic states it has no Hinglish option and does not transliterate to Roman letters, so users must retype words [2]. Translates Hindi to English and dubs English to Hindi [2]. Also transcribes Marathi, Tamil, Bengali, Gujarati and more [2].
8. Patent or proprietary: none found.

References:
* [1] https://www.submagic.co/pricing
* [2] https://www.submagic.co/auto-subtitle-generator/hindi
* [3] https://www.submagic.co/features/magic-clips
* [3b] https://www.submagic.co/
* [4] https://www.rareconnections.io/submagic-review
* [5] https://www.trustpilot.com/review/submagic.co
* [5b] https://uk.trustpilot.com/review/submagic.co?page=4
* [6] https://www.reddit.com/r/ContentCreators/comments/1lut0h4/legit_submagic_review/
* [7] https://www.g2.com/products/submagic/reviews

---

## 7. Captions (captions.ai, company renamed Mirage)

1. Status: rebranded at company level. In September 2025 the company Captions renamed itself Mirage and expanded into AI video research and "Mirage Studio" for brand ads; the consumer app still operates as Captions at captions.ai, with privacy pages under mirage.app [2][3]. TechCrunch reported over $100M raised at a $500M valuation and a Mirage Studio business plan at $399 per month for 8,000 credits [2].
2. Target user: creators making talking head, AI actor and ad style videos on mobile; sales route for business ("Tesseract for business") [1].
3. Core AI features: caption templates (100+), AI Edit, Clips (long video to post ready clips), chat based editor, AI Creator, AI Twin and custom AI actors, AI Ads and Skits, AI translate and lipdub, voice clone, denoise, generative B roll, music, images and video [1]. Likely a pipeline of speech recognition, an LLM planner and generative video models (inferred: credits are spent on generation). No virality or hook score listed [1].
4. Pricing (USD, stated as iOS plans): Free with 1 caption template and no AI credits; Max $29.99 per month, 500 credits, 2 seats; Frontier $69.99 (1,400 credits), $139.99 (2,800), $279.99 (5,600) per month. Credits roll over up to 3 times the monthly amount [1]. Third party sites cite other prices (for example $9.99 and $24.99), which I did not rely on.
5. Reviews: not found in this pass.
6. Evidence for scores: none; no score.
7. Hindi and Hinglish: "captions in 100+ languages" listed [1]. Hindi and Hinglish specifically not found.
8. Patent or proprietary: none found. Proprietary AI actors and generative models.

References:
* [1] https://captions.ai/pricing
* [2] https://techcrunch.com/2025/09/04/captions-rebrands-as-mirage-expands-beyond-creator-tools-to-ai-video-research/
* [3] https://captions.ai/blog/introducing-mirage-the-future-video-starts-now

---

## 8. CapCut (capcut.com)

1. Status: exists. Current pricing page foregrounds generative models (Seedance) and 1,200 monthly AI credits on Pro [1].
2. Target user: mass market and creator editing, plus Team seats [1][2].
3. Core AI features: auto captions, text to speech, templates and generative video credits [1][2]. How: standard speech recognition plus template engine (inferred). No virality score found.
4. Pricing (USD): Pro $19.99 per month or $179.99 per year, 1,200 monthly AI credits; Ultra $79 per month or $900 per year; Team $12.49 per seat per month, per a third party [2]. Official page confirms Pro and Team with AI credits but my scrape did not show the dollar amounts [1]. A free plan exists [3].
5. Reviews: an aggregator says reviewers praise ease of use and speed for creator style editing [4]. A Reddit thread from an Indian user says caption apps give Hindi in Devanagari and they want Hinglish in Roman letters [5].
6. Evidence for scores: none; no score.
7. Hindi and Hinglish: CapCut specific Hindi support not confirmed in this pass. The Reddit thread shows demand for Hinglish and that apps generally output Devanagari [5]. Hinglish: not found.
8. Patent or proprietary: not checked in depth.

References:
* [1] https://article.capcut.com/pricing
* [2] https://aistackguides.com/blog/capcut-pricing-2026
* [3] https://flexialabs.com/en/ai-video-providers/capcut
* [4] https://www.rfp.wiki/design-multimedia/media-entertainment/video-editing-software/capcut/descript
* [5] https://www.reddit.com/r/IndianTeenagers/comments/1i8wkaq/auto_caption_generator_app_for_a_beginner/

---

## 9. Descript (descript.com)

1. Status: exists. Positions "Underlord" as an AI video co-editor, with media hours and AI credits [1].
2. Target user: podcasters, video creators, teams, enterprise [1].
3. Core AI features: transcript based editing, Underlord, Studio Sound, filler word removal, Create Clips, AI speech with voice clones, translate and dub in 30+ languages (Business), generated video and avatars [1]. Likely speech recognition plus an LLM agent that issues edit operations on the transcript timeline (inferred from the "co-editor" and text editing description). No virality score listed [1].
4. Pricing (USD per person per month; annual / monthly): Free $0 with 60 media minutes per month; Hobbyist $16 / $24 (10 hours, 400 AI credits); Creator $24 / $35 (30 hours, 800 credits, 4K); Business $50 / $65 (40 hours, 1,500 credits) [1].
5. Reviews: not found in this pass (only comparison pages surfaced).
6. Evidence for scores: none; no score.
7. Hindi and Hinglish: transcription in 25 languages including Hindi [1]. Hinglish not found.
8. Patent or proprietary: not checked in depth.

References:
* [1] https://www.descript.com/pricing

---

## 10. VEED (veed.io)

1. Status: exists. Pricing now emphasises an "AI editing agent" and talking videos [1].
2. Target user: marketers, creators and enterprises; per seat billing [1].
3. Core AI features: subtitles in 125+ languages claiming up to 99.9 percent accuracy, clips from long videos, one click fixes (audio clean, silence trim, eye contact, background removal), AI talking video, voice clone, brand kit [1][3]. Likely cloud speech recognition and generative models (inferred). No virality score found.
4. Pricing (USD per user per month, billed yearly): Creator $12 (6,000 credits per year, 1080p, 5 GB, 10h subtitles and 20h clips per month); Pro $22 (18,000 credits, unlimited subtitles and clips, 4K); Enterprise custom. Free plan available to start [1].
5. Reviews: not found in this pass.
6. Evidence for scores: the 99.9 percent caption accuracy is a vendor claim with no method [3].
7. Hindi and Hinglish: has a dedicated Hindi subtitle tool plus Marathi, Telugu, Urdu and Punjabi pages [2]. Hinglish not found.
8. Patent or proprietary: not checked in depth.

References:
* [1] https://www.veed.io/pricing
* [2] https://www.veed.io/tools/auto-subtitle-generator-online/hindi-subtitles
* [3] https://www.veed.io/tools/auto-subtitle-generator-online

---

## 11. Extra: Quso.ai (formerly Vidyo.ai)

1. Status: rebranded. The product page notes "quso.ai (formerly vidyo.ai)" [2].
2. Target user: creators and social teams; claims 4 million creators [2].
3. Core AI features: long to short clipping, a standalone "AI Virality Score" for Shorts, Reels and TikToks that predicts engagement and suggests tweaks to visuals, sound and timing, captions, social scheduler, trend tracking, and a Claude or ChatGPT connection (MCP) [2]. Likely an LLM or multimodal rubric score plus trend signals (inferred: the page names visuals, sound and timing but gives no model details). Publishes a performance report of 508,000 posts from 1,900 creators with a methodology page [2].
4. Pricing (USD): excerpts show 150 credits at $14 per month, 400 credits at $30 per month billed $360 yearly; the 1,000 credit price was not shown [1]. Capterra says plans start at $29 flat with a free plan [3]. I could not confirm free tier limits.
5. Reviews: not found in this pass.
6. Evidence for scores: no accuracy figure for the score on the page. The 508,000 post study is a reach analysis, not a validation of the score [2]. Methodology page https://quso.ai/research/methodology was not read.
7. Hindi and Hinglish: not found.
8. Patent or proprietary: none found.

References:
* [1] https://quso.ai/pricing
* [2] https://quso.ai/products/virality-score
* [3] https://www.capterra.com/p/10016507/VidyoAI/pricing/

---

## 12. Extra: Higgsfield Virality Predictor (closest to Hook Lab's core idea)

1. Status: exists, beta, launched around May 2026 per third party coverage [2]. Part of the Higgsfield AI image and video platform, not a clipping tool.
2. Target user: creators and brands testing a short clip, hook or ad before posting [1].
3. Core AI features: upload a clip up to 15 seconds; get a viral potential score out of 100, a hook score, a peak hook timestamp, a hold rate, and a heatmap of "brain regions" such as visual cortex, auditory cortex, attention control, focus drift and language network [1]. Likely a model that predicts neural or attention responses from video and audio features, mapped to engagement metrics by a learned or hand built function (inferred: the output labels follow brain encoding research vocabulary, and no training data is described).
4. Pricing: not checked. Sibling pricing lives under Higgsfield plans.
5. Reviews: third party commentary is sceptical about the lack of proof [2][3].
6. Evidence for scores: none published. A third party notes no accuracy figure, no method and no training data statement, and no independent test known [2]. Single point values with no uncertainty shown in the page example [1].
7. Hindi and Hinglish: not found.
8. Patent or proprietary: none found; the approach is proprietary and unexplained.

References:
* [1] https://higgsfield.ai/apps/virality-predictor
* [2] https://www.blurstudio.ai/knowledge/higgsfield-virality-predictor
* [3] https://crue.ch/journal/higgsfield-virality-checker

---

## 13. Extra (snippet level only): Retensis

1. Status: exists per search result; not verified further. 2 to 8: not read in depth. A search snippet says you upload a short video or link and get scores, retention curves, predicted drop off timestamps and fixes, and that long YouTube videos get a different treatment [1]. Evidence for accuracy, pricing, languages, reviews: not found. This is a direct neighbour of Hook Lab's idea and should be checked in the hook scoring slice.

References:
* [1] https://retensis.com/tools

Other hook scoring tools surfaced by search but not examined here (for the hook scoring slice): Reelyze (https://getreelyze.com/ai-reel-analyzer), Inflowave (https://inflowave.io/tools/video-predictor), Promy (https://promy.io/tools), Captain Hook (https://captain-hook.ai/video-analyzer).

---

## Feature matrix rows

Cell rule: `yes`, `partial`, `no`, `?`, with the reference number from that product's own section. `no` means not offered on the official pages I read. `?` means not checked or not found. Column refs are local to each product.

| Feature | Opus | Vizard | Klap | Munch | 2short | Submagic | Captions | CapCut | Descript | VEED | Quso | Higgsfield | Retensis |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F01 virality or hook score on uploaded video | yes [2] | yes [3] | yes [2] | ? | no [1] | partial [4] | no [1] | ? | no [1] | ? | yes [2] | yes [1] | yes [1] |
| F02 published accuracy or validation | partial [3] | no [3] | no [2] | ? | no [1] | no [2] | no [1] | ? | no [1] | ? | partial [2] | no [2] | ? |
| F03 uncertainty or confidence shown | no [2] | no [3] | no [2] | ? | no [1] | no [2] | no [1] | ? | no [1] | ? | no [2] | no [1] | ? |
| F04 second by second retention or drop off prediction | no [2] | no [3] | no [2] | ? | no [1] | no [4] | no [1] | ? | no [1] | ? | no [2] | partial [1] | yes [1] |
| F05 predicted visual attention heatmap | no [2] | no [3] | no [2] | ? | no [1] | no [4] | no [1] | ? | no [1] | ? | no [2] | yes [1] | ? |
| F06 long to short auto clipping | yes [1] | yes [1] | yes [1] | partial [1] | yes [1] | yes [3] | partial [1] | ? | partial [1] | partial [1] | yes [2] | no [1] | no [1] |
| F07 animated or auto captions | yes [1] | yes [3] | yes [1] | ? | yes [1] | yes [1] | yes [1] | yes [2] | ? | yes [3] | yes [2] | no [1] | no [1] |
| F08 Hindi (Devanagari) captions or transcription | ? | partial [2] | partial [1] | ? | no [1] | yes [2] | partial [1] | ? | yes [1] | yes [2] | ? | ? | ? |
| F09 Hinglish (Roman code mixed) support | ? | ? | ? | ? | no [1] | no [2] | ? | ? | ? | ? | ? | ? | ? |
| F10 hook or script generation or rewriting with an LLM | yes [1] | ? | yes [1] | yes [1] | no [1] | yes [1] | ? | ? | ? | ? | ? | no [1] | ? |
| F11 personalised to the creator's own voice or style | partial [1] | partial [1] | ? | yes [1] | no [1] | partial [1] | partial [1] | ? | partial [1] | partial [1] | ? | no [1] | ? |
| F12 automated edits (zoom, cuts, silence removal, B roll) | yes [1] | partial [1] | partial [1] | ? | partial [1] | yes [1] | yes [1] | partial [2] | yes [1] | yes [1] | ? | no [1] | no [1] |
| F13 edits verified by re scoring before recommended | partial [3] | no [1] | no [1] | ? | no [1] | no [1] | no [1] | ? | no [1] | no [1] | no [2] | no [1] | ? |
| F14 thumbnail or cover generation or scoring | ? | ? | ? | partial [1] | ? | ? | ? | ? | ? | ? | ? | no [1] | ? |
| F15 title generation, scoring or A/B testing | yes [1] | ? | partial [1] | ? | no [1] | partial [1] | ? | ? | ? | ? | ? | no [1] | ? |
| F16 links predictions to real post publish analytics | no [1] | ? | no [1] | no [1] | no [1] | no [1] | no [1] | ? | no [1] | ? | no [2] | no [1] | ? |
| F17 library of reference or outlier examples | no [1] | ? | no [1] | ? | no [1] | no [1] | no [1] | ? | no [1] | no [1] | ? | no [1] | ? |
| F18 trend or competitor research | partial [1] | ? | no [1] | partial [1] | no [1] | no [1] | no [1] | ? | no [1] | no [1] | partial [2] | no [1] | ? |
| F19 public API, MCP server or integrations | yes [1] | yes [5] | yes [1] | ? | ? | yes [1] | ? | ? | ? | ? | yes [2] | ? | ? |
| F20 free tier available | yes [1] | yes [1] | partial [1] | no [1] | yes [1] | partial [2] | yes [1] | yes [3] | yes [1] | yes [1] | partial [3] | ? | ? |

Notes on the matrix:
* Opus F13 is `partial` only because Opus runs an automated LLM Judge step in its clip pipeline [3]; that checks clip quality, not user edits, and it does not recommend edits.
* Klap, Opus, Submagic, Captions and Munch all show post analytics or dashboards (F16 context), but none link a prediction to its eventual outcome in the pages I read, so F16 is `no`.
* F01 for Submagic is `partial` because the virality score claim comes from a third party review [4], not Submagic's own pages.
* Higgsfield F04 is `partial`: hold rate and a peak hook timestamp, not a documented per second curve [1]. Retensis F01 and F04 rely on a search snippet only.

---

## Ideas worth reimplementing

1. Ranked clip shortlist with a visible score and a reason. User gets: a sorted list of candidates with one line why. Done by Opus (score sorts results [2]), Klap (explains the score [2]), Vizard (min score for auto post [3]). Hook Lab can do better: show a calibrated probability of keeping past 5 seconds with an interval, and plot the measured calibration curve on the same screen.
2. Prompt driven moment finding. User gets: type "find where he explains pricing" and get that clip. Done by Opus ClipAnything [1][6]. Hook Lab can do better: restrict to Hinglish speech with transcript and visual evidence timestamps so the user can see why a moment was picked.
3. Rubric based LLM judge validated against human labels, with sample size maths. Opus publishes this for clip quality [3]. Hook Lab can do better: calibrate against real outcome labels (watch time, 5 second retention) instead of human opinion, and publish agreement and error bars.
4. Hook title and auto hook overlay. Done by Opus [1], Klap [1], Submagic [1]. Hook Lab can do better: rewrite in English, Hindi or Hinglish, re score every rewrite with the same model, and present the predicted lift with an interval, not a claim of "viral".
5. Word level caption editor with low confidence words highlighted and a custom dictionary. Submagic [2]. Hook Lab can do better: bake in Hinglish (Roman code mixed) and Devanagari as first class output with a one click script toggle, which Submagic explicitly lacks [2].
6. Chat based editor and agent. Captions chat editor [1], Descript Underlord [1], Vizard Agent [1], Submagic Iris [1]. Hook Lab can do better: every agent proposed FFmpeg edit is re scored and only shown if the predicted retention improves beyond the noise band, with before and after evidence.
7. Min score auto post rule. Vizard [3]. Hook Lab can do better: gate on the lower bound of the interval, and warn when a score is out of distribution for the creator's niche.
8. Brand and voice memory. Munch Studio [1] trains on a business's own materials; Submagic custom dictionary [2]. Hook Lab can do better: learn from the creator's own past posts and their real analytics to personalise predictions, with a clear note when data is thin.
9. Pre post attention heatmap and hold rate. Higgsfield [1]. Hook Lab can do better: publish validation against real retention curves, and show a drop risk timeline for the first 5 seconds with timestamped evidence instead of unexplained brain region labels.

---

## Gap evidence

(a) Virality scores with no published accuracy: CONFIRMED in this slice. Opus's help page lists hook, flow, value, trend but no accuracy [2 Opus]. Opus engineering does publish rigorous human agreement methodology for a judge, but not outcome accuracy [3 Opus]. Vizard, Klap, Quso and Higgsfield publish no validation [Vizard 3, Klap 2, Quso 2, Higgsfield 2]. Third party reviewers repeatedly call the score a shortlist aid, and one test found rankings did not match actual performance [Opus 6]. Partial counter evidence: Quso publishes a 508,000 post reach study, but it does not validate its score [Quso 2].

(b) No uncertainty shown: CONFIRMED. Every score I saw is a single number (Opus 0 to 99 [Opus 2], Klap 0 to 100 [Klap 2], Higgsfield 0 to 100 with a hold rate percentage [Higgsfield 1]). No interval, confidence or "low data" flag found anywhere.

(c) No verification of suggested edits: CONFIRMED with one nuance. No product re scores edits before recommending them; none of the pricing or feature pages mention it. Opus's automated Judge step checks clip quality inside its own pipeline [Opus 3], which is the nearest thing, and it is not user facing.

(d) Weak Hindi and Hinglish support: MOSTLY CONFIRMED. Hindi Devanagari captions are available at Submagic, Descript, VEED and probably others [Submagic 2, Descript 1, VEED 2]; Opus's published language list and 2short's list omit Hindi [Opus 4, 2short 1]. Hinglish in Roman letters is the real hole: Submagic states it does not support it and does not transliterate [Submagic 2], a Reddit user says most apps output Devanagari [CapCut 5], and I found no product offering Hinglish captions or Hinglish hook rewriting in this slice. Rewriting is untested for all of them. Caveat: I did not verify Hindi support on the official sites of Klap, Captions, CapCut and Vizard.

(e) No link between predictions and real outcomes: CONFIRMED. Several tools have post analytics or dashboards (Opus clip analytics [Opus 1], Klap analytics [Klap 1], Submagic publish and analytics [Submagic 1], Munch performance dashboard [Munch 1]), but none close the loop by comparing the earlier prediction to the real result or retraining on it, as far as the pages show. One Vizard testimonial says high score videos "do very well" [Vizard 1b], which is anecdote, not validation.

Closest to Hook Lab's core idea: Higgsfield Virality Predictor (score, hook score, hold rate, peak hook timestamp, heatmap, up to 15 seconds) and Retensis (retention curve and drop off timestamps, snippet level), both without published accuracy. Neither proposes re scored edits or Hinglish rewrites in what I read.
