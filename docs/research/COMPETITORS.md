# Competitor research (Milestone 1)

Compiled on 2026-12-09 from the four raw research notes in `docs/research/raw/`. Hook Lab itself is not built yet beyond a scaffold: every Hook Lab statement in this file is planned work, with the milestone it is planned for. Hook Lab numbers do not exist yet and are never estimated here.

How to read the links: each bracketed label such as [opus2] is a Markdown link to the source URL, defined in the "Sources" block at the end of this file. Labels follow the numbering of the raw notes (for example [opus2] is reference 2 in the Opus Clip section of `raw/clipping_captions.md`).

## 1. Scope and method

* **Date.** All pages were read on 2026-12-09. Several pricing pages were served from a cache dated 2026-12-08, so prices are "as seen today".
* **Categories covered (7).** Clipping and virality scoring; captions and editing; YouTube growth; hook and script tools; attention prediction; ad creative analytics; India specific. Section 8 adds the platforms' own hook metrics, and section 6 uses the public short video engagement benchmark (SnapUGC and the VQualA 2025 challenge) as context.
* **Products.** 36 products or product groups, including additions found during research: Quso.ai, Higgsfield Virality Predictor, Retensis, Viral Hooks AI, Hookly, Hippoc AI, AdCreative.ai, Vidmob, Pencil, invideo AI, Vadoo AI, Gan.ai, Sarvam AI, Instagram Edits and a group of small Hinglish caption tools.
* **Kinds of sources.** Official pricing, help, technology and API pages first; then review sites (Trustpilot, G2, Capterra); Reddit threads; press (TechCrunch, Tubefilter, Business Wire, Bloomberg, Economic Times); rival comparison pages (treated as marketing, not evidence); official developer documentation (YouTube Analytics API, Instagram Graph API, Sarvam docs); and papers on arXiv.
* **Method.** Four research passes with Firecrawl search and scrape, each capped at roughly 40 to 50 tool calls, wrote the raw notes with a URL per claim. This file consolidates them. No new web research was done for this file, so anything missing from the raw notes is written as "not found".
* **Labels.** "(inferred)" marks a technical guess. "Not found" means searched and not found, which is not proof of absence. "Claim" means the vendor said it. Matrix cells are `yes`, `partial`, `no` or `?` (not verified).

### Caveats (what could not be verified)

* **Prices not found or not confirmed.** TubeBuddy's official numbers were not readable and third party figures conflict [tb1] [tb8] [tb9] [tb10]. Dragonfly AI's pricing page returned 404 and sales is demo based [df8]. Neurons shows packages without prices [neur5]. Vidmob and Pencil are custom quotes [vm3] [pe2]. Motion (Runneth) paid tiers are "talk to us" [mo1]. Not found at all: Gan.ai, Higgsfield, Retensis, Viral Hooks AI and Hookly paid tiers, and INR prices for every foreign tool.
* **Reviews not readable or not reached.** Captions, Descript, VEED, Klap, 2short.ai, Munch, Quso, Viral Hooks AI, Hookly, Retensis, Vidmob, Gan.ai, Vadoo and Sarvam. Dragonfly's G2 search returned an unrelated product. The Neurons G2 page exists but its content was not retrieved [neur7]. invideo has a single blog review [iv3]. Spotter Studio was not reviewed because it closed.
* **Hindi support not verified on the vendor's own site** for Vizard (third party claim [viz2]), Klap, Captions and CapCut. Opus Clip's own pages contradict each other on Hindi [opushindi] [opusapi].
* **Snippet level only.** Retensis [ret1]. Hippoc AI's own site was not scraped; its data comes from a rival's 2025 article [hp1].
* **Unstable listings.** Hookly's App Store URL returned 404 on 2026-12-09 [hooklyios].
* **Unverified numbers.** Pencil's accuracy figures appear only on third party pages [pe3] [pe4]. Vidmob's whitepaper is gated and its press release does not define the accuracy metric or a baseline [vm1] [vm2]. AdCreative.ai does not publish the test behind its accuracy claim [ac3].
* **Patents.** Dragonfly's patent number was not found [df2]. A Justia hit related to video editing (US 2026/0278904) has an unconfirmed assignee and no URL was recorded, so it is not used.
* **Sarvam output script.** Sarvam documents a `translit` mode for Roman script and a `codemix` mode [sasaaras]; neither was tested.
* **Platform metrics.** Official YouTube Shorts and Instagram consumer help pages for the exact metrics were not fetched. YouTube's "Viewed vs swiped away" was not found in the Analytics API docs, and the docs do not say whether the retention report works for Shorts [ytchannel].
* **Not researched.** Pepper Content, Superads, CreativeX and Marpipe. Hook scoring tools that surfaced but were not examined: [Reelyze][reelyze], [Inflowave][inflowave], [Promy][promy], [Captain Hook][captainhook]. A lead that Meta open sourced a model predicting brain responses to media was not verified.
* **Review quality.** Some G2 reviews are marked incentivised [vidiq8]; Sandcastles' homepage rating is called unsourced by third parties [sand2]; rival comparison pages are marketing.

## 2. Market map

Columns: status today, target user, core AI features, entry price (lowest paid tier or free tier), the evidence behind any score, and Hindi or Hinglish support.

### 2.1 Clipping and virality scoring

| Product | Status today | Target user | Core AI features | Entry price | Evidence behind its score | Hindi or Hinglish |
|---|---|---|---|---|---|---|
| Opus Clip | Exists; pricing headline promotes OpusClip 4.0 [opus1] | Podcasters, YouTubers and marketers repurposing long video [opus1] | Prompt based clipping (ClipAnything), Virality Score 0 to 99 from hook, flow, value and trend, captions, reframing, AI B roll [opus1] [opus2] | Free $0 (watermarked, no virality score); Starter $15 a month [opus1] | Inputs described, no accuracy or uncertainty [opus2]; engineering blog checks an LLM judge against human raters, not outcomes [opus3]; one test discarded about 40 percent of clips and found rankings did not match performance [opus6] | Hindi contradictory: help page says unsupported [opushindi], API blog lists it [opusapi]; Hinglish not found, a rival says it is missing [opussqwart] |
| Vizard | Exists; new Vizard Agent with model tiers [viz1] | Creators, podcasters, teams [viz1] | Clipping with a virality score and an auto post minimum score [viz3], text editing, subtitles, API and MCP style connections [viz5] | Free $0 with 60 credits a month; Creator $29 a month or $14.50 billed yearly [viz1] | Nothing published; a third party calls it a sorting aid, not a forecast [viz3] | Hindi among about 40 languages per a third party, unverified on Vizard's site [viz2]; Hinglish not found |
| Klap | Exists; prices updated December 7, 2026 [klap1] | Creators and brands with long videos up to 3 hours [klap1] | Clipping with an explained 0 to 100 score (hooks, payoffs, emotional peaks) [klap2], reframing, captions, scheduling, API [klap1] | One video free trial without download; Basic $29 a month or $14.50 billed yearly [klap1] | Explanation offered, no accuracy or validation published [klap2] | 99+ languages claimed [klap1]; Hindi not confirmed; Hinglish not found |
| Munch (now Munch Studio) | Pivoted: pricing redirects to Munch Studio, a done for you content service [munch1] | Businesses and agencies with 1 to 15 brands [munch1] | Learns from brand materials, weekly scripts, generated videos, repurposing minutes [munch1] | 7 day trial; Essential $38 a month billed yearly or $68 monthly [munch1] | No score on current pages [munch1]; a rival rates the old score "Basic" [munch2] | Not found |
| 2short.ai | Exists; Google Drive import added [twoshort1] | YouTubers repurposing spoken long videos [twoshort1] | Moment finding from the video's caption track, face tracking, animated subtitles; no score [twoshort1] | Starter free; Lite $9.90 a month [twoshort1] | No score | 26 languages, Hindi not among them; no Hinglish [twoshort1] |
| Quso.ai (formerly Vidyo.ai) | Rebranded [quso2] | Creators and social teams; claims 4 million creators [quso2] | Clipping, a standalone AI Virality Score with suggested tweaks, captions, scheduler, MCP [quso2] | 150 credits for $14 a month [quso1]; Capterra lists a free plan [quso3] | No accuracy for the score; its 508,000 post study measures reach, not the score [quso2] | Not found |
| Higgsfield Virality Predictor | Exists, beta, launched around May 2026 per a third party [higgs2] | Creators and brands testing a clip, hook or ad before posting [higgs1] | Clip up to 15 seconds in; viral potential score out of 100, hook score, peak hook timestamp, hold rate, "brain region" heatmap out [higgs1] | Not found | None published: no accuracy, method or training data [higgs2]; single values with no uncertainty [higgs1]; sceptical commentary [higgs3] | Not found |
| Retensis | Exists per a search snippet only [ret1] | Not found | Scores, retention curves, predicted drop off timestamps and fixes, per the snippet [ret1] | Not found | Not found | Not found |

### 2.2 Captions and editing

| Product | Status today | Target user | Core AI features | Entry price | Evidence behind its score | Hindi or Hinglish |
|---|---|---|---|---|---|---|
| Submagic | Exists; grew into a credit based studio with Magic Clips, the Iris chat editor, B roll and an API [sub1] [sub4] | Short form creators; Business plan for teams and agencies [sub1] | Animated captions in about 118 languages [sub3]; hook detection and a virality score per a third party [sub4]; silence and bad take removal, eye contact fix, custom dictionary [sub1] [sub2] | Free trial of 3 videos; Starter $12 a month billed yearly [sub1] | "99 percent" caption accuracy is a homepage claim without method [sub3b]; no virality score validation found [sub4] | Hindi captions in Devanagari; states it has no Hinglish option and does not transliterate to Roman [sub2] |
| Captions (company now Mirage) | Company renamed Mirage in September 2025; app still runs as Captions [capt2] [capt3] | Creators making talking head, AI actor and ad style videos on mobile [capt1] | 100+ caption templates, AI Edit, Clips, chat editor, AI actors and twins, translate and lipdub; no score [capt1] | Free (1 template, no AI credits); Max $29.99 a month on iOS [capt1] | No score | Captions in 100+ languages [capt1]; Hindi and Hinglish not found |
| CapCut | Exists; pricing foregrounds Seedance models and 1,200 monthly AI credits on Pro [cc1] | Mass market and creator editing, Team seats [cc1] [cc2] | Auto captions, text to speech, templates, generative video credits [cc1] [cc2] | Free plan [cc3]; Pro $19.99 a month per a third party [cc2] | No score | Hindi not confirmed; an Indian user says caption apps output Devanagari and asks for Roman Hinglish [cc5] |
| Descript | Exists; positions Underlord as an AI editing partner [desc1] | Podcasters, video creators, teams, enterprise [desc1] | Transcript based editing, Underlord, Studio Sound, filler word removal, Create Clips, voice clones, dubbing [desc1] | Free $0 with 60 media minutes a month; Hobbyist $16 a month billed annually [desc1] | No score | Transcription in 25 languages including Hindi; Hinglish not found [desc1] |
| VEED | Exists; pricing emphasises an AI editing agent [veed1] | Marketers, creators, enterprises [veed1] | Subtitles in 125+ languages, clips from long videos, one click fixes, AI talking video, voice clone [veed1] [veed3] | Free plan; Creator $12 per user a month billed yearly [veed1] | "Up to 99.9 percent" caption accuracy is a vendor claim without method [veed3]; no score | Dedicated Hindi subtitle tool [veed2]; Hinglish not found |

### 2.3 YouTube growth

