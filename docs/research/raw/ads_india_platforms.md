# Competitor research: ad creative analytics, India specific tools, platform native hook metrics

Researched 2026-12-09 for Hook Lab. Slice: Part A (ad creative analytics and scoring), Part B (India specific), Part C (platform native metrics).

Conventions
* Reference tags are prefixed per product (for example [AC2] is AdCreative.ai reference 2) so the feature matrix stays unambiguous.
* "(inferred)" marks a technical guess, with one line of reasoning. Everything else is sourced.
* "not found" means I looked within the tool budget and found nothing. It does not mean the thing does not exist.
* Review quotes are under 15 words. Review summaries are my own wording.
* Pricing is as seen in search excerpts or page scrapes today. Several third party price pages disagree, noted where relevant.

Budget note: about 41 tool calls used. Pepper Content, Superads, CreativeX and Marpipe were not researched. VidMob review sites, Gan.ai pricing, invideo INR pricing and Vadoo reviews were not reached.

---

# PART A: Ad creative analytics

## A1. Motion (now positioned as "Runneth")

1. Status: exists, repositioned. The pricing page today sells "Runneth", an AI teammate for creative strategy (research, angles, briefs, ad creation, QA, launch, reporting), not the older dashboard first product [MO1]. Do not confuse with motion.so (a video generator whose connector exists in this environment); different product.
2. Target user: brand and agency creative strategy teams running Meta and TikTok ads [MO1].
3. Core AI features:
   * Natural language agent over connected Meta and TikTok ad accounts for reports, fatigue alerts, creative diversity and persona analysis [MO1]. (inferred) LLM with tool calls over ad platform reporting APIs; the G2 complaint about wrong numbers fits an LLM querying structured data without strict checks.
   * Inspiration library of 31M+ ads, 25,000 creators and organic TikTok feeds [MO1]. (inferred) crawled ad libraries plus embeddings for search; G2 says search is limited to brands [MO2].
   * Angle and hook generation with a "fit" ranking, brand and claim checks [MO1]. (inferred) LLM generation over review mining; ranking probably an LLM or embedding score, not a measured outcome model, since no validation is published.
4. Pricing: Community free tier "coming soon" (waitlist, light usage, 1 seat, MCP access); Professional and Enterprise are "talk to us" with a monthly AI usage allowance (Professional) or unlimited (Enterprise) [MO1]. No public numeric prices today. No INR pricing found.
5. Reviews (G2, 114 reviews): praised for spotting winning ad creative by breaking results down by hook, format and platform. Complained about slow reports on big accounts, recurring bugs, awkward navigation, and an AI agent that sometimes returns wrong data (one title says the agent often returns incorrect data) [MO2].
6. Evidence for scores: no creative score or prediction is offered; it analyses past performance. Nothing to validate. The "fit" numbers for angles (for example 94, 81) are shown in marketing mockups with no methodology [MO1].
7. Hindi and Hinglish: not found.
8. Patents or proprietary: not found. Proprietary asset is the ad inspiration library.

References
* [MO1] https://motionapp.com/pricing
* [MO2] https://www.g2.com/products/motion-2025-12-21/reviews?qs=pros-and-cons

## A2. Foreplay

1. Status: exists [FP1].
2. Target user: freelancers, brands and agencies doing paid social creative (swipe file, competitor tracking) [FP1].
3. Core AI features:
   * Swipe file of saved ads via Chrome extension and mobile app, boards [FP1]. No AI needed.
   * Discovery search over 200M+ ads, sortable by time running and impressions [FP1]. (inferred) crawled Meta Ad Library plus community saves; "time running" is a proxy for winners.
   * Spyder (competitor ad library tracking) and Lens (connect Meta and TikTok accounts, creative analytics and reports) [FP1].
   * Briefs generation ("reverse engineer ad inspiration into a brief") and MCP or API for Claude and ChatGPT [FP1]. (inferred) LLM over transcribed and tagged ads.
4. Pricing, monthly: Basic $59/month (1 user), Workflow $249/month (5 users), Agency $459/month (10 users), Enterprise custom; extra users $20 each; 7 day free trial; annual billing saves 15 percent per the page [FP1]. USD only. No free tier beyond the trial; a G2 reviewer dislikes needing a card to start [FP2].
5. Reviews (G2): praised for saving time, easy daily use and fresh angles for brainstorming. Complained about steep pricing, no flexible single user plan, the briefing feature not working well, no way to hide low quality ads, no Firefox extension [FP2].
6. Evidence for scores: no predictive score. Ranking proxies (days running, impressions) are descriptive. No accuracy claim [FP1].
7. Hindi and Hinglish: not found.
8. Patents or proprietary: not found. Proprietary asset is the community curated ad database.

References
* [FP1] https://www.foreplay.co/pricing
* [FP2] https://www.g2.com/products/foreplay/reviews?qs=pros-and-cons

## A3. Meta's own creative tools (Advantage+ creative, Ads Manager gen AI, Instagram Edits app, native Reels insights)

