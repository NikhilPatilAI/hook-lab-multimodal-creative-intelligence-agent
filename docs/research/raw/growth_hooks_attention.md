# Competitor research: YouTube growth tools, hook and script tools, attention prediction

Research date: 2026-12-09. Method: Firecrawl search and scrape of official pages first, then review sites and third party comparisons. Reference numbers are local to each product section. In the feature matrix, a cell such as `yes [2]` points to reference 2 in that product's own list.

Reading guide for labels:
* "(inferred)" marks a technical guess, with one line of reasoning.
* "not found" means the item was searched for and nothing public turned up.
* In the matrix, `no` means the capability was not present in the public materials read; `?` means not verified.
* "Claim" means the vendor said it; it is not independent proof.

Products covered: vidIQ, TubeBuddy, Spotter Studio, 1of10, Sandcastles, two hook generator apps (Viral Hooks AI, Hookly), OpusClip (virality score, added as the most prominent score product), Dragonfly AI, Neurons (Neurons Predict, now Neurons AI), Attention Insight, and Hippoc AI (added as a second attention tool that publishes an accuracy number).

---

## 1. vidIQ

1. Status: exists, checked 2026-12-09. Pricing page was served from cache dated 2026-12-08. The product has moved heavily toward AI credits, an AI Coach, clipping, thumbnails, a script writer and an MCP server available on every plan [1][4].
2. Target user: YouTube creators of all sizes (and Instagram creators), plus Enterprise plans for brands, agencies and networks managing more than three channels [1].
3. Core AI features and how they probably work:
   * AI Coach: chat assistant with modes (Regular, Deep Thinking, Max Mode) that answers questions about the creator's channel and can also make thumbnails and clips from chat [4]. (inferred) An LLM with tool calls into vidIQ's channel and keyword data, because credits are charged per message and the coach cites channel data.
   * Outlier Score: compares a video's views with that channel's typical views, so 5x means five times usual [1]. This is a descriptive ratio, not a prediction.
   * Clipping: turns long videos into Shorts with reframing to the active speaker, auto captions and cuts that avoid breaking mid sentence [2]. (inferred) Speech to text, speaker diarisation and face tracking, then an LLM or heuristic ranks segments.
   * Script Writer: generates scripts said to match the creator's style [5]. (inferred) LLM prompted with channel transcripts.
   * Thumbnail generation (22 credits per generation) [1], title and thumbnail scoring and A/B insight tools (seen in the connected vidIQ MCP tool list in this session, no public URL, [9]).
   * vidIQ MCP: connects the account to Claude, ChatGPT or any MCP client, included on every plan including Free, using the same credits [1].
4. Pricing (USD, US list prices; local pricing may vary) [1]:
   * Free: $0, 150 AI credits per month, trends, content ideas, AI Coach tips, MCP.
   * Boost: $16.58 per month billed yearly ($199 per year); page metadata lists $19 per month on monthly billing. 2,000 AI credits per month (selectable up to 3,000).
   * MAX: $39 per month billed yearly ($468 per year); metadata lists $49 per month monthly. 6,000 credits per month, Max Mode, up to 11 hours of short clipping and generations.
   * Enterprise: custom. Boost plus Coaching: 1 on 1 coach, English channels only.
   * Credits reset monthly and do not roll over. Example costs: AI Coach message 10 credits, thumbnail 22 credits [1].
5. Reviews:
   * Praise: channel growth guidance, AI mentoring, idea and thumbnail help, strong SEO and keyword tools from long term users [6][8]. G2 shows 4.5 of 5 from 34 reviews, many marked incentivised [8].
   * Complaints: Trustpilot average 3.6 from about 1.3K reviews [7]. Recurrent themes are the credit system (credit costs raised, plan credits running out early), difficult cancellation and refused refunds after trial or accidental renewal, and AI advice described as random or generic [6][7].
6. Evidence for scores: nothing published. No accuracy, validation study or uncertainty found for title, thumbnail or channel scores. The Outlier Score is a ratio of past views, not a forecast [1].
7. Hindi and Hinglish: Hindi is selectable as a language in the Clipping tool [3]. Hinglish: not found.
8. Patents or proprietary: none found. Proprietary data assets are the channel and keyword database and the Outlier index.

References:
* [1] https://vidiq.com/pricing (redirects to https://vidiq.com/plans/)
* [2] https://vidiq.com/features/clipping/
* [3] https://support.vidiq.com/en/articles/11519169-clipping
* [4] https://support.vidiq.com/en/articles/8017871-ai-coach
* [5] https://vidiq.com/features/script-writer/
* [6] https://www.trustpilot.com/review/vidiq.com?page=3
* [7] https://www.trustpilot.com/review/vidiq.com?page=9
* [8] https://www.g2.com/sellers/vidiq
* [9] Observation only: tool list of the vidIQ MCP connector available in this research session (no public URL).

---

## 2. TubeBuddy