| Product | Status today | Target user | Core AI features | Entry price | Evidence behind its score | Hindi or Hinglish |
|---|---|---|---|---|---|---|
| vidIQ | Exists; moved to AI credits, AI Coach, clipping, a script writer and an MCP server on every plan [vidiq1] [vidiq4] | YouTube creators of all sizes; Enterprise for brands and agencies [vidiq1] | AI Coach chat, Outlier Score (views against the channel's norm), clipping, Script Writer, thumbnail generation, MCP [vidiq1] [vidiq2] [vidiq5] | Free $0 with 150 AI credits a month; Boost $16.58 a month billed yearly [vidiq1] | Nothing published; the Outlier Score is a ratio of past views, not a forecast [vidiq1] | Hindi selectable in Clipping [vidiq3]; Hinglish not found |
| TubeBuddy | Exists [tb1] | YouTube creators; Enterprise for brands with three or more channels [tb1] | Title Generator, Thumbnail Analyzer score with heatmaps, Suggested Shorts [tb2] [tb3]; live A/B tests decided at 95 percent significance [tb4] | Official prices not readable [tb1]; third party figures conflict [tb8] [tb9] [tb10]; free Chrome extension [tb2] | No published accuracy for the thumbnail score [tb3]; A/B tests measure live traffic with a stated rule [tb4] | Not found |
| Spotter Studio | Closed to the public in October 2025; the site redirects to spotter.com [spot1] [spot2] | Was: YouTube long form creators [spot1] | Was: channel digest for topics, thumbnail drafts, Title Exploder [spot1] | Not applicable | None found | Not found |
| 1of10 | Exists [oneof1] | YouTube creators publishing weekly, agencies; claims 100,000+ creators [oneof1] | Outlier Finder, generators conditioned on outliers, Optimize for published videos, AI Video Editor, MCP and API on Pro [oneof1] [oneof3] [oneof7] | Free $0 with 60 credits a month; Basic $19 a month or $15 billed yearly [oneof1] | No accuracy published; the outlier score is a past performance ratio [oneof3] | Generates per language from regional outlier data [oneof2]; Hindi and Hinglish not found |

### 2.4 Hook and script tools

| Product | Status today | Target user | Core AI features | Entry price | Evidence behind its score | Hindi or Hinglish |
|---|---|---|---|---|---|---|
| Sandcastles | Exists; free trial dropped, $5 Starter with 10 credits per third parties [sand2] [sand3] | Short form creators and agencies on Reels, TikTok and Shorts; claims 100k+ users [sand1] | Outlier database against each creator's baseline, breakdown of hook and story structure, hook templates, scripts, MCP [sand1] [sand3] | No free plan; Pro $49 a month or $39 billed yearly [sand1] | No accuracy, validation or uncertainty found [sand1]; its "why it went viral" analysis explains past videos [sand3] | Not found |
| Viral Hooks AI | Exists [vh1] | Creators and ad makers wanting ready 1 to 3 second opener clips [vh1] | Free 9:16 hook clip library, AI editor, a "viral score" said to predict retention [vh1] | Hook clips free; paid prices not found [vh1] | No method or accuracy found [vh1] | Not found |
| Hookly | Site exists [hookly]; App Store URL returned 404 on 2026-12-09 [hooklyios] | Creators wanting a hook, script and caption in about ten seconds [hookly] | LLM hook and script generation, trend discovery, content calendar [hookly] | Start free; paid prices not found [hookly] | None found | Not found |

Also prominent in hook generator searches, not examined in depth: FrameCompose returns five scored hooks for free [framecompose]; HeyGen renders presenter hooks and says it does no hook scoring [heygen]; [Jupitrr][jupitrr]; [WayinVideo][wayin]. None publishes usage numbers, so "most used" could not be verified.

### 2.5 Attention prediction

| Product | Status today | Target user | Core AI features | Entry price | Evidence behind its score | Hindi or Hinglish |
|---|---|---|---|---|---|---|
| Dragonfly AI | Exists; raised $18.05M per CB Insights [df5]; pricing page 404, demo led sales [df8] | Brands, retailers, agencies, packaging and shelf teams, social ads [df1] [df2] | Attention prediction for images and video; Attention, Memory and Emotion scores; a "biological algorithm" not trained on eye tracking data [df1] [df2] [df7] | Not found (demo only) [df8] | Claims 89 percent of eye tracking accuracy, 91 percent against a 40 person panel, emotion 83 percent, MIT300 and CAT2000 benchmarks [df1] [df2] [df3]; measures fixation agreement, not retention; no intervals | Says predictions are universal across cultures [df1]; no language test found |
| Neurons (now Neurons AI) | Exists; Predict renamed Neurons AI; absorbed VisualEyes [neur1] [neur3] [neur4] | Enterprise brands and agencies [neur1] | Attention heatmaps, Focus, Emotional Engagement, Cognitive Demand, Memory, an Impact Score, video Start and End metrics [neur1] [neur2] | Starter, Pro and Scale packages without prices [neur5] | Claims over 95 percent accuracy against eye tracking of 100 to 150 people; trained on 20,000+ participants, about 200 models compared on a held out split [neur2]; uplift claims are internal studies [neur1]; no uncertainty found | Not found |
| Attention Insight | Exists; technology page updated 2026-11-17 [atin1] | Designers, UX researchers, marketers, agencies [atin1] [atin2] | CNN heatmaps trained on about 5.5 million fixations, areas of interest, clarity score, video testing on higher tiers [atin1] [atin2] | 14 day free trial; Basic $31 a month [atin2] | 92.5 percent for general images, up to 96 percent for designs, MIT and Tuebingen benchmark on 300 images, and its own stated limits [atin1]; metric not named, no intervals | No language feature; warns it is tuned to left to right layouts [atin1] |
| Hippoc AI | Exists per a 2025 rival comparison; own site not scraped [hp1] | Advertisers and creatives [hp1] [hp2] | Attention and memory prediction with impact maps [hp1] | Freemium with 20 ads a month; Pro $25 for 40 ads (2025 data) [hp1] | Claims 94 percent attention and 96 percent memory; no third party validation [hp1] | Not found |

### 2.6 Ad creative analytics

| Product | Status today | Target user | Core AI features | Entry price | Evidence behind its score | Hindi or Hinglish |
|---|---|---|---|---|---|---|
| Motion (now Runneth) | Exists, repositioned as Runneth, an AI assistant for creative strategy [mo1] | Brand and agency creative strategy teams on Meta and TikTok [mo1] | Agent over connected ad accounts, a 31M+ ad inspiration library, angle and hook generation with a "fit" rank [mo1] | Free Community tier "coming soon"; paid tiers are "talk to us" [mo1] | No prediction offered; "fit" numbers in mockups have no method [mo1]; G2 users say the agent returns wrong data [mo2] | Not found |
| Foreplay | Exists [fp1] | Freelancers, brands and agencies doing paid social [fp1] | Swipe file, discovery over 200M+ ads, Spyder tracking, Lens analytics, brief generation, MCP and API [fp1] | 7 day trial; Basic $59 a month [fp1] | No predictive score; ranks by days running and impressions [fp1] | Not found |
| Meta creative tools (Advantage+ creative, Reels insights) | Exist; video from static assets announced generally available at Advertising Week New York 2026 [me1] [me2] | Advertisers of all sizes [me1] | About 30 automatic enhancements, about 16 of them generative [me3]; image to video [me2]; observed Reels retention and skip rate [pl6] [pl7] | Used inside Ads Manager [me1]; no separate price found | No creative prediction shown; insights carry "estimated" and "in development" labels [pl6]; REI auto enrolment complaint [me4] | A translation enhancement exists, language list not verified [me3] |
| AdCreative.ai | Exists [ac1] | Small businesses and agencies; about 91 percent of G2 reviewers are small businesses per one analysis [ac3] | Bulk creative generation [ac2]; Creative Scoring AI predicting performance and brand recall [ac1] | 7 day trial with 10 credits [ac3]; Starter $39 a month; scoring needs Professional at $249 [ac2] [ac6] | Claims over 90 percent accuracy; the test is not published [ac1] [ac3]; reviewers say scores did not always match live results [ac3] | Not found |
| Vidmob | Exists; launched Vidmob360 in June 2026; raised over $200M [vm1] | Large brands and agencies [vm1] [vm3] | Guideline based Creative Scoring before launch [vm4] [vm5]; predictive scoring of conversion drivers [vm1] | Custom quote [vm3] | Kroger study: 81 percent accuracy predicting ecommerce conversion on 1,934 assets, validated on a later quarter [vm1]; whitepaper gated [vm2]; metric and baseline undefined; no interval | Not found |
| Pencil (The Brandtech Group) | Exists [pe6] | Enterprise brands and agencies [pe2] [pe3] | Ad generation; Media Performance Score 0 to 100, a CTR percentile against the workspace's own Meta ads built from the most similar past ads, with an "Insufficient data" gate [pe1] | Custom pricing [pe2] | Method published [pe1]; accuracy figures only on third party pages [pe3] [pe4]; a review calls it directional, not precise [pe5] | Not found |

### 2.7 India specific

| Product | Status today | Target user | Core AI features | Entry price | Evidence behind its score | Hindi or Hinglish |
|---|---|---|---|---|---|---|
| invideo AI | Exists; sold as an agentic editor ("Agent Two") routing shots to Seedance, Kling and Veo [iv1] [iv2]; Indian origin unconfirmed [iv3] | General creators and marketers [iv2] | Prompt to video agent that routes shots to models [iv2] | Starter $20 list or $10 billed annually [iv1]; INR price not found | No score | Not found |
| Vadoo AI | Exists [va1] | Creators and marketers making Shorts, Reels and TikToks [va3] [va4] | Multi model video and image generation, AI captions, B roll [va1]; caption templates and 50+ subtitle languages [va4]; repurposing and auto posting [va3] | Free start [va1]; Pro $39 a month, sources disagree [va1] [va2] [va3] | No score | 50+ languages claimed [va4]; Hindi and Roman Hinglish not found |
| Gan.ai | Exists; Indian company in Noida, $5.25M seed in May 2023 [ga1] [ga2] | Enterprises doing personalised avatar video [ga1] | Text script to avatar video [ga1] | Not found | No score | Not found |
| Sarvam AI | Exists; Indian, founded 2023; open sourced its 30B and 105B models in March 2026 [sa3] | Developers and enterprises building Indic apps [sa2] | Saaras v4 speech recognition for 22 Indian languages plus English, with translit (Roman) and codemix modes and word timestamps [sasaaras]; Bulbul text to speech [sa1] | Pay as you go INR 0.49 per audio minute; INR 100 free credits for new accounts [saprice] | No creative score; ASR accuracy figures not read | Strongest Indic stack: Hindi ASR and TTS, codemix and translit modes [sa1] [sasaaras], a Hinglish voice demo [sa5]; no creator product built on Sarvam found |
| Hinglish caption tools (videocaptions.ai, ClipCaptions, EditCap, captionlagao and others) | Appear to exist; ClipCaptions launched as a free beta in March 2026 [hc1] [hc2] [hc5] | Indian Reels and Shorts creators and editors [hc2] | Mixed Hindi and English ASR plus caption templates; Roman transliteration claimed [hc1] | Free beta or free tiers [hc2] [hc8] | No score; "96 percent" accuracy is a vendor claim without method [hc6] | The category exists because Roman Hinglish is a gap in big editors [hc4] [hc2] |
| Instagram Edits (Meta) | Exists; Instagram's free video editing app [ed1] [ed2] | Creators [ed1] | Auto captions, multilingual; tutorials show Hindi, English and Hinglish workflows, sometimes with ChatGPT for Roman script [ed1] | Free [ed2] | No score | Hindi works per tutorials [ed1]; native Roman Hinglish output not confirmed |

How Indian creators handle Hinglish today (thin evidence): CapCut or Edits auto captions, then manual spelling fixes, or Edits plus ChatGPT for Roman script [ed1] [hc5]. No dedicated Indian hook tool was found; ChatGPT style prompting is the visible pattern [ed1]. Gnani.ai surfaced but is an enterprise voice company, not a creator tool [ga3].

### 2.8 Review signals (where reviews were readable)

* **Opus Clip.** Trustpilot about 4 of 5 from about 541 reviews; praise for a fast first pass and responsive support; complaints about credits locked after cancelling and billing disputes [opus5]. One test discarded about 40 percent of clips [opus6]; a Reddit user says it often skips the best parts [opus7]; reviewers call the score blind to context [opusloop] [opuscast].
* **Submagic.** Praise for easy, accurate captions [sub5] [sub5b]; complaints that it is glitchy [sub5], credits run out quickly [sub6], and Hungarian captions are about 95 percent accurate [sub7].
* **vidIQ.** Praise for growth guidance and SEO tools [vidiq6] [vidiq8]; Trustpilot 3.6 from about 1.3K reviews, with complaints about credits, cancellation, refunds and generic AI advice [vidiq7].
* **TubeBuddy.** Praise for keyword and SEO tools [tb6] [tb7]; Trustpilot rates it Poor from 26 reviews over repeated charges and cancellation [tb5]; new creators question paying monthly [tb11].
* **1of10.** Praise for thumbnails and outlier research [oneof5]; hard cancelling and fast credit burn [oneof6]; one shared credit pool [oneof4].
* **Sandcastles.** No Trustpilot, G2 or Product Hunt page found; credits run out, no refunds, doubts that a general chatbot could not do the same [sand2] [sand3] [sand4].
* **Attention Insight.** G2 4.8 from 31 reviews [atin3]; the entry plan watermark confuses clients [atin4]; Trustpilot 4 from 18 [atin5].
* **Motion.** Praised for breaking results down by hook and format; slow reports, bugs, and an agent that returns wrong data [mo2].
* **Foreplay.** Saves time; steep pricing, a card needed to start, weak briefs [fp2].
* **AdCreative.ai.** G2 about 4.3, Trustpilot 3.4 to 3.5 [ac3] [ac4] [ac5]; trials converting to paid plans, slow refunds, scores not matching live results [ac3].
* **Vizard.** G2 lists 460 reviews [viz4]; review text not read; Klap calls Vizard's score "decorative" [viz6], which is rival marketing.
* **CapCut.** An aggregator says reviewers praise ease of use and speed [cc4].
* **Pencil.** Directionally useful for ranking a batch, not a precise forecast for one account [pe5].
* **Pattern.** Billing, credit expiry and cancellation complaints recur across Opus, vidIQ, TubeBuddy, 1of10, Sandcastles, Submagic and AdCreative.ai (links above).

## 3. How the main AI features probably work

Documented facts carry a link. Everything marked "(inferred)" is a guess from the raw notes, with its reasoning.

### 3.1 Virality and hook scores

Opus documents only the inputs of its score: hook, flow, value and trend [opus2]. Its engineering blog describes a rubric based LLM judge over video, audio and text signals, checked against human annotations [opus3], but no page says that judge produces the user facing score. Klap returns a natural language explanation with its 0 to 100 score [klap2]. (inferred) Most clipping scores are LLM rubric judges over the transcript plus sampled frames and audio cues, not models trained on watch time: the named factors read like prompt dimensions and no training data is described [opus2] [klap2] [viz3]. (inferred) Higgsfield's hold rate and "brain region" outputs follow brain encoding research vocabulary, suggesting predicted neural responses mapped to engagement by a learned or hand built function; no training data is described [higgs1]. Consequence for Hook Lab: an LLM rubric is useful only as a baseline to beat (spec D6), never as the score.

### 3.2 Attention heatmaps

Attention Insight trains a convolutional network on about 5.5 million fixations from lab eye tracking with 4 seconds of viewing [atin1]. Neurons trains on eye tracking from over 20,000 participants and compared about 200 models on a held out split [neur2]. Dragonfly describes a "biological algorithm" that simulates early visual cortex processing and is not trained on eye tracking data [df1] [df2]. (inferred) Dragonfly is a bottom up saliency model in the Itti Koch family with hand built channels for colour, texture, orientation and scale; a rival calls it rule based [df6]. (inferred) TubeBuddy's thumbnail heatmap is a saliency model and its score a classifier or regression on thumbnail features, since the page pairs the two [tb3]. The published accuracy numbers measure overlap with real fixation maps relative to how well people agree with each other [df2] [neur2] [atin1]: where eyes land in the first 3 to 5 seconds, not whether viewers keep watching.

### 3.3 Hook generators

(inferred) Prompt templates over a trend feed or an outlier library, because each product pitches "what is working": Hookly pairs generation with trend discovery [hookly], Sandcastles lifts hook templates from outlier videos [sand1], 1of10 conditions its generators on outliers [oneof1], and vidIQ's Script Writer is said to match the creator's style [vidiq5]. Motion ranks generated angles with a "fit" number whose origin is unpublished [mo1]; (inferred) LLM generation over mined reviews, ranked by an LLM or embedding score. FrameCompose returns five scored hooks; its scoring method was not found [framecompose]. No generator found rescores its output with an outcome model.

### 3.4 Auto captions

(inferred) Cloud speech recognition of the Whisper class with word timestamps, then template rendering: Submagic times captions word by word and highlights low confidence words in its editor [sub2]. 2short.ai runs no recognition of its own and needs the video's existing caption track [twoshort1]. (inferred) Indie Hinglish tools add a transliteration step after ASR, because Whisper style models tend to write Hindi in Devanagari [hc1]. Documented: Sarvam's Saaras v4 offers transcribe, translate, verbatim, translit (Roman script) and codemix modes, with word level timestamps on v4 only [sasaaras].

### 3.5 Auto clipping

(inferred) An LLM proposes spans over the transcript, refined with multimodal cues. A third party describes Opus analysing visuals, audio sentiment, faces and emotional peaks [opus6]; a review says Vizard's score reflects speech energy and topic changes [viz3]; vidIQ reframes to the active speaker and avoids cutting mid sentence, which fits diarisation, face tracking and sentence boundaries [vidiq2]. Prompted search (ClipAnything) adds relevance to a user's text query [opus1].

### 3.6 Creative scoring for ads

Pencil finds the most similar ads already run in the customer's own Meta accounts, predicts from their real CTRs, and refuses with "Insufficient data" when history is thin [pe1]. Vidmob scores ads against guideline tags [vm4] [vm5] and reports a predictive model validated on a later quarter's data [vm1]. (inferred) Vidmob tags ad elements with computer vision and speech models, applies rules for guidelines, and fits a tree or regression model on tagged attributes for prediction. (inferred) AdCreative.ai combines a regression on image features with a saliency network, as one reviewer describes [ac3]. These are the only scores in the research trained on real outcomes, and both need a brand's paid ad history.

## 4. Feature matrix

Rows are the features F01 to F20 as named in the raw notes. Cells: `yes`, `partial`, `no` or `?`, followed by the source link where the raw notes give one. `no` means not offered on the pages read; `?` means not verified. One matrix per category, each with a Hook Lab column.

The Hook Lab column says what is planned and in which milestone (the first milestone in `docs/BUILD_PROMPT.md` section 16 where it becomes usable), or `no (deliberate)` where Hook Lab will not do it:

* **F04 partial:** the Attention Risk Timeline predicts drop risk for each 0.5 second window of the first 5 seconds by occlusion; it is not a full retention curve.
* **F05 no:** attention is not retention, attention vendors validate against eye tracking (section 6, gap f), and the cortex style approach is patent claimed (section 7).
* **F06 no:** Hook Lab scores a finished Short; the cold open edit (M9) is the nearest feature.
* **F14:** cover candidates are real frames; paid image generation runs only after explicit approval.
* **F15 no:** titles are model inputs, not generated or A/B tested.
* **F18 no:** trend and competitor research needs scraping other people's posts, which the spec forbids.
* **F20:** a Free plan with 5 analyses a month.

### 4.1 Clipping and virality scoring

| Feature | Opus Clip | Vizard | Klap | Munch | 2short.ai | Quso.ai | Higgsfield | Retensis | Hook Lab |
|---|---|---|---|---|---|---|---|---|---|
| F01 virality or hook score on uploaded video | yes [opus2] | yes [viz3] | yes [klap2] | ? | no [twoshort1] | yes [quso2] | yes [higgs1] | yes [ret1] | planned, M4 |
| F02 published accuracy or validation | partial [opus3] | no [viz3] | no [klap2] | ? | no [twoshort1] | partial [quso2] | no [higgs2] | ? | planned, M3 |
| F03 uncertainty or confidence shown | no [opus2] | no [viz3] | no [klap2] | ? | no [twoshort1] | no [quso2] | no [higgs1] | ? | planned, M6 |
| F04 second by second retention or drop off prediction | no [opus2] | no [viz3] | no [klap2] | ? | no [twoshort1] | no [quso2] | partial [higgs1] | yes [ret1] | partial, planned M5 |
| F05 predicted visual attention heatmap | no [opus2] | no [viz3] | no [klap2] | ? | no [twoshort1] | no [quso2] | yes [higgs1] | ? | no (deliberate) |
| F06 long to short auto clipping | yes [opus1] | yes [viz1] | yes [klap1] | partial [munch1] | yes [twoshort1] | yes [quso2] | no [higgs1] | no [ret1] | no (deliberate) |
| F07 animated or auto captions | yes [opus1] | yes [viz3] | yes [klap1] | ? | yes [twoshort1] | yes [quso2] | no [higgs1] | no [ret1] | planned, M9 |
| F08 Hindi (Devanagari) captions or transcription | partial [opushindi] [opusapi] | partial [viz2] | partial [klap1] | ? | no [twoshort1] | ? | ? | ? | planned, M2 and M10 |
| F09 Hinglish (Roman code mixed) support | no [opushindi] | ? | ? | ? | no [twoshort1] | ? | ? | ? | planned, M10 |
| F10 hook or script generation or rewriting with an LLM | yes [opus1] | ? | yes [klap1] | yes [munch1] | no [twoshort1] | ? | no [higgs1] | ? | planned, M10 |
| F11 personalised to the creator's own voice or style | partial [opus1] | partial [viz1] | ? | yes [munch1] | no [twoshort1] | ? | no [higgs1] | ? | planned, M10 |
| F12 automated edits (zoom, cuts, silence removal, B roll) | yes [opus1] | partial [viz1] | partial [klap1] | ? | partial [twoshort1] | ? | no [higgs1] | no [ret1] | planned, M9 |
| F13 edits verified by re scoring before recommended | partial [opus3] | no [viz1] | no [klap1] | ? | no [twoshort1] | no [quso2] | no [higgs1] | ? | planned, M9 |
| F14 thumbnail or cover generation or scoring | ? | ? | ? | partial [munch1] | ? | ? | no [higgs1] | ? | planned, M8 |
| F15 title generation, scoring or A/B testing | yes [opus1] | ? | partial [klap1] | ? | no [twoshort1] | ? | no [higgs1] | ? | no (deliberate) |
| F16 links predictions to real post publish analytics | no [opus1] | ? | no [klap1] | no [munch1] | no [twoshort1] | no [quso2] | no [higgs1] | ? | planned, M12 |
| F17 library of reference or outlier examples | no [opus1] | ? | no [klap1] | ? | no [twoshort1] | ? | no [higgs1] | ? | planned, M7 |
| F18 trend or competitor research | partial [opus1] | ? | no [klap1] | partial [munch1] | no [twoshort1] | partial [quso2] | no [higgs1] | ? | no (deliberate) |
| F19 public API, MCP server or integrations | yes [opus1] | yes [viz5] | yes [klap1] | ? | ? | yes [quso2] | ? | ? | planned, M8 |
| F20 free tier available | yes [opus1] | yes [viz1] | partial [klap1] | no [munch1] | yes [twoshort1] | partial [quso3] | ? | ? | planned, M13 |

Notes: Opus F02 and F13 are `partial` only because Opus validates an internal LLM judge against human raters and runs it inside its clip pipeline; it checks clip quality, not user edits or outcomes [opus3]. Opus F08 is `partial` because its help page says Hindi is unsupported while its API blog lists Hindi [opushindi] [opusapi]. Opus F10 and F15 follow the pricing page (auto hook, title generator) [opus1]; the growth slice marked them `no` from the help page. Quso F02 is `partial` because its 508,000 post study measures reach, not the score [quso2]. Higgsfield F04 is `partial`: a hold rate and a peak hook timestamp, not a curve [higgs1]. Retensis cells rest on a search snippet [ret1].

### 4.2 Captions and editing

| Feature | Submagic | Captions | CapCut | Descript | VEED | Hook Lab |
|---|---|---|---|---|---|---|
| F01 virality or hook score on uploaded video | partial [sub4] | no [capt1] | ? | no [desc1] | ? | planned, M4 |
| F02 published accuracy or validation | no [sub2] | no [capt1] | ? | no [desc1] | ? | planned, M3 |
| F03 uncertainty or confidence shown | no [sub2] | no [capt1] | ? | no [desc1] | ? | planned, M6 |
| F04 second by second retention or drop off prediction | no [sub4] | no [capt1] | ? | no [desc1] | ? | partial, planned M5 |
| F05 predicted visual attention heatmap | no [sub4] | no [capt1] | ? | no [desc1] | ? | no (deliberate) |
| F06 long to short auto clipping | yes [sub3] | partial [capt1] | ? | partial [desc1] | partial [veed1] | no (deliberate) |
| F07 animated or auto captions | yes [sub1] | yes [capt1] | yes [cc2] | ? | yes [veed3] | planned, M9 |
| F08 Hindi (Devanagari) captions or transcription | yes [sub2] | partial [capt1] | ? | yes [desc1] | yes [veed2] | planned, M2 and M10 |
| F09 Hinglish (Roman code mixed) support | no [sub2] | ? | ? | ? | ? | planned, M10 |
| F10 hook or script generation or rewriting with an LLM | yes [sub1] | ? | ? | ? | ? | planned, M10 |
| F11 personalised to the creator's own voice or style | partial [sub1] | partial [capt1] | ? | partial [desc1] | partial [veed1] | planned, M10 |
| F12 automated edits (zoom, cuts, silence removal, B roll) | yes [sub1] | yes [capt1] | partial [cc2] | yes [desc1] | yes [veed1] | planned, M9 |
| F13 edits verified by re scoring before recommended | no [sub1] | no [capt1] | ? | no [desc1] | no [veed1] | planned, M9 |
| F14 thumbnail or cover generation or scoring | ? | ? | ? | ? | ? | planned, M8 |
| F15 title generation, scoring or A/B testing | partial [sub1] | ? | ? | ? | ? | no (deliberate) |
| F16 links predictions to real post publish analytics | no [sub1] | no [capt1] | ? | no [desc1] | ? | planned, M12 |
| F17 library of reference or outlier examples | no [sub1] | no [capt1] | ? | no [desc1] | no [veed1] | planned, M7 |
| F18 trend or competitor research | no [sub1] | no [capt1] | ? | no [desc1] | no [veed1] | no (deliberate) |
| F19 public API, MCP server or integrations | yes [sub1] | ? | ? | ? | ? | planned, M8 |
| F20 free tier available | partial [sub2] | yes [capt1] | yes [cc3] | yes [desc1] | yes [veed1] | planned, M13 |

Notes: Submagic F01 is `partial` because the virality score claim comes from a third party review, not Submagic's own pages [sub4]. Submagic F09 is a stated `no`: no Hinglish option and no transliteration to Roman [sub2]. The CapCut column is mostly unverified.

### 4.3 YouTube growth

| Feature | vidIQ | TubeBuddy | Spotter Studio (closed) | 1of10 | Hook Lab |
|---|---|---|---|---|---|
| F01 virality or hook score on uploaded video | no [vidiq1] | partial [tb3] | no [spot1] | no [oneof1] | planned, M4 |
| F02 published accuracy or validation | no [vidiq1] | no [tb3] | no [spot1] | no [oneof1] | planned, M3 |
| F03 uncertainty or confidence shown | ? [vidiq1] | partial [tb4] | ? [spot1] | ? [oneof1] | planned, M6 |
| F04 second by second retention or drop off prediction | ? [vidiq4] | partial [tb1] | no [spot1] | no [oneof1] | partial, planned M5 |
| F05 predicted visual attention heatmap | no [vidiq1] | partial [tb2] | no [spot1] | no [oneof1] | no (deliberate) |
| F06 long to short auto clipping | yes [vidiq2] | partial [tb2] | no [spot1] | no [oneof1] | no (deliberate) |
| F07 animated or auto captions | yes [vidiq2] | ? [tb2] | no [spot1] | ? [oneof1] | planned, M9 |
| F08 Hindi (Devanagari) captions or transcription | yes [vidiq3] | ? [tb2] | no [spot1] | ? [oneof2] | planned, M2 and M10 |
| F09 Hinglish (Roman code mixed) support | ? [vidiq3] | ? [tb2] | no [spot1] | ? [oneof2] | planned, M10 |
| F10 hook or script generation or rewriting with an LLM | yes [vidiq5] | partial [tb2] | no [spot1] | partial [oneof1] | planned, M10 |
| F11 personalised to the creator's own voice or style | partial [vidiq5] | no [tb2] | no [spot1] | partial [oneof1] | planned, M10 |
| F12 automated edits (zoom, cuts, silence removal, B roll) | partial [vidiq2] | no [tb2] | no [spot1] | yes [oneof7] | planned, M9 |
| F13 edits verified by re scoring before recommended | no [vidiq2] | no [tb2] | no [spot1] | no [oneof7] | planned, M9 |
| F14 thumbnail or cover generation or scoring | yes [vidiq1] | yes [tb2] | yes [spot1] | yes [oneof1] | planned, M8 |
| F15 title generation, scoring or A/B testing | partial (seen in its MCP tool list, no public URL) | yes [tb4] | yes [spot1] | yes [oneof1] | no (deliberate) |
| F16 links predictions to real post publish analytics | partial [vidiq4] | partial [tb4] | no [spot1] | partial [oneof1] | planned, M12 |
| F17 library of reference or outlier examples | yes [vidiq1] | no [tb3] | no [spot1] | yes [oneof1] | planned, M7 |
| F18 trend or competitor research | yes [vidiq1] | yes [tb1] | no [spot1] | yes [oneof1] | no (deliberate) |
| F19 public API, MCP server or integrations | yes [vidiq1] | ? [tb1] | no [spot1] | yes [oneof1] | planned, M8 |
| F20 free tier available | yes [vidiq1] | yes [tb2] | no [spot1] | yes [oneof1] | planned, M13 |

Notes: TubeBuddy F01 and F05 are `partial` because they score and map thumbnails, not videos [tb2] [tb3]; F03 is `partial` because its 95 percent significance rule applies to live A/B tests, not to predictions [tb4]. F16 `partial` cells mean the tool reads channel analytics for advice or live tests, but no predicted versus actual report was seen [vidiq4] [tb4] [oneof1]. Spotter cells describe the product as it was before it closed [spot1].

### 4.4 Hook and script tools

| Feature | Sandcastles | Viral Hooks AI | Hookly | Hook Lab |
|---|---|---|---|---|
| F01 virality or hook score on uploaded video | no [sand1] | yes [vh1] | no [hookly] | planned, M4 |
| F02 published accuracy or validation | no [sand1] | no [vh1] | no [hookly] | planned, M3 |
| F03 uncertainty or confidence shown | ? [sand1] | ? [vh1] | ? [hookly] | planned, M6 |
| F04 second by second retention or drop off prediction | no [sand1] | partial [vh1] | no [hookly] | partial, planned M5 |
| F05 predicted visual attention heatmap | no [sand1] | no [vh1] | no [hookly] | no (deliberate) |
| F06 long to short auto clipping | no [sand1] | no [vh1] | no [hookly] | no (deliberate) |
| F07 animated or auto captions | no [sand1] | ? [vh1] | no [hookly] | planned, M9 |
| F08 Hindi (Devanagari) captions or transcription | ? [sand1] | ? [vh1] | ? [hookly] | planned, M2 and M10 |
| F09 Hinglish (Roman code mixed) support | ? [sand1] | ? [vh1] | ? [hookly] | planned, M10 |
| F10 hook or script generation or rewriting with an LLM | yes [sand1] | partial [vh1] | yes [hookly] | planned, M10 |
| F11 personalised to the creator's own voice or style | partial [sand1] | no [vh1] | partial [hookly] | planned, M10 |
| F12 automated edits (zoom, cuts, silence removal, B roll) | no [sand1] | partial [vh1] | no [hookly] | planned, M9 |
| F13 edits verified by re scoring before recommended | no [sand1] | no [vh1] | no [hookly] | planned, M9 |
| F14 thumbnail or cover generation or scoring | no [sand1] | no [vh1] | no [hookly] | planned, M8 |
| F15 title generation, scoring or A/B testing | no [sand1] | no [vh1] | no [hookly] | no (deliberate) |
| F16 links predictions to real post publish analytics | partial [sand1] | no [vh1] | no [hookly] | planned, M12 |
| F17 library of reference or outlier examples | yes [sand1] | yes [vh1] | partial [hookly] | planned, M7 |
| F18 trend or competitor research | yes [sand1] | no [vh1] | yes [hookly] | no (deliberate) |
| F19 public API, MCP server or integrations | yes [sand1] | ? [vh1] | ? [hookly] | planned, M8 |
| F20 free tier available | no [sand1] | yes [vh1] | yes [hookly] | planned, M13 |

Notes: Viral Hooks AI F04 is `partial` because it says its viral score predicts retention, with no curve and no method [vh1]. Sandcastles F16 is `partial`: connected channel analytics feed advice, with no predicted versus actual report [sand1].

### 4.5 Attention prediction

| Feature | Dragonfly AI | Neurons | Attention Insight | Hippoc AI | Hook Lab |
|---|---|---|---|---|---|
| F01 virality or hook score on uploaded video | partial [df1] | partial [neur1] | partial [atin1] | partial [hp1] | planned, M4 |
| F02 published accuracy or validation | yes [df2] | yes [neur2] | yes [atin1] | partial [hp1] | planned, M3 |
| F03 uncertainty or confidence shown | ? [df2] | ? [neur2] | ? [atin1] | ? [hp1] | planned, M6 |
| F04 second by second retention or drop off prediction | partial [df1] | partial [neur2] | partial [atin1] | no [hp1] | partial, planned M5 |
| F05 predicted visual attention heatmap | yes [df1] | yes [neur1] | yes [atin1] | partial [hp1] | no (deliberate) |
| F06 long to short auto clipping | no [df1] | no [neur1] | no [atin1] | no [hp1] | no (deliberate) |
| F07 animated or auto captions | no [df1] | no [neur1] | no [atin1] | no [hp1] | planned, M9 |
| F08 Hindi (Devanagari) captions or transcription | no [df1] | no [neur1] | no [atin1] | no [hp1] | planned, M2 and M10 |
| F09 Hinglish (Roman code mixed) support | ? [df1] | ? [neur1] | ? [atin1] | ? [hp1] | planned, M10 |
| F10 hook or script generation or rewriting with an LLM | no [df1] | no [neur1] | no [atin1] | no [hp1] | planned, M10 |
| F11 personalised to the creator's own voice or style | no [df1] | no [neur1] | no [atin1] | no [hp1] | planned, M10 |
| F12 automated edits (zoom, cuts, silence removal, B roll) | no [df1] | no [neur1] | no [atin1] | no [hp1] | planned, M9 |
| F13 edits verified by re scoring before recommended | no [df1] | no [neur1] | no [atin1] | no [hp1] | planned, M9 |
| F14 thumbnail or cover generation or scoring | no [df1] | no [neur1] | no [atin1] | no [hp1] | planned, M8 |
| F15 title generation, scoring or A/B testing | no [df1] | no [neur1] | no [atin1] | no [hp1] | no (deliberate) |
| F16 links predictions to real post publish analytics | ? [df2] | partial [neur1] | no [atin1] | no [hp1] | planned, M12 |
| F17 library of reference or outlier examples | no [df1] | no [neur1] | no [atin1] | no [hp1] | planned, M7 |
| F18 trend or competitor research | no [df1] | no [neur1] | no [atin1] | no [hp1] | no (deliberate) |
| F19 public API, MCP server or integrations | ? [df2] | ? [neur1] | yes [atin2] | ? [hp1] | planned, M8 |
| F20 free tier available | no [df8] | no [neur5] | partial [atin2] | yes [hp1] | planned, M13 |

Notes: F01 is `partial` for all four because they score attention or impact, not virality or retention. F02 `yes` means accuracy against eye tracking heatmaps, not against retention or sales [df2] [neur2] [atin1]; Hippoc's figure has no third party validation [hp1]. Neurons F16 is `partial`: its campaign analytics connect cognitive metrics to CTR and conversions, with uplift claims from internal studies [neur1]. Attention Insight F20 is a 14 day trial [atin2].

### 4.6 Ad creative analytics

| Feature | Motion (Runneth) | Foreplay | Meta tools | AdCreative.ai | Vidmob | Pencil | Hook Lab |
|---|---|---|---|---|---|---|---|
| F01 virality or hook score on uploaded video | no [mo1] | no [fp1] | no [pl6] | partial [ac1] | partial [vm4] | partial [pe1] | planned, M4 |
| F02 published accuracy or validation | no [mo1] | no [fp1] | no [pl6] | partial [ac1] | yes [vm1] | partial [pe3] | planned, M3 |
| F03 uncertainty or confidence shown | no [mo1] | no [fp1] | partial [pl6] | no [ac1] | ? [vm1] | partial [pe1] | planned, M6 |
| F04 second by second retention or drop off prediction | no [mo1] | no [fp1] | partial [pl7] | no [ac1] | ? [vm4] | no [pe1] | partial, planned M5 |
| F05 predicted visual attention heatmap | no [mo1] | no [fp1] | no [me1] | partial [ac3] | ? [vm4] | ? [pe1] | no (deliberate) |
| F06 long to short auto clipping | no [mo1] | no [fp1] | no [me1] | no [ac1] | no [vm4] | no [pe2] | no (deliberate) |
| F07 animated or auto captions | no [mo1] | no [fp1] | no [me1] | no [ac1] | no [vm4] | no [pe2] | planned, M9 |
| F08 Hindi (Devanagari) captions or transcription | no [mo1] | no [fp1] | ? [me1] | ? [ac1] | ? [vm4] | ? [pe2] | planned, M2 and M10 |
| F09 Hinglish (Roman code mixed) support | no [mo1] | no [fp1] | ? [me1] | ? [ac1] | ? [vm4] | ? [pe2] | planned, M10 |
| F10 hook or script generation or rewriting with an LLM | yes [mo1] | partial [fp1] | partial [me1] | yes [ac1] | no [vm4] | yes [pe2] | planned, M10 |
| F11 personalised to the creator's own voice or style | partial [mo1] | no [fp1] | no [me1] | partial [ac1] | partial [vm5] | partial [pe1] | planned, M10 |
| F12 automated edits (zoom, cuts, silence removal, B roll) | partial [mo1] | no [fp1] | partial [me1] | no [ac1] | no [vm4] | partial [pe2] | planned, M9 |
| F13 edits verified by re scoring before recommended | no [mo1] | no [fp1] | no [me1] | partial [ac1] | partial [vm4] | partial [pe5] | planned, M9 |
| F14 thumbnail or cover generation or scoring | no [mo1] | no [fp1] | no [me1] | partial [ac1] | ? [vm4] | ? [pe2] | planned, M8 |
| F15 title generation, scoring or A/B testing | no [mo1] | no [fp1] | partial [me1] | partial [ac1] | no [vm4] | ? [pe2] | no (deliberate) |
| F16 links predictions to real post publish analytics | partial [mo1] | partial [fp1] | yes [pl6] | partial [ac1] | yes [vm1] | yes [pe1] | planned, M12 |
| F17 library of reference or outlier examples | yes [mo1] | yes [fp1] | no [me1] | partial [ac1] | ? [vm4] | ? [pe2] | planned, M7 |
| F18 trend or competitor research | yes [mo1] | yes [fp1] | no [me1] | partial [ac1] | ? [vm4] | ? [pe2] | no (deliberate) |
| F19 public API, MCP server or integrations | yes [mo1] | yes [fp1] | yes [pl6] | partial [ac1] | yes [vm1] | ? [pe2] | planned, M8 |
| F20 free tier available | partial [mo1] | no [fp1] | yes [me1] | partial [ac3] | no [vm3] | no [pe2] | planned, M13 |

Notes: F01 `partial` cells are ad creative scores (AdCreative.ai mostly images, Vidmob guideline compliance, Pencil a CTR percentile for Meta ads), not hook retention for organic video. AdCreative.ai F02 is a claim only [ac3]; Pencil F02 rests on secondary pages [pe3] [pe4]. Meta F03 is `partial` because measured metrics carry "estimated" labels [pl6]; Pencil F03 is its "Insufficient data" gate [pe1]. Meta F04 and F16 describe observed metrics after posting, not predictions [pl6] [pl7]. F13 `partial` cells score or rank variants before launch; none applies an edit, rescores it, and recommends it only on a verified gain [ac1] [vm4] [pe5]. Vidmob and Pencil F16 are `yes` because their models learn from real outcomes [vm1] [pe1]. Motion F20 is a Community tier marked "coming soon" [mo1].

### 4.7 India specific

| Feature | invideo AI | Vadoo AI | Gan.ai | Sarvam AI | Hinglish caption tools | Instagram Edits | Hook Lab |
|---|---|---|---|---|---|---|---|
| F01 virality or hook score on uploaded video | no [iv1] | no [va1] | no [ga1] | no [sa1] | no [hc1] | no [ed1] | planned, M4 |
| F02 published accuracy or validation | no [iv1] | no [va1] | no [ga1] | ? | partial [hc6] | no [ed1] | planned, M3 |
| F03 uncertainty or confidence shown | no [iv1] | no [va1] | no [ga1] | ? | no [hc1] | no [ed1] | planned, M6 |
| F04 second by second retention or drop off prediction | no [iv1] | no [va1] | no [ga1] | no [sa1] | no [hc1] | no [ed1] | partial, planned M5 |
| F05 predicted visual attention heatmap | no [iv1] | no [va1] | no [ga1] | no [sa1] | no [hc1] | no [ed1] | no (deliberate) |
| F06 long to short auto clipping | ? [iv2] | yes [va3] | no [ga1] | no [sa1] | ? [hc1] | ? [ed1] | no (deliberate) |
| F07 animated or auto captions | ? [iv2] | yes [va4] | no [ga1] | no [sa1] | yes [hc2] | yes [ed1] | planned, M9 |
| F08 Hindi (Devanagari) captions or transcription | ? [iv2] | partial [va4] | ? [ga1] | yes [sa4] | yes [hc3] | yes [ed1] | planned, M2 and M10 |
| F09 Hinglish (Roman code mixed) support | ? [iv2] | ? [va4] | ? [ga1] | partial [sasaaras] | yes [hc2] | partial [ed1] | planned, M10 |
| F10 hook or script generation or rewriting with an LLM | yes [iv1] | partial [va3] | partial [ga1] | yes [sa3] | no [hc1] | no [ed1] | planned, M10 |
| F11 personalised to the creator's own voice or style | ? [iv1] | partial [va1] | partial [ga1] | no [sa1] | no [hc1] | no [ed1] | planned, M10 |
| F12 automated edits (zoom, cuts, silence removal, B roll) | yes [iv1] | yes [va1] | no [ga1] | no [sa1] | no [hc1] | ? [ed1] | planned, M9 |
| F13 edits verified by re scoring before recommended | no [iv1] | no [va1] | no [ga1] | no [sa1] | no [hc1] | no [ed1] | planned, M9 |
| F14 thumbnail or cover generation or scoring | ? [iv1] | partial [va1] | no [ga1] | no [sa1] | no [hc1] | ? [ed1] | planned, M8 |
| F15 title generation, scoring or A/B testing | no [iv1] | no [va1] | no [ga1] | no [sa1] | no [hc1] | no [ed1] | no (deliberate) |
| F16 links predictions to real post publish analytics | no [iv1] | no [va1] | no [ga1] | no [sa1] | no [hc1] | no [ed1] | planned, M12 |
| F17 library of reference or outlier examples | no [iv1] | no [va1] | no [ga1] | no [sa1] | no [hc1] | no [ed1] | planned, M7 |
| F18 trend or competitor research | no [iv1] | no [va1] | no [ga1] | no [sa1] | no [hc1] | no [ed1] | no (deliberate) |
| F19 public API, MCP server or integrations | ? [iv1] | partial [va1] | ? [ga1] | yes [sa2] | no [hc1] | no [ed1] | planned, M8 |
| F20 free tier available | ? [iv1] | yes [va2] | no [ga1] | yes [sa2] | yes [hc2] | yes [ed2] | planned, M13 |

Notes: Sarvam F09 is `partial`: its docs list a translit mode (Roman script) and a codemix mode (English words in English, Indic words in native script) [sasaaras], not tested here. Hinglish caption tools F09 `yes` rests on vendor claims [hc2]; Edits F09 `partial` rests on tutorials [ed1]. Sarvam F10 is `yes` for general LLMs (the Indus app and open models), not a hook tool [sa3]. Gan.ai F10 is scripts for avatar video [ga1]. Vadoo F20 comes from an older pricing page [va2].

## 5. Best AI ideas worth reimplementing

Rule for every item: Hook Lab reimplements the idea only. It never copies code, UI layouts, brand names, copy text or assets. Each item lists what the user gets, who does it today, how Hook Lab will do it better or more honestly, the milestone, and the decision. "Core" means the idea is already in the spec; "stretch" items are new and go into `PLAN.md` tagged [from research].

### 5.1 Accepted, already core in the spec

1. **Ranked score with a reason.** User gets a sorted shortlist with a one line why. Who: Opus Clip sorts clips by its score [opus2], Klap explains its score [klap2], Viral Hooks AI scores openers [vh1]. Better: a predicted share still watching at 5 seconds from a model trained on outcome labels, a 90% conformal interval, a percentile against the library, and timestamped evidence chips. Milestone: M4 (report), M6 (interval). Decision: accepted, core: it is the product.
2. **Hook overlay and hook rewriting.** User gets a stronger opening line on screen. Who: Opus auto hook [opus1], Klap hook titles [klap1], Submagic AI hook title [sub1]. Better: rewrites in English, Hindi or Hinglish, every rewrite rescored by the same model, predicted lift shown with an interval, never a promise of reach. Milestone: M9 (overlay edit), M10 (Script Doctor). Decision: accepted, core: it turns diagnosis into a fix.
3. **Chat editor and agent.** User asks questions and gets edits in plain language. Who: Captions chat editor [capt1], Descript Underlord [desc1], Vizard Agent [viz1], Submagic Iris [sub1], vidIQ AI Coach [vidiq4]. Better: answers grounded in the report's evidence IDs, a visible tool trace, and no path for the LLM to change a score; reviewers report a rival agent returning wrong numbers [mo2]. Milestone: M8. Decision: accepted, core: grounding answers the wrong number complaint.
4. **Brand and voice memory.** User gets output that sounds like them. Who: Munch Studio learns from brand materials [munch1], Submagic custom dictionary [sub2], vidIQ Script Writer [vidiq5], Motion brand rules [mo1]. Better: a style profile that includes the code mixing ratio, and a blind "which one sounds like me" test logged in the Arena. Milestone: M10. Decision: accepted, core: Hinglish voice is a differentiator.
5. **Rank variants, keep only proven ones.** User gets fewer, better options. Who: Pencil ranks a batch before testing [pe5], AdCreative.ai scores variants before download [ac1]. Better: Hook Surgeon renders real FFmpeg edits, rescores each, and recommends one only if the lower bound of the predicted gain is above zero and the variant is in distribution; Arena and Ledger check that model approved edits also win with people and real data. Milestone: M9. Decision: accepted, core: the standout feature.
6. **LLM judge validated against humans, with sample size maths.** Who: Opus engineering [opus3]. Better: used only as the zero shot API baseline, with its rank correlation, cost and latency reported next to the trained tiers. Milestone: M6. Decision: accepted as a baseline only; ADR 0001 forbids an LLM producing the score.
7. **Held out validation published as a headline.** User gets a reason to trust the number. Who: Vidmob's time split conversion study [vm1], Attention Insight's benchmark submission [atin1]. Better: SROCC, PLCC, KRCC and RMSE with bootstrap intervals, interval coverage, slices, and a comparison with the public VQualA 2025 leaderboard [vquala]. Milestone: M3 (`make eval`), M5 (/science). Decision: accepted, core: the positioning depends on it.
8. **Platform retention as ground truth.** User sees predictions checked against reality. Who: platforms report retention and skip rate after posting [pl6] [pl7] [pl2]; no third party found predicts them before posting for organic video. Better: the prediction is stored before posting and compared with YouTube's audienceWatchRatio afterwards [ytreports]. Milestone: M12. Decision: accepted, core: the data flywheel.
9. **MCP and API access.** User gets the tool inside Claude or their own scripts. Who: vidIQ [vidiq1], 1of10 [oneof1], Sandcastles [sand1], Foreplay [fp1], Motion [mo1], Vizard [viz5], Quso [quso2]. Better: tools return intervals, evidence IDs and verification results, so agencies can batch check hooks. Milestone: M8 (server), M13 (external keys). Decision: accepted, core: a distribution channel.
10. **Creator style captions with a script choice.** User gets captions that read right. Who: Vadoo templates [va4], indie Hinglish tools [hc1] [hc2], Submagic in Devanagari only [sub2]. Better: Roman Hinglish or Devanagari per creator, Devanagari capable fonts, and the caption edit recommended only when it raises the predicted 5 second hold. Milestone: M9. Decision: accepted, core: Submagic states it cannot output Roman Hinglish [sub2].
11. **Cover and thumbnail candidates.** Who: vidIQ [vidiq1], TubeBuddy [tb2], 1of10 [oneof1]. Better: rank real frames first; paid image generation only after explicit approval. Milestone: M8. Decision: accepted, core: cheap, and the costly part is gated.
12. **Transparent cost per action.** Who: vidIQ lists credits per action [vidiq1], 1of10 lists credits per use [oneof1]. Better: a usage meter in rupees per analysis. Milestone: M13. Decision: accepted, core (extended by S10 below).

### 5.2 Accepted as stretch items [from research]

* **S1. Trivial baselines beside every tier (M3).** User gets a way to see whether the model beats a naive guess. Who: nobody; Vidmob's 81 percent comes without a stated baseline [vm1], while the challenge shows a text only entry reaching SROCC 0.441 [vquala]. Better: `RESULTS.md` and /science add a "predict the training median" row and a "metadata only" row. Decision: accepted: cheap, and it makes every number interpretable.
* **S2. Training coverage note on every report (M5).** User gets a plain statement of what the model learned from (Snapchat Spotlight videos [snappdf]) and what it was never tested on. Who: Attention Insight states its own limits: first 3 to 5 seconds, left to right layouts, no demographic split [atin1]. Better: shown in the product beside the score, not in an FAQ, and updated as Ledger results arrive. Decision: accepted: honest UI at almost no cost.
* **S3. Hook type tags with measured hold rates (M7).** User gets, for each library example, a hook type and the measured average ECR with an interval for that type. Who: Sandcastles breaks reference videos into hook, structure, format and style with an LLM after the fact [sand3]. Better: types are checked against outcome labels, and a type gets a rate only when it has enough examples; display stays within what the dataset terms allow. Decision: accepted: turns storytelling into evidence.
* **S4. Prompted cold open (M9).** User types the moment to tease (for example "the price reveal"); Hook Lab finds it with word timestamps, renders it as a cold open and rescores it. Who: Opus ClipAnything finds moments from a prompt [opus1] [opus6]. Better: the located words are shown as evidence, and the cold open is recommended only on a verified gain. Decision: accepted: a small extension of the planned cold open edit.
* **S5. Caption review with low confidence words and a creator dictionary (M9).** User fixes only the words the ASR was unsure of, and names or slang stay spelled their way. Who: Submagic highlights low confidence words and keeps a dictionary of up to 1,000 words [sub2] [sub1]; Sarvam supports keyterm prompting of up to 50 terms [sasaaras]. Better: works for Roman Hinglish and Devanagari, and the dictionary feeds Creator Voice. Decision: accepted: hand fixing Hinglish spelling is the visible pain [ed1] [hc4].
* **S6. Instagram Reels ledger through the official Graph API (M12).** User sees predictions checked against real Reels, not only Shorts. Who: no third party closes this loop for organic Reels; Instagram exposes reels_skip_rate and average watch time to connected accounts [pl6]. Better: store the prediction before posting, read the skip rate after, and report it as a 3 second quantity, never as a 5 second hold. Decision: accepted: Indian creators live on Reels, and it uses consented official data only.
* **S7. Personal baseline (M12).** User gets calibration to their own channel once enough posts exist, an explicit "not enough posts yet" state before that, and their own outlier Shorts with hook features. Who: Pencil scores against the customer's own history and refuses below a minimum [pe1]; vidIQ, 1of10 and Sandcastles measure outliers against a channel's usual views [vidiq1] [oneof1] [sand1]. Better: only the creator's own OAuth data, retention instead of views, and the interval width shown for new creators. Decision: accepted: makes the Ledger useful before n is large.
* **S8. Sample size planner for Ledger and Arena (M12).** User sees how many more posts or votes are needed before a correlation or preference means anything. Who: Opus engineering sizes its judge validation (about 246 samples for 80 percent agreement at 95 percent confidence) [opus3]. Better: applied to the creator's own outcome data and to Arena agreement. Decision: accepted: keeps small n results honest.
* **S9. Measured brand checklist for short ads (M13).** User gets pass or fail on rules such as "product visible early" or "text inside the safe zone", each with its measured effect on the 5 second hold. Who: Vidmob guideline scoring [vm4] [vm5], Motion brand and claim checks [mo1]. Better: a rule is shown only if labelled data shows an effect whose interval excludes zero. Decision: accepted: data backed checks for D2C brands without an enterprise contract.
* **S10. Cost preview and one step cancel (M13).** User sees the rupee cost before each analysis or paid action, quotas counted in analyses rather than opaque credits, and a one step cancel. Who: credit and cancellation complaints recur at Opus [opus5], vidIQ [vidiq7], 1of10 [oneof6], Sandcastles [sand2] and AdCreative.ai [ac3]. Decision: accepted: trust is a feature in this category.

### 5.3 Rejected

* **Long to short auto clipping** (Opus [opus1], Vizard [viz1], Klap [klap1], vidIQ [vidiq2], Submagic [sub3], Quso [quso2]). Rejected: a crowded category; Hook Lab scores a finished Short, and S4 covers the useful part.
* **Auto posting above a minimum score** (Vizard [viz3]). Rejected: needs write access to creator accounts; Hook Lab asks only for read only scopes and never posts.
* **Live A/B tests of titles and thumbnails** (TubeBuddy [tb4]). Rejected: needs channel write access; the Ledger tests predictions against outcomes instead.
* **User facing attention heatmaps or "brain region" maps** (Dragonfly [df1], Neurons [neur1], Attention Insight [atin1], Higgsfield [higgs1]). Rejected: attention is not retention, the cortex style method is patent claimed [df2], and brain region labels are unvalidated [higgs2]. A learned saliency feature may be tried inside Tier 0 only if ablation shows it helps.
* **Outlier and ad libraries built from other people's posts** (vidIQ [vidiq1], 1of10 [oneof1], Sandcastles [sand1], Foreplay [fp1], Motion [mo1]). Rejected: requires scraping, which the spec forbids; S7 keeps the idea for the creator's own channel.
* **Trend feeds** (Hookly [hookly], Sandcastles [sand1]). Rejected: same scraping problem, and trends are not measurable by Hook Lab's labels.
* **Edits applied automatically without review** (Meta Advantage+ enhancements [me3]). Rejected: REI's case shows the harm [me4] and terms put liability on the advertiser [me5]; Hook Lab only recommends, and the creator exports.
* **Generative AI actors, avatars and B roll** (Captions [capt1], invideo [iv2], Vadoo [va1], Gan.ai [ga1]). Rejected: generation, not measurement; costly; outside the first 5 seconds diagnosis.
* **Title generation and scoring** (vidIQ [vidiq1], TubeBuddy [tb2], 1of10 [oneof1]). Rejected: Hook Lab is about the opening of the video; titles stay model inputs.
* **An LLM rubric as the user facing score** (Opus [opus2] [opus3], Klap [klap2]). Rejected: breaks ADR 0001; kept only as the baseline in item 6.

## 6. Gaps nobody fills

Verdicts: **confirmed**, **partly confirmed** or **rejected**, each with the evidence. Absence claims rest on public pages only.

### Gap a: virality scores with no published accuracy

**Verdict: confirmed** for creator facing video scores; nobody publishes accuracy against real retention.

* No accuracy or validation for the score at Opus [opus2], Vizard [viz3], Klap [klap2], Quso [quso2], Higgsfield [higgs2], Viral Hooks AI [vh1], TubeBuddy's thumbnail score [tb3] or vidIQ [vidiq1].
* Reviewers treat these scores as a shortlist aid, and one test found Opus rankings did not match real performance [opus6] [viz3].
* Counter evidence, none of it about short video retention: Opus validates an LLM judge against human raters [opus3]; attention vendors publish agreement with eye tracking [df2] [neur2] [atin1]; Vidmob published an 81 percent conversion study for one retailer [vm1]; AdCreative.ai claims over 90 percent without publishing the test [ac1] [ac3].
* A public benchmark for exactly this task exists (SnapUGC engagement prediction, best challenge SROCC 0.707 on 8,459 test videos) [vquala] [lmmevqa], yet no product page read cites it.

### Gap b: no uncertainty

**Verdict: confirmed.**

* Every score seen is a single number: Opus 0 to 99 [opus2], Klap 0 to 100 [klap2], Higgsfield's score and hold rate [higgs1].
* Nearest things, none a prediction interval: Pencil's "Insufficient data" state [pe1]; TubeBuddy's 95 percent significance rule for live tests [tb4]; Meta's "estimated" labels on measured metrics [pl6]; Attention Insight's prose limits [atin1].

### Gap c: no verification of suggested edits

**Verdict: confirmed.**

* Variant ranking exists (Pencil [pe5], AdCreative.ai [ac1], Vidmob pre launch scoring [vm4]), but no product applies an edit, rescores it, and recommends it only when the gain clears a threshold.
* Editing tools cut, caption and grade with no rescoring step: 1of10 AI Video Editor [oneof7], vidIQ clipping [vidiq2], Submagic [sub1]. Opus's judge checks clip quality inside its own pipeline and is not user facing [opus3].
* Meta applies enhancements automatically with no pre check; REI's distorted image shows the cost [me3] [me4].

### Gap d: weak Hindi and Hinglish support

**Verdict: partly confirmed.** Devanagari captions are solved; Roman Hinglish is a thin indie niche; Hinglish hook scoring and rewriting are unserved.

* Rejected for Devanagari: Submagic [sub2], Descript [desc1], VEED [veed2], vidIQ clipping [vidiq3] and Sarvam's ASR [sa4] handle Hindi. Opus contradicts itself [opushindi] [opusapi]; 2short.ai lacks Hindi [twoshort1].
* Confirmed for Roman Hinglish in mainstream tools: Submagic states it has no Hinglish option and does not transliterate [sub2]; Indian users and editors ask how to get Roman Hinglish [cc5] [hc4]; indie tools are appearing to fill it [hc1] [hc2]. Infrastructure exists: Sarvam documents translit and codemix modes [sasaaras].
* Confirmed for hooks: no product found offers Hinglish hook writing or Hinglish aware hook scoring; the visible pattern is ChatGPT style prompting [ed1]. Attention tools warn they are tuned to left to right Western layouts [atin1].

### Gap e: no link between predictions and real outcomes

**Verdict: partly confirmed.** Rejected for paid ads, confirmed for organic Reels and Shorts.

* Rejected for paid ads: Vidmob trains and validates on real conversions [vm1]; Pencil predicts from the customer's own Meta CTRs [pe1]; Neurons connects cognitive metrics to CTR in campaign analytics [neur1].
* Confirmed for organic creators: dashboards exist at Opus [opus1], Klap [klap1], Submagic [sub1], Munch [munch1], vidIQ [vidiq4] and Sandcastles [sand1], but none reports a stored prediction against the real result. YouTube and Meta expose the outcomes [ytreports] [pl6]; no third party in the research closes the loop for organic short video.

### New gaps the research revealed

* **Gap f: attention tools validate against eye tracking, not retention.** Confirmed. Their accuracy numbers compare predicted and real fixation maps [df2] [neur2] [atin1], and Attention Insight says it does not capture comprehension or action [atin1]. High attention is not proof that viewers stay.
* **Gap g: platforms show 3 second metrics after posting; nobody predicts the 5 second hold before posting with evidence.** Partly confirmed. Instagram reports a first 3 seconds skip rate [pl6] [pl7], YouTube shows viewed versus swiped away [pl3] [pl4], Meta Ads reports 3 second plays [pl10]; all are after the fact. Higgsfield shows a hold rate before posting but publishes no accuracy, method or training data [higgs1] [higgs2].
* **Gap h: training data is Western or unstated.** Confirmed. Attention Insight's eye tracking participants are from the USA and Europe [atin1]; Dragonfly calls its predictions universal across cultures without a language test [df1]; Higgsfield describes no training data [higgs2]. Hook Lab shares this risk at the start: SnapUGC is Snapchat Spotlight content [snappdf], which is why the Ledger matters.
* **Gap i: rigorous scoring is enterprise priced.** Confirmed. Vidmob and Pencil are custom quotes [vm3] [pe2], Dragonfly is demo only [df8], Neurons shows no prices [neur5]. Small D2C brands and creators get only unvalidated scores.
* **Gap j: billing trust.** Confirmed as a market wide complaint: credits, expiry, cancellation and refunds at Opus [opus5], vidIQ [vidiq7], TubeBuddy [tb5], 1of10 [oneof6], Sandcastles [sand2], Submagic [sub6] and AdCreative.ai [ac3].
* **Gap k: no public benchmark use.** Partly confirmed (absence based on pages read). The SnapUGC dataset and challenge publish label definitions, splits and a leaderboard [snaphtml] [vquala], but no competitor reports results on them.

Closest neighbours to Hook Lab's core idea: Higgsfield Virality Predictor (score, hook score, hold rate, peak hook timestamp, clips up to 15 seconds) [higgs1] and Retensis (retention curves and drop off timestamps, snippet only) [ret1]. Neither publishes accuracy, and neither proposes rescored edits or Hinglish rewrites in what was read.

## 7. Patents and proprietary features

* **Dragonfly AI.** The attention algorithm is described as patented by Queen Mary University of London and exclusively licensed, with patent backing in the EU, US and UK [df2] [df1]; it came out of QMUL research [df7]. The patent number was not found. Design around: Hook Lab will use learned models trained on outcome labels (ECR), will not build a hand made cortex style saliency pipeline, and will not use "biological" or "brain" claims.
* **Opus Clip.** No patent found in a limited search; an unverified Justia hit is not relied on. Proprietary: ClipAnything, the LLM judge pipeline and the score rubric [opus1] [opus3]. Design around: Hook Lab's score is not an LLM rubric at all (ADR 0001).
* **Neurons.** Patents not found. Proprietary asset: eye tracking data from over 20,000 participants [neur2]. Design around: no eye tracking data or attention heatmaps; labels come from aggregate watch behaviour.
* **Vidmob.** Claims "dozens of proprietary models" and human reinforced tagging [vm1]; patent search found nothing usable. Design around: Hook Lab's checklist (S9) uses its own labelled effect sizes, not guideline tag libraries.
* **Pencil.** The method is public: nearest similar past ads and their real CTRs, with a minimum data gate [pe1]; no patent found. Design around: Hook Lab calibrates its own retention model per creator with conformal intervals (S7) rather than CTR neighbours in ad accounts.
* **Higgsfield.** Proprietary and unexplained [higgs1]. Design around: no brain region vocabulary; every output links to timestamped evidence.
* **Outlier and ad libraries** (vidIQ, 1of10, Sandcastles, Foreplay, Motion) are proprietary data assets [vidiq1] [oneof1] [sand1] [fp1] [mo1]. Hook Lab will not build such a library from other people's posts.
* **Meta** delivery and ranking models are proprietary [me1]; no patents checked.
* **Hook Lab's own data risk.** SnapUGC has no license file, no terms and no statement on commercial use; the CC BY-NC-SA icon on arXiv covers the paper text, not the videos or labels [snapgh] [snapreadme] [snapabs]. Treat as all rights reserved until the authors confirm terms (see `docs/DATA_CARD.md` in M3).
* **Before launch:** none of these searches was a freedom to operate review. Run one before public launch, starting with Google Patents and the UK IPO for assignee "Queen Mary University of London" [df2].

## 8. Platform native metrics

| Platform | Metric | Definition | Where shown | Official API exposure | Source |
|---|---|---|---|---|---|
| YouTube Shorts | Shown in feed | Times the Short was shown in the Shorts feed | Studio analytics for a Short | Not found in the Analytics API docs read | [pl1] |
| YouTube Shorts | Viewed vs swiped away ("stayed to watch") | Share of feed impressions where the viewer chose to watch | Studio, Engagement tab | Not found in API metrics, dimensions or revision history; views versus engagedViews is only a proxy [ytmetrics] | [pl3] [pl4] [pl2] |
| YouTube Shorts | Views and engaged views | Since March 31, 2025 views count every start or replay; engagedViews carries the old Shorts method since April 2025 | Studio | Yes, `views` and `engagedViews` in all reports [ytmetrics] [ytrev] | [pl2] [ytrev] |
| YouTube | Audience retention, average view duration, average percentage viewed | Retention graph over the timeline; key moments only for videos of at least 60 seconds and 100 views, so usually not Shorts | Studio | Audience retention report: `elapsedVideoTimeRatio` (100 points) with `audienceWatchRatio`, `relativeRetentionPerformance`, `startedWatching`, `stoppedWatching`, `totalSegmentImpressions`; one video per request; Shorts support not stated [ytreports] [ytdims] | [pl5] [pl2] |
| Instagram Reels | Skip rate | Share of views skipped in the first 3 seconds; labelled estimated and in development; announced August 2025, replacing view rate | Reel Insights | Yes, `reels_skip_rate` [pl6] | [pl6] [pl7] |
| Instagram Reels | Retention chart | When viewers drop during playback | Reel Insights | Not found | [pl7] |
| Instagram Reels | Average and total watch time | Average time spent playing; total includes replays | Reel Insights | Yes, `ig_reels_avg_watch_time` [pl6] | [pl6] |
| Instagram Reels | Views and reach | Views are total plays (in development); reach is unique accounts (estimated); impressions deprecated for media created after July 2, 2024 | Reel Insights | Yes [pl6] | [pl6] |
| Instagram (ads) | 3 second video plays | Plays of at least 3 seconds | Ads Manager | Not checked | [pl10] |
| TikTok | Average watch time, watched full video, retention rate | Average duration watched; share who finished; share still watching over time | TikTok Studio | Not checked | [pl8] [pl9] |

What this means for the Prediction Ledger (F6):

* **No platform reports a 5 second number.** Hook Lab must derive it. For YouTube, read `audienceWatchRatio` at the `elapsedVideoTimeRatio` point nearest 5 seconds divided by the video's duration; the report has 100 equally spaced points, so points are 0.6 seconds apart on a 60 second Short [ytreports].
* **It is a different quantity from the training label.** ECR is the share of viewers who watched at least 5 seconds on Snapchat Spotlight, and the challenge release is rank normalised [snaphtml] [vquala]. `audienceWatchRatio` compares how often a portion was watched with total views [ytmetrics] and (inferred) can exceed 1 with rewatches. So the Ledger leads with Spearman correlation, which only needs the order to agree, and shows calibration plots with the mapping written next to them.
* **Denominators move.** Shorts views count every start since March 31, 2025 and co views join public counts from November 16, 2026 [ytrev]; Instagram labels its metrics estimated and in development [pl6]. Each Ledger row stores the metric names and the fetch date.
* **Thin data is normal.** Low traffic videos may return limited or no retention data [ytanon]; the Ledger shows "no data yet" instead of imputing.
* **Test before building on it.** The docs do not say whether the retention report works for Shorts; `creatorContentType` = `SHORTS` identifies Shorts in other reports but is not listed for the retention report [ytchannel] [ytdims]. Verify on a real Short at the start of M12.
* **Scopes.** Read only `yt-analytics.readonly` with `ids=channel==MINE` [ytchannel]; uploads listed through the Data API uploads playlist [ytchannels].
* **Instagram (stretch S6).** `reels_skip_rate` is a 3 second quantity, so the Ledger will show one minus the skip rate as a "3 second hold", never as the 5 second hold [pl6]. The retention chart was not found in the API.
* **TikTok.** API exposure not checked; out of scope until it is.

## Sources

Every label above links to the URL below, copied exactly from `docs/research/raw/`. In rendered Markdown these definitions are hidden and each label is a clickable link; read this file raw to see the list.

[opus1]: https://www.opus.pro/pricing
[opus2]: https://help.opus.pro/docs/article/virality-score
[opus3]: https://medium.com/opus-engineering/a-scalable-llm-as-a-judge-framework-for-video-quality-evaluation-74612034bd1e
[opus5]: https://www.trustpilot.com/review/opus.pro
[opus6]: https://www.datastudios.org/post/opus-clip-clipanything-video-repurposing-virality-scoring-and-pricing
[opus7]: https://www.reddit.com/r/podcasting/comments/14zzbpk/how_do_yall_feel_about_opus_clips/
[opushindi]: https://help.opus.pro/docs/article/does-opusclip-support-hindi
[opusloop]: https://loopdesk.ai/blog/is-opus-clip-worth-it
[opusapi]: https://www.opus.pro/blog/multi-language-captions-api
[opuscast]: https://www.castmagic.io/es/software-reviews/opus-clip
[opussqwart]: https://sqwart.com/opus-clip-alternative
[viz1]: https://vizard.ai/pricing
[viz2]: https://sqwart.com/vizard-alternative
[viz3]: https://www.content24.ai/blog/vizard-ai
[viz4]: https://www.g2.com/products/vizard-corp-vizard/reviews
[viz5]: https://vizard.ai/api
[viz6]: https://klap.app/alternatives/vizard-ai
[klap1]: https://klap.app/pricing
[klap2]: https://klap.app/alternatives
[munch1]: https://www.getmunch.com/pricing
[munch2]: https://klap.app/alternatives/munch
[twoshort1]: https://www.2short.ai/pricing
[quso1]: https://quso.ai/pricing
[quso2]: https://quso.ai/products/virality-score
[quso3]: https://www.capterra.com/p/10016507/VidyoAI/pricing/
[higgs1]: https://higgsfield.ai/apps/virality-predictor
[higgs2]: https://www.blurstudio.ai/knowledge/higgsfield-virality-predictor
[higgs3]: https://crue.ch/journal/higgsfield-virality-checker
[ret1]: https://retensis.com/tools
[reelyze]: https://getreelyze.com/ai-reel-analyzer
[inflowave]: https://inflowave.io/tools/video-predictor
[promy]: https://promy.io/tools
[captainhook]: https://captain-hook.ai/video-analyzer
[sub1]: https://www.submagic.co/pricing
[sub2]: https://www.submagic.co/auto-subtitle-generator/hindi
[sub3]: https://www.submagic.co/features/magic-clips
[sub3b]: https://www.submagic.co/
[sub4]: https://www.rareconnections.io/submagic-review
[sub5]: https://www.trustpilot.com/review/submagic.co
[sub5b]: https://uk.trustpilot.com/review/submagic.co?page=4
[sub6]: https://www.reddit.com/r/ContentCreators/comments/1lut0h4/legit_submagic_review/
[sub7]: https://www.g2.com/products/submagic/reviews
[capt1]: https://captions.ai/pricing
[capt2]: https://techcrunch.com/2025/09/04/captions-rebrands-as-mirage-expands-beyond-creator-tools-to-ai-video-research/
[capt3]: https://captions.ai/blog/introducing-mirage-the-future-video-starts-now
[cc1]: https://article.capcut.com/pricing
[cc2]: https://aistackguides.com/blog/capcut-pricing-2026
[cc3]: https://flexialabs.com/en/ai-video-providers/capcut
[cc4]: https://www.rfp.wiki/design-multimedia/media-entertainment/video-editing-software/capcut/descript
[cc5]: https://www.reddit.com/r/IndianTeenagers/comments/1i8wkaq/auto_caption_generator_app_for_a_beginner/
[desc1]: https://www.descript.com/pricing
[veed1]: https://www.veed.io/pricing
[veed2]: https://www.veed.io/tools/auto-subtitle-generator-online/hindi-subtitles
[veed3]: https://www.veed.io/tools/auto-subtitle-generator-online
[vidiq1]: https://vidiq.com/pricing
[vidiq2]: https://vidiq.com/features/clipping/
[vidiq3]: https://support.vidiq.com/en/articles/11519169-clipping
[vidiq4]: https://support.vidiq.com/en/articles/8017871-ai-coach
[vidiq5]: https://vidiq.com/features/script-writer/
[vidiq6]: https://www.trustpilot.com/review/vidiq.com?page=3
[vidiq7]: https://www.trustpilot.com/review/vidiq.com?page=9
[vidiq8]: https://www.g2.com/sellers/vidiq
[tb1]: https://www.tubebuddy.com/pricing
[tb2]: https://www.tubebuddy.com/tools/ai-tools
[tb3]: https://www.tubebuddy.com/thumbnail-analyzer-title-generator/
[tb4]: https://www.tubebuddy.com/tools/youtube-thumbnail-test
[tb5]: https://www.trustpilot.com/review/www.tubebuddy.com
[tb6]: https://www.g2.com/products/tubebuddy/reviews
[tb7]: https://www.capterra.com/p/172520/TubeBuddy/reviews/
[tb8]: https://1of10.com/blog/tubebuddy-pricing-review/
[tb9]: https://outlierkit.com/resources/tubebuddy-pricing/
[tb10]: https://www.activepieces.com/blog/how-much-does-tubebuddy-cost-2026-pricing-guide
[tb11]: https://www.reddit.com/r/NewTubers/comments/1p61bhx/tubebuddy_opinions_good_for_new_youtubers/
[spot1]: https://www.tubefilter.com/2025/10/22/spotter-studio-shutdown-layoffs/
[spot2]: https://www.spotter.com/
[oneof1]: https://1of10.com/
[oneof2]: https://1of10.com/about
[oneof3]: https://1of10.com/blog/1of10-review/
[oneof4]: https://pikzels.com/blog/1of10-reviews
[oneof5]: https://www.trustpilot.com/review/1of10.com
[oneof6]: https://www.reddit.com/r/ColinAndSamir/comments/1ay0ia2/heads_up_1of10com_is_a_waste_of_time_and_money/
[oneof7]: https://1of10.com/video-editor
[sand1]: https://sandcastles.ai/
[sand2]: https://retrend.io/en/guides/sandcastles-review
[sand3]: https://ecom-tools.de/en/sandcastles-ai/
[sand4]: https://runwaveai.com/guides/sandcastles-ai-review/
[vh1]: https://viralhooks.ai/
[hookly]: https://hookly-app.com/
[hooklyios]: https://apps.apple.com/us/app/hookly-ai-hook-generator/id6757116618
[jupitrr]: https://jupitrr.com/best/ai-hook-generators
[framecompose]: https://www.framecompose.com/tools/hook-generator
[heygen]: https://www.heygen.com/blog/best-ai-hook-generators-video-ads
[wayin]: https://wayin.ai/tools/ai-hook-generator/
[df1]: https://dragonflyai.co/our-science
[df2]: https://dragonflyai.co/faqs
[df3]: https://dragonflyai.co/resources/blog/ai-powered-creative-testing-vs-traditional-eye-tracking
[df5]: https://www.cbinsights.com/company/dragonfly-ai
[df6]: https://brainsuite.ai/en/resources/is-your-creative-analysis-tool-actually-reading-your-ads-an-investigation-into-what-your-attention-prediction-software-isnt-telling-you/
[df7]: https://www.qmul.ac.uk/research/faculties-and-research-centres/science-and-engineering/impact/commercialising-your-research-/why-commercialise/dragonfly-ai/
[df8]: https://dragonflyai.co/pricing
[neur1]: https://www.neuronsinc.com/neurons-ai
[neur2]: https://knowledge.neuronsinc.com/how-neurons-attention-prediction
[neur3]: https://www.neuronsinc.com/visualeyes-predict
[neur4]: https://techfundingnews.com/customer-behaviour-predicting-ai-used-by-facebook-and-tiktok-neurons-acquires-its-competitors/
[neur5]: https://www.neuronsinc.com/pricing
[neur7]: https://www.g2.com/products/neurons/reviews
[atin1]: https://attentioninsight.com/technology/
[atin2]: https://attentioninsight.com/billing-plans/
[atin3]: https://www.g2.com/products/attention-insight/reviews
[atin4]: https://www.capterra.com/p/184334/Attention-Insight/reviews/
[atin5]: https://www.trustpilot.com/review/www.attentioninsight.com
[hp1]: https://attentioninsight.com/attention-insight-vs-hippoc-ai/
[hp2]: https://digital.hec.ca/en/blog/hippoc-ad-visuals-campaign-ai-solution/
[mo1]: https://motionapp.com/pricing
[mo2]: https://www.g2.com/products/motion-2025-12-21/reviews?qs=pros-and-cons
[fp1]: https://www.foreplay.co/pricing
[fp2]: https://www.g2.com/products/foreplay/reviews?qs=pros-and-cons
[me1]: https://www.facebook.com/business/ads/meta-advantage-plus/creative
[me2]: https://business.meta.com/news/advertising-week-new-york-2026/
[me3]: https://starti.ai/news/meta-advantage-creative-enhancements-what-each-one-changes
[me4]: https://ppc.land/reis-ai-bike-ad-fiasco-reveals-a-meta-auto-enrollment-setting-brands-missed/
[me5]: https://www.thekeyword.co/news/meta-commercial-terms-ai-liability
[ed1]: https://www.youtube.com/watch?v=ZBT8ZM1sbWY
[ed2]: https://www.facebook.com/fb-answers/which-is-the-best-auto-caption-video-app-for-indian-creators/
[ac1]: https://www.adcreative.ai/creative-scoring
[ac2]: https://www.hellyeahai.com/blog/adcreative-ai-pricing
[ac3]: https://promer.ai/blog/adcreative-ai-review
[ac4]: https://www.trustpilot.com/review/adcreative.ai
[ac5]: https://www.g2.com/products/adcreative-ai/reviews
[ac6]: https://superapp.dev/blog/adcreative-ai-pricing
[vm1]: https://www.businesswire.com/news/home/20260930743099/en/New-Study-from-Kroger-Vidmob-and-MMA-Global-Finds-Predictive-Creative-Scoring-Can-Forecast-E-commerce-Conversion
[vm2]: https://vidblog.vidmob.com/case-studies/predictive-creative-scoring-kroger
[vm3]: https://vidmob.com/pricing
[vm4]: https://vidmob.com/creative-scoring
[vm5]: https://help.vidmob.com/en/articles/6519983-what-guidelines-are-available-for-creative-scoring
[pe1]: https://help.trypencil.com/en/articles/9669079-how-does-the-media-performance-score-work
[pe2]: https://trypencil.com/pricing
[pe3]: https://botapolis.com/tools/pencil
[pe4]: https://superscale.ai/alternatives/pencil/pricing
[pe5]: https://adlibrary.com/posts/pencil-ai-review-2026
[pe6]: https://thebrandtechgroup.com/bcg-and-pencil-join-forces-to-scale-ai-adoption-in-marketing/
[iv1]: https://invideo.io/pricing/
[iv2]: https://invideo.io/faq/which-invideo-pricing-plan-is-best-for-ai-video-creators/
[iv3]: https://www.fahimai.com/invideo
[va1]: https://www.vadoo.tv/pricing-vadoo-ai
[va2]: https://www.vadoo.tv/pricing
[va3]: https://vidrush.ai/apps/vadoo
[va4]: https://www.vadoo.tv/free-ai-video-generator
[ga1]: https://tracxn.com/d/companies/ganai/__e9YeY2ZGUWNbe3kvUGBGAWI9XDCZsvIYRCrumVs8ykc
[ga2]: https://m.economictimes.com/tech/funding/ai-video-startup-gan-ai-raises-5-25-million/articleshow/100454996.cms
[ga3]: https://enterpriseai.economictimes.indiatimes.com/news/industry/gnaniai-secures-10-million-in-funding-to-boost-global-expansion-and-ai-capabilities/129925935
[sa1]: https://www.sarvam.ai/models
[sa2]: https://www.sarvam.ai/
[sa3]: https://en.wikipedia.org/wiki/Sarvam_AI
[sa4]: https://www.sarvam.ai/apis/speech-to-text
[sa5]: https://www.sarvam.ai/blogs/bulbul-v3
[sasaaras]: https://docs.sarvam.ai/api/api-guides-tutorials/models/saaras
[saprice]: https://www.sarvam.ai/api-pricing
[hc1]: https://www.videocaptions.ai/blog/best-hinglish-caption-apps
[hc2]: https://www.reddit.com/r/indianyoutubers/comments/1s8rbow/built_an_ai_caption_tool_with_proper_hinglish/
[hc3]: https://www.reddit.com/r/indianyoutubers/comments/1re6roe/i_kept_getting_stuck_writing_video_captions_for/
[hc4]: https://www.reddit.com/r/premiere/comments/1o5ifqq/hinglish_captions_indian_editors_how_do_you_do_it/
[hc5]: https://www.facebook.com/fb-answers/which-is-the-best-auto-caption-video-app-for-indian-creators/
[hc6]: https://www.instagram.com/popular/best-app-for-hinglish-captions/
[hc8]: https://www.reddit.com/r/SideProject/comments/1s8qwmm/i_built_a_caption_tool_that_actually_gets/
[pl1]: https://support.google.com/youtube/thread/467247435/recent-shorts-not-being-shown-in-the-shorts-feed?hl=en
[pl2]: https://conthunt.app/blog/youtube-shorts-analytics
[pl3]: https://www.youtube.com/watch?v=15zBy8hbPeI
[pl4]: https://www.reddit.com/r/youtubers/comments/11o1lk0/whats_a_good_viewed_vs_swipedaway_rate_on_youtube/
[pl5]: https://support.google.com/youtube/answer/9314415
[pl6]: https://developers.facebook.com/docs/instagram-platform/reference/instagram-media/insights
[pl7]: https://www.socialmediatoday.com/news/instagram-adds-retention-insights-reels/758464/
[pl8]: https://www.tiktok.com/creator-academy/en/article/tool-analytics-intro
[pl9]: https://sproutsocial.com/insights/tiktok-metrics/
[pl10]: https://blog.hootsuite.com/social-video-metrics/
[snapgh]: https://github.com/dasongli1/SnapUGC_Engagement
[snapreadme]: https://github.com/dasongli1/SnapUGC_Engagement/blob/main/dataset/readme.md
[snapabs]: https://arxiv.org/abs/2410.00289
[snappdf]: https://arxiv.org/pdf/2410.00289
[snaphtml]: https://arxiv.org/html/2410.00289v1
[vquala]: https://arxiv.org/abs/2509.02969
[lmmevqa]: https://arxiv.org/abs/2508.02516
[ytreports]: https://developers.google.com/youtube/analytics/channel_reports#audience-retention-reports
[ytchannel]: https://developers.google.com/youtube/analytics/channel_reports
[ytdims]: https://developers.google.com/youtube/analytics/dimensions
[ytmetrics]: https://developers.google.com/youtube/analytics/metrics
[ytrev]: https://developers.google.com/youtube/reporting/revision_history
[ytanon]: https://developers.google.com/youtube/analytics/data_model#data-anonymization
[ytchannels]: https://developers.google.com/youtube/data/reference/rest/v3/channels