1. Status: exist and expanding. Advantage+ creative generates and enhances image, video and carousel variants inside Ads Manager [ME1]. At Advertising Week New York 2026 Meta said generating video from existing static assets is generally available [ME2]. Edits is Instagram's free video editing app [ED1][ED2].
2. Target user: advertisers of all sizes (Advantage+); creators (Edits).
3. Core AI features:
   * Advantage+ creative enhancements: roughly 30 to 31 automatic adjustments, about 16 to 17 flagged generative AI (crop, recolour, overlays, music, background generation, text rewrite, translation); several default on [ME3]. Third party counts differ by a point or two, so treat the exact number as approximate. (inferred) diffusion based image editing plus LLM text rewriting, applied at delivery per placement.
   * Image to video animation for static assets [ME2].
   * Risk: REI said Meta auto-enrolled it in an AI tool that distorted a vendor image [ME4]; commentary says Meta's terms put liability for AI edits on the advertiser [ME5].
   * Edits app: auto captions, multilingual; creator tutorials show Hindi, English and Hinglish captioning workflows, sometimes combined with ChatGPT for the Roman script [ED1]. Whether Edits natively outputs Roman Hinglish is not confirmed by an official page; not found.
   * Reels Insights retention chart and skip rate (see Part C) [PL7][PL6].
4. Pricing: Advantage+ creative is free to use inside Ads Manager (you pay for ad spend); Edits is free per the Facebook answers page, which lists it among free caption options [ED2]. No official pricing page for Edits found.
5. Reviews: advertisers praise saved production time but there are documented control and brand safety complaints (REI case) [ME4]. No app store review data gathered for Edits; not found.
6. Evidence for scores: Meta does not show a creative prediction score to the creator in this research. It reports observed Reels retention and skip rate [PL6]. Insights metrics carry Meta's own labels such as "estimated" and "in development" [PL6].
7. Hindi and Hinglish: Advantage+ translation exists but language list not verified; not found. Edits tutorials suggest Hindi works [ED1].
8. Patents or proprietary: Meta delivery and ranking models are proprietary; no specific patents checked. Not found.

References
* [ME1] https://www.facebook.com/business/ads/meta-advantage-plus/creative
* [ME2] https://business.meta.com/news/advertising-week-new-york-2026/
* [ME3] https://starti.ai/news/meta-advantage-creative-enhancements-what-each-one-changes
* [ME4] https://ppc.land/reis-ai-bike-ad-fiasco-reveals-a-meta-auto-enrollment-setting-brands-missed/
* [ME5] https://www.thekeyword.co/news/meta-commercial-terms-ai-liability
* [ED1] https://www.youtube.com/watch?v=ZBT8ZM1sbWY
* [ED2] https://www.facebook.com/fb-answers/which-is-the-best-auto-caption-video-app-for-indian-creators/

## A4. AdCreative.ai (creative scoring product that claims prediction)

1. Status: exists [AC1].
2. Target user: small businesses and agencies generating banner, product shot and short video ads; G2 reviewers are about 91 percent small business per a review analysis [AC3].
3. Core AI features:
   * Generates ad creatives and copy in bulk [AC2].
   * Creative Scoring AI: upload any creative and get a predicted performance and brand recall score [AC1]. A third party analysis says it combines a component model and an eye tracking style saliency model [AC3]; that is the reviewer's description, not a vendor methodology page. (inferred) a regression head on image features plus a saliency network, trained on ad outcome data from its user base.
   * Competitor insights, compliance checker, ad platform integrations [AC1].
4. Pricing (USD): Starter $39/month (20 credits, 1 brand), Professional $249/month (300 credits, 10 brands), Ultimate $999/month (300 credits, 25 brands), Enterprise custom [AC2][AC6]. Annual roughly $20, $125, $500 per month per one source [AC2]; the vendor's own page shows quarterly and yearly "50% off" [AC1]. Video ads and Creative Scoring need Professional or above [AC2]. 7 day trial with 10 credits [AC3]. A credit is spent on download [AC6]. No INR pricing found.
5. Reviews: G2 about 4.3 of 5 (794 to 818 reviews), Trustpilot 3.4 to 3.5 (about 4.5K reviews) [AC3][AC4][AC5]. Praise: ease of use, speed, support. Complaints: limited layout control and templates, trial converting to paid plan and slow refunds, and scores that did not always match live results [AC3].
6. Evidence for scores: claim is predictions "with over 90% accuracy" on performance and brand recall [AC1]. Test behind the number is not published, per an independent review [AC3]. No uncertainty interval shown (none mentioned on the page). Verdict: claimed accuracy, no validation, no uncertainty.
7. Hindi and Hinglish: not found.
8. Patents or proprietary: not found. Training data from users' ad outcomes is proprietary (inferred from the claim of performance training; not confirmed).

References
* [AC1] https://www.adcreative.ai/creative-scoring
* [AC2] https://www.hellyeahai.com/blog/adcreative-ai-pricing
* [AC3] https://promer.ai/blog/adcreative-ai-review
* [AC4] https://www.trustpilot.com/review/adcreative.ai
* [AC5] https://www.g2.com/products/adcreative-ai/reviews
* [AC6] https://superapp.dev/blog/adcreative-ai-pricing