1. Status: exists, checked today [1]. Pricing page shows a Black Friday style 50 percent banner in cached content.
2. Target user: YouTube creators; Legend for established channels; Enterprise for brands with three or more channels. Creator plans are not available to businesses, to channels over 50k subscribers, or to teams above set limits [1].
3. Core AI features and how they probably work:
   * Title Generator: AI titles from a topic or keywords [2].
   * Thumbnail Analyzer: predictive thumbnail scores graded by AI plus heatmaps showing what the audience is likely to see; used with Click Magnet [2][3]. (inferred) A saliency model for the heatmap and a classifier or regression on thumbnail features for the score, because the page pairs heatmaps with scores.
   * Suggested Shorts: AI picks the best moments of a long video to repurpose as Shorts [2][3].
   * A/B testing of thumbnails, titles and descriptions on live traffic, winner declared at 95 percent statistical significance [4]. This is a real measurement, not a prediction.
   * Retention Analyzer, Keyword Explorer, SEO Studio, bulk tools (Legend tier) [1].
4. Pricing: official numeric prices were not readable from the scraped page (script rendered). It shows tiers Pro, Legend, Enterprise (custom), 20 percent saving for yearly billing, monthly or yearly options, and a 30 day refund policy [1]. Third party figures conflict, so treat as unconfirmed:
   * 1of10 blog: Pro $43.20 per year, Legend $278.28 per year [8].
   * Outlierkit (says it copied TubeBuddy's own comparison, checked 2026-09-28): Pro $12 per month billed annually, Legend $27 per month billed annually [9].
   * Activepieces: Pro $6 per month ($4.80 yearly), Legend $32.99 per month ($24.80 yearly) [10].
   * Free tier: free Chrome extension with limited tools; the Thumbnail Generator is free with limits (one custom image, no templates) [2].
5. Reviews:
   * Praise: keyword and SEO tools, tag explorer, best time to publish, community and support [5][6][7]. Capterra 4.4; G2 44 reviews, mostly 4 and 5 stars [6][7].
   * Complaints: Trustpilot rated Poor from 26 reviews, mainly repeated charges, hard cancellation and weak support [5]. Reddit new creators question paying monthly with no income [11]. A competitor blog scores its idea and research layer low because it has no outlier discovery [8].
6. Evidence for scores: the Thumbnail Analyzer score has no published accuracy that was found. The A/B test method states its 95 percent significance rule [4], which is a statistical test of live results.
7. Hindi and Hinglish: not found.
8. Patents or proprietary: none found.

References:
* [1] https://www.tubebuddy.com/pricing
* [2] https://www.tubebuddy.com/tools/ai-tools
* [3] https://www.tubebuddy.com/thumbnail-analyzer-title-generator/
* [4] https://www.tubebuddy.com/tools/youtube-thumbnail-test
* [5] https://www.trustpilot.com/review/www.tubebuddy.com
* [6] https://www.g2.com/products/tubebuddy/reviews
* [7] https://www.capterra.com/p/172520/TubeBuddy/reviews/
* [8] https://1of10.com/blog/tubebuddy-pricing-review/
* [9] https://outlierkit.com/resources/tubebuddy-pricing/
* [10] https://www.activepieces.com/blog/how-much-does-tubebuddy-cost-2026-pricing-guide
* [11] https://www.reddit.com/r/NewTubers/comments/1p61bhx/tubebuddy_opinions_good_for_new_youtubers/

---

## 3. Spotter Studio

1. Status: shut down as a public product. In October 2025 Spotter ended public access to Studio and moved it inside the company; spotterstudio.com now redirects to spotter.com, a creator financing and brand deals business [1][2]. Not a rebrand and not an acquisition; the AI suite became an internal tool. Spotter had cut about 40 percent of staff in 2025 after missing financial goals [1][4].
2. Target user (when public): YouTube long form creators, with MrBeast and Dude Perfect among beta users [1].
3. Core AI features (historical): digest a creator's whole channel to suggest topics, draft thumbnails, plan projects; earlier tool Title Exploder [1]. (inferred) LLM retrieval over the channel's titles and stats.
4. Pricing: not applicable now. Historic pricing not verified.
5. Reviews: not researched because the product is closed.
6. Evidence for scores: none found.
7. Hindi and Hinglish: not found.
8. Patents or proprietary: not found. Lesson from the shutdown: the CEO said big platforms are racing to build ideation inside their own ecosystems [1]. Standalone ideation tools carry platform risk.

References:
* [1] https://www.tubefilter.com/2025/10/22/spotter-studio-shutdown-layoffs/
* [2] https://www.spotter.com/
* [3] https://eden.so/vs/spotter/
* [4] https://www.bloomberg.com/news/articles/2025-06-18/startup-that-bet-on-youtube-stars-misses-financial-goals-slashes-staff

---

## 4. 1of10

1. Status: exists, checked today. Black Friday promo (Pro at half price for year one) ended 2026-11-30 [1].
2. Target user: YouTube creators who publish weekly; agencies via paid seats; claims 100,000+ creators [1].
3. Core AI features:
   * Outlier Finder: finds videos far above their channel average (10x to 100x per its own review post) [3]. Descriptive ratio.
   * Title, idea and thumbnail generators trained or prompted with outlier data [1][3]. (inferred) LLM and image model conditioned on retrieved outlier examples, since the pitch is "based on what is working".
   * Optimize: proposes new title and thumbnail packages for already published videos [3].
   * AI Video Editor: cuts, cleans and colour grades talking head footage [7]. (inferred) Silence and filler removal from transcripts plus preset grading.
   * MCP and API access on Pro [1].
4. Pricing (USD) [1]:
   * Free: $0, 60 credits per month, outlier search limited to 5 results, one channel, no watermark claim on paid only.
   * Basic: $19 per month, or $15 per month billed $180 yearly. Credit figure for Basic is garbled in the scrape (appears to be 150).
   * Pro: $89 per month, or $69 per month billed $828 yearly; 1,000 credits per month, unlimited channels, MCP and API.
   * Ultra: about $417 per month billed $4,999 yearly, with coaching and community.
   * Credits per use: thumbnail 4, Optimize run 18, edited video up to 30 min 50, title or idea run 8. Research tools use no credits.
5. Reviews:
   * Praise: thumbnail generator and outlier research, some say better than vidIQ for those jobs [5].
   * Complaints: a 2024 Reddit thread says cancelling was hard and credits ran out fast (20 credits for about two thumbnails) [6]; a review site notes one shared credit pool across thumbnails, titles and ideas [4].
6. Evidence for scores: none for generated content; the outlier score is a past performance ratio. No published accuracy found.
7. Hindi and Hinglish: the About page says generation works in each language using regional outlier data [2]. A French channel testimonial exists [1]. Hindi specifically: not found. Hinglish: not found.
8. Patents or proprietary: none found. Proprietary asset is the outlier index.

References:
* [1] https://1of10.com/
* [2] https://1of10.com/about
* [3] https://1of10.com/blog/1of10-review/
* [4] https://pikzels.com/blog/1of10-reviews
* [5] https://www.trustpilot.com/review/1of10.com
* [6] https://www.reddit.com/r/ColinAndSamir/comments/1ay0ia2/heads_up_1of10com_is_a_waste_of_time_and_money/
* [7] https://1of10.com/video-editor

---

## 5. Sandcastles

1. Status: exists, checked today. Third party reviews note the free trial was dropped; new accounts can start on a $5 Starter with 10 credits [2][3].
2. Target user: short form creators and agencies on Instagram Reels, TikTok and YouTube Shorts; claims 100k+ users [1].
3. Core AI features:
   * Outlier database across three platforms, measured against each creator's own baseline [1][3].
   * Video analysis with transcript and breakdown of hook, story structure, format and style [3]. (inferred) Speech to text plus an LLM reading transcript and frames to label hook type.
   * Hook generation from templates lifted from outlier videos, and full script writing [1].
   * Personal analytics for connected channels and strategy audits; MCP connector (Pro and up), API on Titan [1].
4. Pricing (USD) [1]:
   * Pro: $49 monthly or $39 per month billed yearly, 100 credits.
   * Visionary: $99 or $79, 250 credits.
   * Titan: $499 or $399, 1,500 credits and API.
   * No free plan; credits expire monthly; no refunds on paid plans [1][2].
5. Reviews: no Trustpilot, G2 or Product Hunt page found; third parties say the homepage 4.92 rating and user count are unsourced [2]. Comments cited by reviewers: credits run out quickly, no refunds, and doubt that Claude or ChatGPT could do the same cheaper [2][3][4].
6. Evidence for scores: no accuracy, validation or uncertainty. The "why it went viral" analysis is an LLM explanation of past videos, not a forecast.
7. Hindi and Hinglish: not found.
8. Patents or proprietary: none found.

References:
* [1] https://sandcastles.ai/
* [2] https://retrend.io/en/guides/sandcastles-review
* [3] https://ecom-tools.de/en/sandcastles-ai/
* [4] https://runwaveai.com/guides/sandcastles-ai-review/
* [5] https://formatfinder.onepeakcreative.com/resources/compare/format-finder-vs-sandcastles-ai
* [6] https://jupitrr.com/best/ai-hook-generators
* [7] https://www.reddit.com/r/favikon/comments/1o8vj1u/has_anyone_here_actually_used_sandcastles_for/

---

## 6. Hook generator apps (Viral Hooks AI and Hookly)

"Most used" cannot be verified because none of these publish usage numbers. These were picked because they rank prominently in current searches for hook generators and one of them gives a score. Other prominent names seen: FrameCompose (free tool that returns five scored hooks), HeyGen (renders presenter hooks, no hook scoring per its own comparison), Jupitrr, WayinVideo [6][5][7].

### 6a. Viral Hooks AI
1. Status: exists, checked today [1].
2. Target user: Shorts, Reels and TikTok creators and ad makers who want ready made 1 to 3 second opener clips [1].
3. Core features: library of free 9:16 hook videos, an AI editor, and a "viral score" that it says predicts viewer retention [1]. (inferred) A model scoring opener frames and audio, or an LLM judge with a rubric; no method published, so retention cannot be what it truly measures.
4. Pricing: not found in the pages read. Hook clips advertised as free to use.
5. Reviews: not found.
6. Evidence: no methodology or accuracy found for the viral score.
7. Hindi and Hinglish: not found.
8. Patents or proprietary: not found.

### 6b. Hookly
1. Status: site exists [2]. The App Store URL found in search returned 404 when scraped today [3], so the iOS listing may have moved or been withdrawn; verify before relying on it.
2. Target user: creators who want hooks, a short form script and a caption in about ten seconds; the site also sells trend research and a content calendar [2].
3. Core features: LLM hook and script generation, viral trend discovery, on brand scripts [2]. (inferred) Prompt templates over a trend feed.
4. Pricing: "start free, no credit card" per the site snippet [2]; paid prices not found.
5. Reviews: not found.
6. Evidence: none found.
7. Hindi and Hinglish: not found.
8. Patents or proprietary: not found.

References:
* [1] https://viralhooks.ai/
* [2] https://hookly-app.com/
* [3] https://apps.apple.com/us/app/hookly-ai-hook-generator/id6757116618 (404 on 2026-12-09)
* [4] https://jupitrr.com/best/ai-hook-generators
* [5] https://www.framecompose.com/tools/hook-generator
* [6] https://www.heygen.com/blog/best-ai-hook-generators-video-ads
* [7] https://wayin.ai/tools/ai-hook-generator/

---

## 7. OpusClip (added: most prominent virality score product)

1. Status: exists, checked today [1][2].
2. Target user: podcasters, interview and talking head creators repurposing long videos into short clips; claims 10M+ creators [1][3].
3. Core AI features:
   * Virality Score 0 to 99 per clip, built from Hook, Value (flow) and Trend, with extra checks like relevance to a user prompt in ClipAnything; clips are sorted by this score by default [1]. (inferred) LLM judge over transcript plus frame cues using a rubric; the three named factors look like prompt dimensions, not a trained retention model.
   * Auto clipping, reframing, captions, brand templates, API [1][4].
4. Pricing (third party, USD) [3]: Free 60 credits per month with watermark; Starter $15 per month monthly only, 150 credits; Pro $29 per month or $174 per year, 300 credits. Confirm on the official page.
5. Reviews: reviewers cite hands off speed for English talking head content; common complaints are the "blind" virality score that favours punchy standalone lines and loses context, and missing Hindi captions [3][5].
6. Evidence for scores: no accuracy, validation or uncertainty found. The help page describes inputs only [1]. The number is a single 0 to 99 value with no interval.
7. Hindi and Hinglish: conflicting. The help article says OpusClip does not support Hindi at this time (page modified 2026-11-12) [2]. An Opus blog from May 2026 lists Hindi among 30+ API caption languages [4]. Third parties list 25 languages without Hindi [3]. A competitor, Sqwart, markets Hinglish captions and says Opus lacks it [6]. Hinglish on Opus: not found.
8. Patents or proprietary: not found.

References:
* [1] https://help.opus.pro/docs/article/virality-score
* [2] https://help.opus.pro/docs/article/does-opusclip-support-hindi
* [3] https://loopdesk.ai/blog/is-opus-clip-worth-it
* [4] https://www.opus.pro/blog/multi-language-captions-api
* [5] https://www.castmagic.io/es/software-reviews/opus-clip
* [6] https://sqwart.com/opus-clip-alternative

---

## 8. Dragonfly AI

1. Status: exists, checked today. Raised $18.05M over 9 rounds per CB Insights [5]. SOC 2 accredited per its site. Public /pricing returns 404; sales is demo based [8].
2. Target user: brands, retailers, agencies and packaging and shelf teams, also ecommerce, social ads, out of home and video [1][2].
3. Core AI features:
   * Attention prediction for images, video and motion assets, plus Attention, Memory and Emotion scores [1][2]. 
   * Training data: the company says its attention model is a "biological algorithm" simulating early visual cortex processing (colour, texture, orientation, scale) and does not use traditional machine learning or eye tracking training data for attention; it came out of Queen Mary University of London research [1][2][7]. Memory and emotion use "validated AI training" per the FAQ [2].
   * (inferred) A bottom up saliency model in the Itti Koch family with hand built feature channels, because it is described as rule based biology with no learning on gaze data. A competitor calls it a rule based system [6] (competitor source, treat with care).
4. Pricing: not found, demo only [8].
5. Reviews: not found. A G2 search returned only an unrelated product named DragonflyDB.
6. Evidence for scores:
   * Claim: attention prediction "89%" of the accuracy of professional eye tracking, equal to a 39 person study; 91 percent relative accuracy against a 40 person panel; emotion 83 percent against human testing; benchmarked on MIT300 and CAT2000 [1][2][3].
   * What it measures: agreement between predicted and real fixation maps, expressed relative to the ceiling set by how well human participants agree with each other. It is about where eyes land in static or video frames, not about retention, shares or sales. Uncertainty intervals: not shown. Peer reviewed papers are mentioned in the FAQ without listing them [2].
7. Hindi and Hinglish: the vendor says predictions are universal across cultures [1]; no language specific test found. Hindi text reading behaviour: not found.
8. Patents: the algorithm is described as patented by Queen Mary University of London and exclusively licensed, with patent backing in the EU, US and UK [2][1]. The patent number was not found despite targeted searches; follow up through Google Patents and the UK IPO with assignee "Queen Mary University of London". Design around: Hook Lab should use a learned model on real outcome labels and avoid claiming a hand built cortex style saliency pipeline.

References:
* [1] https://dragonflyai.co/our-science
* [2] https://dragonflyai.co/faqs
* [3] https://dragonflyai.co/resources/blog/ai-powered-creative-testing-vs-traditional-eye-tracking
* [4] https://dragonflyai.co/
* [5] https://www.cbinsights.com/company/dragonfly-ai
* [6] https://brainsuite.ai/en/resources/is-your-creative-analysis-tool-actually-reading-your-ads-an-investigation-into-what-your-attention-prediction-software-isnt-telling-you/
* [7] https://www.qmul.ac.uk/research/faculties-and-research-centres/science-and-engineering/impact/commercialising-your-research-/why-commercialise/dragonfly-ai/
* [8] https://dragonflyai.co/pricing (404 on 2026-12-09)

---

## 9. Neurons (Neurons Predict, now sold as Neurons AI)

1. Status: exists, checked today. Product name drifted from "Predict" to "Neurons AI". Neurons absorbed competitor VisualEyes, which now redirects into Neurons pages [3][4]. The /predict URL now serves the Neurons AI page [1].
2. Target user: enterprise brands and agencies (Publicis, Omnicom, Havas, Nestle logos shown) testing ads and creative before launch [1].
3. Core AI features:
   * Attention heatmaps, Focus score, areas of interest, percent seen; Emotional Engagement, Cognitive Demand, Ad and Brand Memory; a Neurons Impact Score; recommendations and media iteration tied to CTR and CPC; campaign analytics connecting cognitive metrics to reach and conversions [1].
   * Start and End metrics for temporal impact on video [2].
   * Training data stated: eye tracking recordings from over 20,000 participants across ads, TV, print, retail and apps; almost 200 models trained and compared on a held out split [2]. The marketing page also cites a database of 300,000+ people and 100B+ brain response data points and mentions brain scanning, eye tracking and implicit methods [1]. EEG for the prediction models specifically: not stated.
4. Pricing: packages named Starter, Pro and Scale with unlimited analysis, but prices were not shown on the page read [5]. Capterra and Software Advice list a placeholder "from 1 euro" that is not a real price [6]. Treat as sales led enterprise pricing.
5. Reviews: a G2 page exists [7] but its content was not retrieved; praise and complaints: not found.
6. Evidence for scores:
   * Claim: "over 95% accuracy", heatmap statistically equivalent to an eye tracking study with 100 to 150 people viewing for 5 seconds [2]; "+95% predictive precision" on the marketing page [1]; VisualEyes page claims 93 percent [3].
   * What it measures: similarity of predicted heatmaps to real fixation heatmaps on held out images from its own database. A tech paper PDF is linked on Drive but was not read. Uplift claims (40 percent CTR, 25 percent CPC) are labelled as internal studies [1]. Uncertainty shown: not found.
7. Hindi and Hinglish: not found.
8. Patents: not found.

References:
* [1] https://www.neuronsinc.com/neurons-ai (reached via https://www.neuronsinc.com/predict)
* [2] https://knowledge.neuronsinc.com/how-neurons-attention-prediction
* [3] https://www.neuronsinc.com/visualeyes-predict
* [4] https://techfundingnews.com/customer-behaviour-predicting-ai-used-by-facebook-and-tiktok-neurons-acquires-its-competitors/
* [5] https://www.neuronsinc.com/pricing
* [6] https://www.capterra.com/p/233868/Predict/
* [7] https://www.g2.com/products/neurons/reviews

---

## 10. Attention Insight

1. Status: exists, checked today. Technology page updated 2026-11-17 [1].
2. Target user: designers, UX researchers, marketers, agencies; web, ads, packaging; video for higher tiers [1][2].
3. Core AI features and training data:
   * Predicted attention heatmaps, areas of interest, clarity score, AI recommendations, video testing [2][6].
   * Model: a convolutional neural network trained against real eye tracking heatmaps, on about 5.5 million fixations and 550 million gaze points from lab studies run through an NMSBA member neuromarketing lab; viewing time 4 seconds; participants from the USA and Europe, ages 7 to 60+, mostly 21 to 30; image sets open source and proprietary [1].
4. Pricing (USD, monthly billing, from the billing page; the page also shows other currencies) [2]:
   * Basic: $31 per month, 40 credits, watermark.
   * Pro: $129 per month, 200 credits, 2 seats, API, quick video testing about 3 minutes.
   * Hero: $324 per month, fair use unlimited credits, 30 minutes of video testing, expert feedback.
   * Enterprise: custom. Yearly billing is 20 percent cheaper. 14 day free trial with no card [2].
5. Reviews: G2 4.8 from 31 reviews, Capterra 23 reviews, Trustpilot 4 stars from 18 [3][4][5]. Praise: heatmaps and clarity score, ease of use. Complaint seen: watermark on entry plan reports confuses clients [4].
6. Evidence for scores:
   * Claim: heatmaps match real eye tracking with "92.5% accuracy for general images", up to 96 percent for designs; the FAQ says predictions are 94 to 96 percent accurate [1]. Evaluated by submitting model output on 300 test images to the MIT and Tuebingen saliency benchmark [1].
   * What it measures: overlap between predicted and real fixation heatmaps for the first 3 to 5 seconds. The vendor states it cannot replace usability testing, does not capture comprehension or action, does not split by demographic, and is tuned to left to right layouts, so right to left and culturally different layouts need extra validation [1]. The exact benchmark metric behind "accuracy" is not named. Uncertainty intervals: not found.
7. Hindi and Hinglish: the model is image based, so no language feature; the vendor warns about non Western reading direction [1]. Devanagari specific results: not found.
8. Patents: not found.

References:
* [1] https://attentioninsight.com/technology/
* [2] https://attentioninsight.com/billing-plans/
* [3] https://www.g2.com/products/attention-insight/reviews
* [4] https://www.capterra.com/p/184334/Attention-Insight/reviews/
* [5] https://www.trustpilot.com/review/www.attentioninsight.com
* [6] https://attentioninsight.com/attention-insight-vs-hippoc-ai/

---

## 11. Hippoc AI (added: attention tool that publishes an accuracy figure)

1. Status: exists per a 2025 competitor comparison; its own site was not scraped, so current status is unverified today [1].
2. Target user: advertisers and creatives optimising ad visuals, with a Canva style workflow [1][2].
3. Core features: attention and memory prediction with impact maps for ad visuals, goal based analysis [1]. (inferred) Learned saliency plus a memory regressor, consistent with a "neuro AI" pitch, but not documented.
4. Pricing (from the competitor's article, 2025, so may be stale): freemium with 20 ads per month, Pro analysing 40 ads for $25 [1].
5. Reviews: little third party review presence per the same source [1].
6. Evidence: claims 94 percent for instant attention and 96 percent for memory recall; the comparison says there is no third party validation [1].
7. Hindi and Hinglish: not found.
8. Patents: not found.
Lead only, not verified: a social post says Meta open sourced a model that predicts brain responses to media; no source read. Worth a direct check since it could change the cost of attention prediction.

References:
* [1] https://attentioninsight.com/attention-insight-vs-hippoc-ai/ (competitor authored)
* [2] https://digital.hec.ca/en/blog/hippoc-ad-visuals-campaign-ai-solution/

---

## Feature matrix rows

Columns: vidIQ | TubeBuddy | Spotter Studio (closed) | 1of10 | Sandcastles | Viral Hooks AI | Hookly | OpusClip | Dragonfly AI | Neurons | Attention Insight | Hippoc AI. Reference numbers point to the product's own list.

| Feature | vidIQ | TubeBuddy | Spotter Studio | 1of10 | Sandcastles | Viral Hooks AI | Hookly | OpusClip | Dragonfly AI | Neurons | Attention Insight | Hippoc AI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F01 virality or hook score on uploaded video | no [1] | partial [3] | no [1] | no [1] | no [1] | yes [1] | no [2] | yes [1] | partial [1] | partial [1] | partial [1] | partial [1] |
| F02 published accuracy or validation | no [1] | no [3] | no [1] | no [1] | no [1] | no [1] | no [2] | no [1] | yes [2] | yes [2] | yes [1] | partial [1] |
| F03 uncertainty or confidence shown | ? [1] | partial [4] | ? [1] | ? [1] | ? [1] | ? [1] | ? [2] | no [1] | ? [2] | ? [2] | ? [1] | ? [1] |
| F04 second by second retention or drop off | ? [4] | partial [1] | no [1] | no [1] | no [1] | partial [1] | no [2] | no [1] | partial [1] | partial [2] | partial [1] | no [1] |
| F05 predicted visual attention heatmap | no [1] | partial [2] | no [1] | no [1] | no [1] | no [1] | no [2] | no [1] | yes [1] | yes [1] | yes [1] | partial [1] |
| F06 long to short auto clipping | yes [2] | partial [2] | no [1] | no [1] | no [1] | no [1] | no [2] | yes [3] | no [1] | no [1] | no [1] | no [1] |
| F07 animated or auto captions | yes [2] | ? [2] | no [1] | ? [1] | no [1] | ? [1] | no [2] | yes [3] | no [1] | no [1] | no [1] | no [1] |
| F08 Hindi (Devanagari) captions or transcription | yes [3] | ? [2] | no [1] | ? [2] | ? [1] | ? [1] | ? [2] | partial [2] | no [1] | no [1] | no [1] | no [1] |
| F09 Hinglish (Roman code mixed) support | ? [3] | ? [2] | no [1] | ? [2] | ? [1] | ? [1] | ? [2] | no [2] | ? [1] | ? [1] | ? [1] | ? [1] |
| F10 hook or script generation or rewriting with an LLM | yes [5] | partial [2] | no [1] | partial [1] | yes [1] | partial [1] | yes [2] | no [1] | no [1] | no [1] | no [1] | no [1] |
| F11 personalised to creator's voice or style | partial [5] | no [2] | no [1] | partial [1] | partial [1] | no [1] | partial [2] | no [1] | no [1] | no [1] | no [1] | no [1] |
| F12 automated edits (zoom, cuts, silence, B roll) | partial [2] | no [2] | no [1] | yes [7] | no [1] | partial [1] | no [2] | partial [3] | no [1] | no [1] | no [1] | no [1] |
| F13 edits verified by re scoring before recommending | no [2] | no [2] | no [1] | no [7] | no [1] | no [1] | no [2] | no [1] | no [1] | no [1] | no [1] | no [1] |
| F14 thumbnail or cover generation or scoring | yes [1] | yes [2] | yes [1] | yes [1] | no [1] | no [1] | no [2] | no [1] | no [1] | no [1] | no [1] | no [1] |
| F15 title generation, scoring or A/B testing | partial [9] | yes [4] | yes [1] | yes [1] | no [1] | no [1] | no [2] | no [1] | no [1] | no [1] | no [1] | no [1] |
| F16 links predictions to real post publish analytics | partial [4] | partial [4] | no [1] | partial [1] | partial [1] | no [1] | no [2] | no [1] | ? [2] | partial [1] | no [1] | no [1] |
| F17 library of reference or outlier examples | yes [1] | no [3] | no [1] | yes [1] | yes [1] | yes [1] | partial [2] | no [1] | no [1] | no [1] | no [1] | no [1] |
| F18 trend or competitor research | yes [1] | yes [1] | no [1] | yes [1] | yes [1] | no [1] | yes [2] | no [1] | no [1] | no [1] | no [1] | no [1] |
| F19 public API, MCP server or integrations | yes [1] | ? [1] | no [1] | yes [1] | yes [1] | ? [1] | ? [2] | yes [4] | ? [2] | ? [1] | yes [2] | ? [1] |
| F20 free tier available | yes [1] | yes [2] | no [1] | yes [1] | no [1] | yes [1] | yes [2] | yes [3] | no [8] | no [5] | partial [2] | yes [1] |

Notes on matrix cells:
* F01 for Dragonfly, Neurons, Attention Insight and Hippoc is partial because they score a creative's attention or impact, not virality or retention.
* F02 yes for Dragonfly, Neurons and Attention Insight refers to accuracy against eye tracking heatmaps, not accuracy against audience retention or sales. Hippoc's figure has no third party validation.
* F15 for vidIQ rests on the tool list of its connected MCP server in this session, not a public page.
* F19 for Attention Insight refers to the API on Pro and Hero; OpusClip API is from Opus's own blog.

---

## Ideas worth reimplementing

1. Outlier detection against the creator's own baseline.
   * User gets: examples of posts that beat that account's usual views, so patterns are found without raw view bias.
   * Done by: vidIQ (Outlier Score) [vidIQ 1], 1of10 [1of10 1][3], Sandcastles [Sandcastles 1][3].
   * Hook Lab, better: use outliers as labelled training and evaluation data, show hook features of outliers next to the user's draft, and keep it to Indian niches and Hinglish content that these tools barely cover.
2. Hook type breakdown of reference videos (hook, structure, format, style).
   * User gets: a readable reason a reference clip worked.
   * Done by: Sandcastles [Sandcastles 3].
   * Hook Lab, better: tie each breakdown to timestamped evidence in the first 5 seconds and report how often that hook type kept viewers in the measured data, instead of a story told by an LLM after the fact.
3. A single score with a sorted list of clips.
   * User gets: a ranked list so they know which clip to post first.
   * Done by: OpusClip Virality Score [OpusClip 1], Viral Hooks AI [Viral Hooks 1].
   * Hook Lab, better: show the predicted share who keep watching past 5 seconds with an uncertainty interval, and publish held out calibration (predicted versus actual) so the number can be trusted or rejected.
4. Predicted attention heatmaps on a frame.
   * User gets: where eyes go first in a frame.
   * Done by: Dragonfly [Dragonfly 1], Neurons [Neurons 1], Attention Insight [Attention Insight 1], TubeBuddy thumbnails [TubeBuddy 2].
   * Hook Lab, better: use as one feature inside the retention model for the first 5 seconds and say plainly that attention is not retention; vendors themselves say high attention does not guarantee action [Attention Insight 1].
5. Honest scope statements.
   * User gets: clear limits (first 3 to 5 seconds, left to right layouts, no demographic split).
   * Done by: Attention Insight FAQ [Attention Insight 1].
   * Hook Lab, better: put limits in the product beside each score, including language and region coverage of the training labels.
6. Post publish A/B testing with a stated significance rule.
   * User gets: a real test of title or thumbnail variants.
   * Done by: TubeBuddy at 95 percent significance [TubeBuddy 4].
   * Hook Lab, better: after the creator posts, compare actual 5 second retention with the earlier prediction and feed the miss back into calibration, which none of these tools show.
7. MCP and API access to growth data.
   * User gets: use the tool from Claude or ChatGPT.
   * Done by: vidIQ [vidIQ 1], 1of10 [1of10 1], Sandcastles [Sandcastles 1], OpusClip API [OpusClip 4].
   * Hook Lab, better: expose predict, explain and rewrite as MCP tools so agencies can batch test hooks.
8. Hindi and Hinglish first hook rewriting.
   * User gets: rewrites that keep the creator's code mixing.
   * Done by: nobody found. vidIQ has Hindi clipping captions [vidIQ 3]; OpusClip lacks Hindi per its help page [OpusClip 2]; a small competitor claims Hinglish captions [OpusClip 6].
   * Hook Lab, better: evaluate rewrites on Hinglish test sets and show before and after predicted retention with intervals.
9. Credit transparency.
   * User gets: knowing cost per action up front.
   * Done by: vidIQ lists cost per action [vidIQ 1]; 1of10 lists credits per use [1of10 1].
   * Hook Lab, better: avoid the credit exhaustion and refund complaints that dominate vidIQ, 1of10 and Sandcastles reviews [vidIQ 6][1of10 6][Sandcastles 2].

---

## Gap evidence

(a) Virality scores with no published accuracy: confirmed.
* OpusClip documents its inputs (Hook, Value, Trend) and gives no accuracy or validation [OpusClip 1]. Viral Hooks AI claims a viral score for retention with no method found [Viral Hooks 1]. TubeBuddy's Thumbnail Analyzer score has no published accuracy found [TubeBuddy 3]. vidIQ, 1of10 and Sandcastles publish none either [vidIQ 1][1of10 1][Sandcastles 1].
* Counter evidence: the attention tools do publish numbers (Dragonfly 89 percent, Neurons over 95 percent, Attention Insight 92.5 to 96 percent) [Dragonfly 2][Neurons 2][Attention Insight 1], but those measure agreement with eye tracking heatmaps, not retention, shares or outcomes. So "no accuracy against real outcomes" holds across the whole slice.

(b) No uncertainty shown: confirmed as far as public materials go.
* OpusClip returns one number from 0 to 99 [OpusClip 1]. No uncertainty interval was found for any product. The only confidence style element is TubeBuddy's 95 percent significance rule for live A/B tests [TubeBuddy 4], which is a test on real data, not a prediction interval. Attention vendors disclose scope limits in prose but give no intervals [Attention Insight 1].

(c) No verification of suggested edits: confirmed.
* Edit tools (1of10 AI Video Editor, OpusClip, vidIQ Clipping) cut, caption and grade, with no step that re scores the result before recommending it [1of10 7][OpusClip 3][vidIQ 2]. 1of10 Optimize proposes new packages for old videos without describing a score check [1of10 3]. Absence is based on public pages only.

(d) Weak Hindi and Hinglish support: mostly confirmed, with one exception.
* vidIQ Clipping offers Hindi [vidIQ 3], so Devanagari captions exist in at least one major tool. OpusClip's help page says Hindi is unsupported, though its own API blog and third parties conflict [OpusClip 2][OpusClip 4][OpusClip 3]. Hinglish (Roman code mixed) support was not found in any tool in this slice; only a small competitor claims it [OpusClip 6]. 1of10 claims per language generation but Hindi is not confirmed [1of10 2]. Attention tools warn that results are tuned to left to right Western layouts [Attention Insight 1].

(e) No link between predictions and real outcomes: partly confirmed.
* The attention tools validate against eye tracking, not post results. Neurons says it links attention metrics to CTR and conversions in campaign analytics, with uplift claims from internal studies [Neurons 1]. TubeBuddy A/B tests measure real impressions and clicks but test variants rather than checking a prior prediction [TubeBuddy 4]. vidIQ, 1of10 and Sandcastles connect to the creator's channel analytics for advice [vidIQ 4][1of10 1][Sandcastles 1], yet none was seen reporting predicted versus actual. A published predicted versus actual loop for short video hooks was not found.

Closest to Hook Lab's core idea: OpusClip (a score per clip plus clipping and captions) and Viral Hooks AI (a claimed retention score for hooks) come nearest on the user facing surface, but neither shows accuracy, an interval, or edit verification. Neurons and Dragonfly come nearest on rigour of validation, but only for visual attention on ads.