## A5. Vidmob (creative scoring and predictive scoring)

1. Status: exists. Launched Vidmob360 in June 2026 to embed creative data into AI and enterprise tools [VM1]. Has raised over $200M [VM1].
2. Target user: large brands and agencies [VM1][VM3].
3. Core AI features:
   * Creative Scoring: score each ad against brand and platform guidelines before launch, with a library of standard guideline tags [VM4][VM5]. (inferred) computer vision and speech tagging of ad elements, then rule checks; tagging has human reinforcement per the company boilerplate.
   * Predictive creative scoring: model of which creative attributes drive conversion [VM1]. (inferred) tree or regression model on tagged attributes, trained on a brand's own campaign outcomes.
4. Pricing: custom, request a quote [VM3]. No INR.
5. Reviews: not found (review sites not searched).
6. Evidence for scores: the strongest in this slice. A Kroger, Vidmob and MMA Global study reports 81 percent accuracy predicting e-commerce conversion on 1,934 assets, trained on 2025 data and validated on an independent Q1 2026 dataset; aligned creative averaged 4x conversion and up to 70 percent lower cost per conversion [VM1]. Whitepaper with methodology is gated download [VM2]. It is a vendor and customer study, one retailer, accuracy metric not defined in the press release (class balance and baseline unknown). No uncertainty interval mentioned.
7. Hindi and Hinglish: not found.
8. Patents or proprietary: "dozens of proprietary models" and human reinforced tagging claimed [VM1]. Patent search returned nothing usable; not found.

References
* [VM1] https://www.businesswire.com/news/home/20260930743099/en/New-Study-from-Kroger-Vidmob-and-MMA-Global-Finds-Predictive-Creative-Scoring-Can-Forecast-E-commerce-Conversion
* [VM2] https://vidblog.vidmob.com/case-studies/predictive-creative-scoring-kroger
* [VM3] https://vidmob.com/pricing
* [VM4] https://vidmob.com/creative-scoring
* [VM5] https://help.vidmob.com/en/articles/6519983-what-guidelines-are-available-for-creative-scoring

## A6. Pencil (The Brandtech Group)

1. Status: exists, part of The Brandtech Group [PE6].
2. Target user: enterprise brands and agencies generating static and video ads [PE2][PE3].
3. Core AI features:
   * Ad generation (static and video) from brand assets and performance data [PE2].
   * Media Performance Score, 0 to 100, a percentile of predicted click through rate versus the workspace's own Meta ads [PE1]. How it works per Pencil: finds the most similar ads already run in your connected Meta accounts and uses their real CTRs to predict; learns only from your own data; shows "Insufficient data" below a minimum history [PE1]. (inferred) nearest neighbour retrieval over creative embeddings, then a weighted CTR estimate.
   * Custom scores per brand [PE1].
4. Pricing: Pro and Enterprise custom pricing; monthly billing toggle with 20 percent saving shown [PE2]. No numeric prices on page. No INR.
5. Reviews: a 2026 review calls the score directionally useful for ranking variants in a batch but not a precise forecast for a specific account [PE5]. Other review data not gathered.
6. Evidence for scores: best methodology disclosure here. Official help page explains method and the minimum data gate [PE1]. Published accuracy claims are secondary: "84% for winners and 91% for losers" on about $2B of spend [PE3], and a "70.5 correlation" [PE4]; I could not find the primary Pencil page for either, so treat as unverified. No confidence interval shown; the "Insufficient data" state is the only uncertainty signal.
7. Hindi and Hinglish: not found.
8. Patents or proprietary: not found. Design around: scoring relative to your own history is their moat.

References
* [PE1] https://help.trypencil.com/en/articles/9669079-how-does-the-media-performance-score-work
* [PE2] https://trypencil.com/pricing
* [PE3] https://botapolis.com/tools/pencil
* [PE4] https://superscale.ai/alternatives/pencil/pricing
* [PE5] https://adlibrary.com/posts/pencil-ai-review-2026
* [PE6] https://thebrandtechgroup.com/bcg-and-pencil-join-forces-to-scale-ai-adoption-in-marketing/

---

# PART B: India specific

## B1. invideo AI (invideo.io)

1. Status: exists; now marketed as an agentic video editor ("Agent Two") with multiple third party video models such as Seedance, Kling and Veo [IV1][IV2]. Indian origin not verified here; one review page names founder Sanket Shah [IV3] but I did not confirm headquarters. Treat "Indian company" as unconfirmed.
2. Target user: general creators, marketers and AI video makers [IV2].
3. Core AI features: prompt to video with an agent that routes shots to models [IV2]. (inferred) LLM planner plus text to video and image models plus TTS; credit metering confirms generation cost per call [IV1].
4. Pricing (USD, per seat): Starter $20 list or $10 billed annually (400 credits per month), Plus $60 list or $24 annual (2,000 credits), Max $150 list or $60 annual (5,000 credits) [IV1]. An older FAQ quotes Plus $20, Max $100, Generative $200, Elite $1,000 per month, so tiers changed recently [IV2]. Free tier limits and INR pricing: not found.
5. Reviews: only a single blogger review seen, positive on value [IV3]. Review sites not gathered.
6. Evidence for scores: no scores.
7. Hindi and Hinglish: not found.
8. Patents or proprietary: not found.

References
* [IV1] https://invideo.io/pricing/
* [IV2] https://invideo.io/faq/which-invideo-pricing-plan-is-best-for-ai-video-creators/
* [IV3] https://www.fahimai.com/invideo

## B2. Vadoo AI

1. Status: exists [VA1]. A different site vadu.ai appears in results; do not conflate.
2. Target user: creators and marketers making Shorts, Reels and TikToks, with long to short repurposing [VA3][VA4]. Indian origin not verified.
3. Core AI features: multi model AI video and image generation (Kling, Veo and others), AI captions, B-roll, transitions [VA1]; trendy creator style caption templates, subtitles in 50+ languages [VA4]; long to short repurposing and auto posting [VA3]. (inferred) ASR then template based caption rendering; repurposing probably transcript plus LLM segment scoring (no method stated).
4. Pricing (USD, sources disagree): Pro $39/month with 3,500 credits, Advance $99/month with 10,000 credits, a $249 tier, Starter free to start [VA1]. An older page shows Pro $39 and Advance $99 with video count limits (100 and 400 videos per month), annual $31 and $79 [VA2]. A third party lists Starter at $19 [VA3]. Free tier exists with limits (20 videos per month, 1m30s) on the older page [VA2]. No INR found.
5. Reviews: not found.
6. Evidence for scores: none; no scoring.
7. Hindi and Hinglish: "50+ languages" for subtitles claimed [VA4]; Hindi and Roman Hinglish specifics not found.
8. Patents or proprietary: not found.

References
* [VA1] https://www.vadoo.tv/pricing-vadoo-ai
* [VA2] https://www.vadoo.tv/pricing
* [VA3] https://vidrush.ai/apps/vadoo
* [VA4] https://www.vadoo.tv/free-ai-video-generator

## B3. Gan.ai

1. Status: exists. Indian company: Gan Studio Private Limited, Noida address, raised $5.25M seed in May 2023 (Sequoia Surge among investors), 14 employees as of May 2026 [GA1][GA2].
2. Target user: enterprises doing personalised AI video at scale (avatars from text scripts) [GA1]. Not a creator hook tool.
3. Core AI features: text script to avatar video, personalisation [GA1]. (inferred) neural talking head and voice cloning pipeline.
4. Pricing: not found.
5. Reviews: not found.
6. Evidence for scores: none.
7. Hindi and Hinglish: not found in this session.
8. Patents or proprietary: not found.

References
* [GA1] https://tracxn.com/d/companies/ganai/__e9YeY2ZGUWNbe3kvUGBGAWI9XDCZsvIYRCrumVs8ykc
* [GA2] https://m.economictimes.com/tech/funding/ai-video-startup-gan-ai-raises-5-25-million/articleshow/100454996.cms

## B4. Sarvam AI (platform, own apps, third parties)

1. Status: exists, Indian company founded 2023 [SA3]. Models today: Saaras V4 (speech recognition, 22 Indian languages plus English, output modes include transcribe, translate and codemix), Saaras V3, Bulbul V4 Flash and V3 (text to speech, 11 languages), Mayura (translation that reads code-mixed input), Sarvam Vision 2.1 [SA1][SA2]. Own apps and products: Indus chat app (Feb 2026, built on Sarvam 105B), Sarvam Dictate (Nov 23, 2026, dictation API), Sarvam Extract (Nov 24, 2026) [SA3]. Sarvam 30B and 105B were open sourced in March 2026 [SA3].
2. Target user: developers and enterprises building Indic voice and text apps [SA2].
3. Core AI features: ASR with diarization, timestamps and code mixing [SA4]; Saaras V3 trained on over 1M hours of Indian speech [SA4 snippet]; TTS with a Hinglish voice demo [SA5]. (inferred) large scale multilingual speech encoder decoder; codemix output mode probably a decoding mode or post process.
4. Pricing: free start and API subscription key; numeric price per hour not found in this session. INR pricing not found.
5. Reviews: developer enthusiasm in tutorials; no review sites gathered. A Medium style post asks whether it handles code switching (inconclusive, snippet only).
6. Evidence for scores: no creative scores. ASR accuracy figures not read; not found.
7. Hindi and Hinglish: strongest Indian candidate. Hindi Devanagari ASR and TTS supported; "codemix" output mode and Hinglish voices named [SA1][SA5]. Whether codemix emits Roman script or mixed script was not verified.
8. Patents or proprietary: models are proprietary except the open sourced LLMs [SA3].
9. Third party products built on Sarvam for creators: none found (search returned only Sarvam's own pages).

References
* [SA1] https://www.sarvam.ai/models
* [SA2] https://www.sarvam.ai/
* [SA3] https://en.wikipedia.org/wiki/Sarvam_AI
* [SA4] https://www.sarvam.ai/apis/speech-to-text
* [SA5] https://www.sarvam.ai/blogs/bulbul-v3

## B5. Hinglish caption tools used by Indian creators (CapCut, Edits, and small indie tools)

1. Status: all appear to exist. Items seen: CapCut (most recommended free option per a Facebook answers page), Instagram Edits, captionlagao.com [HC5]; videocaptions.ai (ranks itself first, claims transliteration of Devanagari output to Roman) [HC1]; ClipCaptions (Reddit launch in r/indianyoutubers, free beta, March 2026) [HC2]; an unnamed app for Hindi, English, Hinglish, Marathi, Bengali and Tamil subtitles [HC3]; EditCap (claims 96 percent accuracy) [HC6]; Auto Captions and CaptionSwift (free options listed by a blog; the page itself returned 404 on direct fetch, so only the search excerpt is used) [HC7].
2. Target user: Indian Reels and Shorts creators and editors.
3. Core AI features: ASR for mixed Hindi and English then caption templates. (inferred) Whisper or a similar ASR, then an LLM or transliteration step to Roman script, since Whisper tends to emit Devanagari for Hindi.
4. Pricing: free beta or free tiers for the indie tools [HC2][HC8]; no numeric prices gathered.
5. Reviews: only launch posts by the makers and listicles by vendors. The independent signal is an r/premiere thread where an Indian editor asks how others produce Hinglish captions because mainstream tools struggle (thread could not be read; only its title and opener seen) [HC4].
6. Evidence for scores: no scores. Accuracy numbers like "96%" are vendor claims with no method [HC6].
7. Hindi and Hinglish: the whole category exists because Roman script Hinglish is a gap in big editors [HC4][HC2].
8. Patents or proprietary: not found.

How Indian creators handle Hinglish today (best evidence available, thin): use CapCut or Instagram Edits auto captions, then fix spelling by hand; some pair Edits with ChatGPT to get Roman script captions [ED1]; a long tail of new indie caption apps promises "proper" Hinglish [HC1][HC2][HC3]. Hook writing: no dedicated Indian hook tool found; ChatGPT style prompting is the visible pattern [ED1]. I could not read r/IndianYoutubers threads about hooks within budget; confidence is low.

References
* [HC1] https://www.videocaptions.ai/blog/best-hinglish-caption-apps
* [HC2] https://www.reddit.com/r/indianyoutubers/comments/1s8rbow/built_an_ai_caption_tool_with_proper_hinglish/
* [HC3] https://www.reddit.com/r/indianyoutubers/comments/1re6roe/i_kept_getting_stuck_writing_video_captions_for/
* [HC4] https://www.reddit.com/r/premiere/comments/1o5ifqq/hinglish_captions_indian_editors_how_do_you_do_it/
* [HC5] https://www.facebook.com/fb-answers/which-is-the-best-auto-caption-video-app-for-indian-creators/
* [HC6] https://www.instagram.com/popular/best-app-for-hinglish-captions/
* [HC7] https://www.akashjaggi.com/blog/best-hinglish-subtitle-generators
* [HC8] https://www.reddit.com/r/SideProject/comments/1s8qwmm/i_built_a_caption_tool_that_actually_gets/

## B6. Not covered

* Pepper Content, Superads, CreativeX, Marpipe: not researched (budget). Gnani.ai appeared in results; it is an Indian enterprise voice AI company (Bengaluru, founded 2016) and not a creator tool [GA3 below].
* [GA3] https://enterpriseai.economictimes.indiatimes.com/news/industry/gnaniai-secures-10-million-in-funding-to-boost-global-expansion-and-ai-capabilities/129925935

---

# Platform native hook metrics (Part C)

Caveat: official YouTube Shorts and Instagram consumer help pages for these exact metrics were not fetched (the help page I tried for Instagram returned "not available"). Where I cite Meta, it is the official developer documentation. For YouTube, I rely on official community answers and a third party guide. Treat "since when" as approximate unless marked.

| Platform | Metric name | Definition | Where shown | Since when | Source |
|---|---|---|---|---|---|
| YouTube Shorts | Shown in feed | Number of times the Short was shown in the Shorts feed | Studio, Analytics, Content, Shorts, select a Short | Reported by creators in 2023 (see next row); exact date not confirmed | [PL1] |
| YouTube Shorts | How many chose to view, also called "Viewed vs. swiped away" and "Stayed to watch" | Share of feed impressions where the viewer chose to watch versus swiped away | Same place, Engagement tab | YouTube announced "Viewed vs Swiped Away" as a new Shorts metric; a creator thread on it dates from about March 2023 (inferred from thread id; official date not found) | [PL3][PL4][PL2] |
| YouTube Shorts | Views and Engaged views | Since 2025 a view counts when playback starts; engaged views is the stricter count | Studio | Counting changed three times in 2025 and 2026 per a third party guide | [PL2] |
| YouTube Shorts | Audience retention, Average view duration, Average percentage viewed (can exceed 100 percent with loops) | Retention graph of viewers over the timeline; key moments (Intros, Top moments, Spikes, Dips) only appear for videos of at least 60 seconds and 100 views, so usually not Shorts | Studio video analytics | Key moments help page current; start date not found | [PL5][PL2] |
| Instagram Reels | Skip rate | Percentage of views from people who skipped during the first 3 seconds; skipped initial views divided by initial views, where an initial view is the first play in a reel session. Labeled estimated and in development | Reel Insights; API field reels_skip_rate | Announced Aug 2025, replacing "view rate" | [PL6][PL7] |
| Instagram Reels | Retention chart | Graph of when viewers drop during playback | Reel Insights | Aug 2025 | [PL7] |
| Instagram Reels | Average watch time (ig_reels_avg_watch_time) and total watch time | Average time spent playing the reel; total includes replays | Reel Insights; API | Start date not found | [PL6] |
| Instagram Reels | Views, Reach | Views: total plays on Instagram (metric in development). Reach: unique accounts that saw the reel at least once (estimated) | Reel Insights; API | Impressions deprecated for media created after July 2, 2024 | [PL6] |
| Instagram (ads) | 3 second video plays | Plays of at least 3 seconds; a Meta Ads metric that predates Reels skip rate | Ads Manager | not found | [PL10] |
| TikTok | Average watch time | Average duration viewers watched the video | TikTok Studio analytics | not found | [PL8] |
| TikTok | Watched full video | Finish rate, percentage who watched the entire video | TikTok Studio analytics | not found | [PL8][PL9] |
| TikTok | Retention rate | Percentage of viewers still watching at a given time, shown as a graph | TikTok Studio, video analytics | not found | [PL8][PL9] |

Key takeaway for Hook Lab: Instagram now publishes a 3 second skip rate and a retention curve, and YouTube publishes feed swipe away. These are exactly the labels to use as prediction targets and as post publish ground truth. None gives a 5 second metric directly, so a "kept watching past 5 seconds" label must be derived from the retention curve or from client side data; the YouTube Analytics and Instagram Graph APIs expose retention and skip rate for creators who connect accounts (Graph API confirmed [PL6]; YouTube Analytics API not checked).

References
* [PL1] https://support.google.com/youtube/thread/467247435/recent-shorts-not-being-shown-in-the-shorts-feed?hl=en
* [PL2] https://conthunt.app/blog/youtube-shorts-analytics
* [PL3] https://www.youtube.com/watch?v=15zBy8hbPeI
* [PL4] https://www.reddit.com/r/youtubers/comments/11o1lk0/whats_a_good_viewed_vs_swipedaway_rate_on_youtube/
* [PL5] https://support.google.com/youtube/answer/9314415
* [PL6] https://developers.facebook.com/docs/instagram-platform/reference/instagram-media/insights
* [PL7] https://www.socialmediatoday.com/news/instagram-adds-retention-insights-reels/758464/
* [PL8] https://www.tiktok.com/creator-academy/en/article/tool-analytics-intro
* [PL9] https://sproutsocial.com/insights/tiktok-metrics/
* [PL10] https://blog.hootsuite.com/social-video-metrics/

---

# Feature matrix rows

Cell values: yes, no, partial, ? followed by a reference. "no" means the product's own pages and reviews I read do not show it; where I did not look, I write "?". Columns: Motion/Runneth, Foreplay, Meta tools (Advantage+ and Instagram insights), Edits app, AdCreative.ai, Vidmob, Pencil, invideo AI, Vadoo, Gan.ai, Sarvam, Hinglish caption tools (as a group).

| ID | Feature | Motion | Foreplay | Meta tools | Edits | AdCreative.ai | Vidmob | Pencil | invideo | Vadoo | Gan.ai | Sarvam | Hinglish caption tools |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F01 | Virality or hook score on uploaded video | no [MO1] | no [FP1] | no [PL6] | no [ED1] | partial [AC1] (ad creative score, images mostly) | partial [VM4] | partial [PE1] (CTR percentile, Meta ads) | no [IV1] | no [VA1] | no [GA1] | no [SA1] | no [HC1] |
| F02 | Published accuracy or validation | no [MO1] | no [FP1] | no [PL6] | no [ED1] | partial [AC1] (claim only) | yes [VM1] (vendor study) | partial [PE3] (secondary claims) | no [IV1] | no [VA1] | no [GA1] | ? | partial [HC6] (vendor claim) |
| F03 | Uncertainty or confidence with score | no [MO1] | no [FP1] | partial [PL6] ("estimated" labels) | no [ED1] | no [AC1] | ? [VM1] | partial [PE1] ("Insufficient data" gate) | no [IV1] | no [VA1] | no [GA1] | ? | no [HC1] |
| F04 | Second by second retention or drop-off prediction | no [MO1] | no [FP1] | partial [PL7] (observed, not predicted) | no [ED1] | no [AC1] | ? [VM4] | no [PE1] | no [IV1] | no [VA1] | no [GA1] | no [SA1] | no [HC1] |
| F05 | Predicted visual attention heatmap | no [MO1] | no [FP1] | no [ME1] | no [ED1] | partial [AC3] (saliency model per reviewer) | ? [VM4] | ? [PE1] | no [IV1] | no [VA1] | no [GA1] | no [SA1] | no [HC1] |
| F06 | Long to short auto clipping | no [MO1] | no [FP1] | no [ME1] | ? [ED1] | no [AC1] | no [VM4] | no [PE2] | ? [IV2] | yes [VA3] | no [GA1] | no [SA1] | ? [HC1] |
| F07 | Animated or auto captions | no [MO1] | no [FP1] | no [ME1] | yes [ED1] | no [AC1] | no [VM4] | no [PE2] | ? [IV2] | yes [VA4] | no [GA1] | no [SA1] | yes [HC2] |
| F08 | Hindi (Devanagari) captions or transcription | no [MO1] | no [FP1] | ? [ME1] | yes [ED1] | ? [AC1] | ? [VM4] | ? [PE2] | ? [IV2] | partial [VA4] (50+ languages claimed) | ? [GA1] | yes [SA4] | yes [HC3] |
| F09 | Hinglish (Roman code-mixed) support | no [MO1] | no [FP1] | ? [ME1] | partial [ED1] (via tutorials) | ? [AC1] | ? [VM4] | ? [PE2] | ? [IV2] | ? [VA4] | ? [GA1] | partial [SA1] (codemix mode, Roman output unverified) | yes [HC2] (vendor claims) |
| F10 | Hook or script generation with an LLM | yes [MO1] | partial [FP1] (briefs) | partial [ME1] (copy and text variants) | no [ED1] | yes [AC1] (text generator) | no [VM4] | yes [PE2] | yes [IV1] | partial [VA3] | partial [GA1] (scripts to avatar) | yes [SA3] (Indus, Sarvam LLMs) | no [HC1] |
| F11 | Personalised to creator's own voice or style | partial [MO1] (brand rules) | no [FP1] | no [ME1] | no [ED1] | partial [AC1] (brand fine-tune) | partial [VM5] (brand guidelines) | partial [PE1] (own ad history, custom scores) | ? [IV1] | partial [VA1] (consistent character) | partial [GA1] | no [SA1] | no [HC1] |
| F12 | Automated edits (zoom, cuts, silence removal, B-roll) | partial [MO1] (video editing) | no [FP1] | partial [ME1] (crop, effects, animation) | ? [ED1] | no [AC1] | no [VM4] | partial [PE2] | yes [IV1] | yes [VA1] (B-roll, transitions) | no [GA1] | no [SA1] | no [HC1] |
| F13 | Edits verified by re-scoring before recommended | no [MO1] | no [FP1] | no [ME1] | no [ED1] | partial [AC1] (scores variants before download) | partial [VM4] (pre-launch scoring) | partial [PE5] (rank batch, then test) | no [IV1] | no [VA1] | no [GA1] | no [SA1] | no [HC1] |
| F14 | Thumbnail or cover generation or scoring | no [MO1] | no [FP1] | no [ME1] | ? [ED1] | partial [AC1] (image ads scored) | ? [VM4] | ? [PE2] | ? [IV1] | partial [VA1] (images) | no [GA1] | no [SA1] | no [HC1] |
| F15 | Title generation, scoring or A/B testing | no [MO1] | no [FP1] | partial [ME1] (variant testing) | no [ED1] | partial [AC1] (A/B support) | no [VM4] | ? [PE2] | no [IV1] | no [VA1] | no [GA1] | no [SA1] | no [HC1] |
| F16 | Links predictions to real post-publish analytics | partial [MO1] (analysis only, no prediction) | partial [FP1] (Lens reports) | yes [PL6] (insights, observed) | no [ED1] | partial [AC1] (platform integrations) | yes [VM1] (model trained and validated on outcomes) | yes [PE1] (learns from your connected Meta ads) | no [IV1] | no [VA1] | no [GA1] | no [SA1] | no [HC1] |
| F17 | Library of reference or outlier examples | yes [MO1] | yes [FP1] | no [ME1] | no [ED1] | partial [AC1] (competitor insights) | ? [VM4] | ? [PE2] | no [IV1] | no [VA1] | no [GA1] | no [SA1] | no [HC1] |
| F18 | Trend or competitor research | yes [MO1] | yes [FP1] | no [ME1] | no [ED1] | partial [AC1] | ? [VM4] | ? [PE2] | no [IV1] | no [VA1] | no [GA1] | no [SA1] | no [HC1] |
| F19 | Public API, MCP server or integrations | yes [MO1] (MCP, Meta, TikTok, many) | yes [FP1] (MCP and API) | yes [PL6] (Graph API) | no [ED1] | partial [AC1] (ad platform integrations) | yes [VM1] (Vidmob360 embeds into tools) | ? [PE2] | ? [IV1] | partial [VA1] | ? [GA1] | yes [SA2] | no [HC1] |
| F20 | Free tier available | partial [MO1] (Community "coming soon") | no [FP1] (7 day trial only) | yes [ME1] | yes [ED2] | partial [AC3] (7 day trial, 10 credits) | no [VM3] | no [PE2] | ? [IV1] | yes [VA2] (older page) | no [GA1] | yes [SA2] (free start) | yes [HC2] (free beta) |

---

# Ideas worth reimplementing

1. Score relative to the creator's own history, with a refusal state.
   * User gets: a score that means "better than your usual Reels" rather than a vague global number, and an honest "not enough data" when history is thin.
   * Who does it: Pencil (percentile of CTR versus your own ads, "Insufficient data" gate) [PE1].
   * Hook Lab, better: combine a global model with a per-creator calibration, report a predicted share keeping watch past 5 seconds with an uncertainty interval, and show how wide the interval is for new creators instead of hiding it.

2. Brand or guideline checks before launch.
   * User gets: pass or fail on rules like hook in first 3 seconds, logo timing, on screen text size.
   * Who does it: Vidmob guideline scoring [VM4][VM5]; Motion brand and claim checks [MO1].
   * Hook Lab, better: tie each rule to a measured effect size from its own labelled data, so a rule is only shown if it moves the retention label.

3. Held out validation published as a headline.
   * User gets: trust. Vidmob's 81 percent on a time split validation is the only quantified claim in the slice [VM1].
   * Hook Lab, better: publish accuracy, calibration and interval coverage on Indian Hinglish Reels, with the baseline (for example always predicting the median) next to it, since the Vidmob release gives no baseline.

4. Skip rate and retention curve as the target and the ground truth.
   * User gets: predictions in the same units as the metrics Instagram and YouTube now show [PL6][PL7][PL2].
   * Who does it: platforms report it after posting; no competitor in this slice predicts it before posting.
   * Hook Lab, better: predict the first 5 seconds retention and the drop points, then compare to the creator's real skip rate after posting through the Graph API, and use the gap to recalibrate.

5. Rank a batch of variants then test the top few.
   * User gets: cheaper creative testing.
   * Who does it: Pencil workflow, AdCreative.ai scoring before download [PE5][AC1].
   * Hook Lab, better: generate FFmpeg edit variants, re-score each, and only recommend an edit if the predicted gain exceeds the interval width, which no product here does.

6. MCP and API access to inspiration data.
   * User gets: use the data inside Claude or ChatGPT.
   * Who does it: Foreplay, Motion [FP1][MO1].
   * Hook Lab, better: expose scoring and edit verification as an MCP tool so agencies can script batch checks.

7. Creator style caption templates and Hinglish aware captions.
   * User gets: ready look and correct Roman script spelling.
   * Who does it: Vadoo templates [VA4]; indie Hinglish caption tools [HC1][HC2]; Sarvam codemix ASR as a possible engine [SA1].
   * Hook Lab, better: choose Roman or Devanagari per creator, and measure whether caption style changes the 5 second retention label.

---

# Gap evidence

(a) Virality or creative scores with no published accuracy: mostly confirmed, with one exception.
* Confirmed: AdCreative.ai claims over 90 percent accuracy but the test is not published [AC1][AC3]; Pencil's headline accuracy figures appear only on third party pages [PE3][PE4]; Motion and Foreplay publish no score at all [MO1][FP1].
* Counter evidence: Vidmob published a time split study with 81 percent accuracy (vendor and one retailer, baseline not stated) [VM1][VM2]; Pencil publishes how its score is computed [PE1].
* No product in this slice scores a short organic Reel or Short for hook retention.

(b) No uncertainty shown: confirmed, with a partial exception.
* No product shows a confidence interval in anything I read. Pencil's "Insufficient data" state is the nearest thing [PE1]. Meta labels its own metrics as "estimated" in documentation [PL6] but that is about measurement, not forecasting.

(c) No verification of suggested edits: confirmed.
* Variant ranking exists (generate many, rank by score) [PE5][AC1], but I found no product that applies an edit, re-scores it, and recommends only if the score gain clears a threshold. Meta applies its enhancements automatically with no pre check, and REI's case shows the downside [ME3][ME4].

(d) Weak Hindi and Hinglish support: mostly confirmed for ad analytics, rejected for the speech layer.
* Confirmed: none of the ad analytics products (Motion, Foreplay, AdCreative.ai, Vidmob, Pencil) mention Hindi or Hinglish on the pages I read; status is "not found", not proof of absence.
* Rejected for infrastructure: Sarvam offers Hindi ASR and TTS with a code-mix mode [SA1][SA4], and several indie tools target Roman Hinglish [HC1][HC2]. Indian editors still ask how to do Hinglish captions in mainstream editors [HC4], so the pain is real.
* Nobody found offers Hinglish hook writing or Hinglish aware hook scoring.

(e) No link between predictions and real outcomes: partly rejected.
* Rejected: Vidmob trains and validates on real conversion outcomes [VM1]; Pencil learns from the customer's own Meta ad CTRs [PE1].
* Confirmed for creators: those links work on paid ad data for brands. None connects a pre-publish prediction for an organic Reel or Short to that creator's real post publish retention. Meta and YouTube expose the outcome metrics [PL6][PL2] but no third party in this slice closes the loop for organic creators.
