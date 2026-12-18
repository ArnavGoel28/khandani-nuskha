# Winter Hacks 2026: research brief

Compiled 18 Dec 2026. Sources: wemakedevs.org/aws (tour page, rules, Winter, First Commit, Environmental Hacks, both winners pages), the Env Hacks recap on AWS Builder Center, and the GitHub READMEs and demo videos of past winners.

---

## Part 1: The event

| | |
|---|---|
| Organiser | WeMakeDevs, with AWS Builder Center (Bharat Builds Tour, event 03 of 3) |
| Dates | Thu 17 Dec, 8 AM IST, to **Sun 20 Dec, midnight IST** (the form closes, and nothing is accepted after it) |
| Format | Fully online; university students in India, 18 or older; teams of 1–4, free |
| Theme | **Winter and the festive season.** "Make winter easier for someone or bring a little festive cheer." An app, agent, tool or **game** all fit |
| Tracks | **None.** One theme and one prize board. (First Commit had Ship It / Build It / Best UI; Env Hacks had Air / Heat and Water / Waste and Energy) |
| Prizes | 1st: $3,000 in AWS credits. 2nd–8th: $1,000 each in AWS credits. Certificate for everyone who submits, and top projects featured in the wrap-up blog. *No cash this time, unlike the ₹2 lakh at earlier events* |
| Main prize | Up to 10 fast-track Amazon interviews (6-month internship or full-time) for students graduating in **2027 or 2028**. This is separate from prizes: winning doesn't guarantee one, and losing doesn't rule one out |

### Judging (the same five criteria at every event)
1. **Idea and impact.** Who is it for, and why would they use it *this season*? What does it help them do, or what makes it fun to play or share?
2. **Built on AWS.** Using AWS open source or AWS services is *mandatory to win a prize*.
3. **Design and usability.** Would someone who isn't on your team know what to do with it?
4. **Execution.** "Does it work? Not perfect, not polished. Working. One feature that runs beats five that almost do."
5. **Demo video.** Under 3 minutes. It's all the judges see; there's no live demo.

"We judge what you built, not what you spent." Local projects and deployed projects are scored with the same care.

### The rules that could disqualify you
- **Build only after the clock starts.** An old project doesn't count, even rewritten. *A repository whose git history doesn't match the event dates disqualifies the whole team.* So the first commit must come after 17 Dec, 8 AM.
- **The video must show AWS.** Mentioning AWS only in the writeup isn't enough.
- **The submission has three parts:** a public repo; a **YouTube** video under 3:00, set to public or unlisted (check that it opens in a signed-out browser); and a short writeup covering the problem, the build, and where AWS fits.
- **List the AI coding tools you used** in the writeup. Using them is allowed.
- **Credit anything you didn't write**, and only use it if its licence allows.
- **If the video doesn't show a feature, it doesn't count.** The same goes for features that exist only in the writeup.
- One submission per team, and one team per person. Every member registers with their own account.
- **Student verification on AWS Builder Center is mandatory**, before or after you submit. For the fast-track interview, it must be correct *before the hackathon you enter*. Also add a profile picture and a bio.
- Scores aren't published, and the panel's decision is final.

### Resources
- New AWS accounts get up to $200 in free credits, and you can request more through the form on the event page.
- Free 8-hour AWS sandboxes, workshops, Discord (discord.gg/wemakedevs), and the WeMakeDevs space on Builder Center.
- **AWS open-source tools that need no account:** Strands Agents, PartyRock, SAM CLI, LocalStack, Finch, EKS Anywhere, Firecracker, Corretto, OpenSearch, Cedar.
- **Cloud services listed:** Lambda, API Gateway, EC2, Lightsail, Amplify, ECS/Fargate, S3, DynamoDB, RDS, Cognito, SageMaker AI.

### The six suggested ideas (most entrants will build these, so we avoid them)
Fog Mode (train connections), Shaadi Seating Solver, Clear Air Window (smog and cricket practice), Andaaz Se (dadi's recipe from a video), Blanket Run (donation logistics), Secret Santa, Sorted. Each one has a stated "hard part", which tells us **the judges want one hard problem solved, named in plain words.**

---

## Part 2: The past winners (14 projects)

### First Commit (Sept, open theme, 13,659 registered)
| Prize | Project | What it is | Notable |
|---|---|---|---|
| 1st, Ship It | **Suraksha** | An agentic companion for an aging parent: Galaxy Watch, a voice tablet in Hindi or Hinglish, and alerts to family only when something is wrong | "Most days, Suraksha says nothing at all. That's the point." Uses Bedrock, Step Functions, EventBridge, Polly, Transcribe and Cedar for consent |
| 2nd, Build It | **Beacon Night Shift** (solo) | An on-call agent that fixes a 3 AM incident only after your **spoken** approval | A "judge this in 90 seconds" box. It refuses "yes, do it" and needs the exact phrase. Latency is measured, not claimed. Runs on a Lambda Function URL |
| 3rd, Best UI | **CampusEvac** | A real-time **multiplayer fire-drill game** with two synced views (evacuee and warden) and health and oxygen meters | AppSync Events at about 10 Hz, CDK, SES email report. *The Best UI winner was a game.* Repo is now private |
| Runner-up | Magpie | An AI-native finance workspace | Design brief: "Black, white, and one flash of blue." The README admits its "honest status" |
| Runner-up | FreshTrace | A food-spoilage IoT sensor and cold-chain platform | Hardware plus kinetics models (Arrhenius) |
| Runner-up | Expressive Captions | Captions that render shouted or stretched Hinglish words visually, plus a voice editing agent | Transcribe, Bedrock, Rekognition |
| Runner-up | Factcade | An AI operations copilot for factories | Repo is now private |

### Environmental Hacks (Oct, 9,141 registered, 900+ projects, ~600 blogs)
| Prize | Project | What it is | Notable |
|---|---|---|---|
| Air winner | **The Vayu Project** (solo, built with Claude) | "Do we walk to school today?" **One answer for one place**, from the nearest air monitor | "It says when not to trust itself" (stale readings give no advice). "Code decides, AI only words." Includes an ESP32 room sensor and a **cost table with caps and a kill switch** ($0.0008 a question, idle about $4.50 a month). Static site on CloudFront |
| Heat and Water winner | **WristHeat** | Reads your own smartwatch and shows your heat strain as green, amber or red, with an alert to your supervisor | Has an "Honesty" section: "Research prototype, not a medical device" |
| Waste and Energy winner | **JunkSnap** | Photograph a dump, faces get blurred, it's mapped to the ward, MLA and MP, and a cited complaint letter is drafted | **Field-tested in Jodhpur.** Has a mock mode on fixtures. Uses Rekognition and Bedrock |
| Runner-up | Dhuaan | A weather forecast for stubble smoke, with Hindi and English Telegram alerts | A **replay of a real bad night** (31 Oct 2025) at a single URL |
| Runner-up | Teesri Shikayat (solo) | When three nearby homes report dirty water, warn everyone around them | Cites real BMC statistics and a **phone survey of 11 people**. "The model decides language; code decides actions" |
| Runner-up | Quench (solo) | A water control room for plastic-free events | **72 unit, 46 integration and 32 browser tests; load test of 500 taps in 30 s with 0 lost**; a cost section |
| Runner-up | ClearSky | A WhatsApp agent that books balers for paddy straw, plus a burn-risk radar | "Others measure the smoke. We remove the reason to light the fire." |

---

## Part 3: What winning projects have in common

These patterns repeat across nearly every winner. Treat them as the minimum standard, not as differentiators.

1. **One person, one moment, one sentence.** "8 am, the morning after Diwali, a parent deciding whether to walk to school." "It is 3 AM. Payments are failing." "Amma, 72, Bengaluru." The Winter brief asks for exactly this: *"Start with one person and one moment in their winter."*
2. **One answer instead of a dashboard.** Walk or stay in. Green, amber or red. Three complaints trigger one warning. The output is a decision someone can act on.
3. **Code decides and AI only words it.** At least three winners say this outright. The LLM never makes the decision; deterministic rules do, and AI turns them into language. Judges reward this kind of restraint.
4. **The project says what it can't do.** Sections called Honesty, Known limits, What's real and what's simulated, plus "it says when not to trust itself."
5. **Evidence from the real world.** A field test in Jodhpur, a replay of a real night, cited news statistics, a phone survey of 11 people, real public data.
6. **Judges can't fail to try it.** "Try it in two minutes, no AWS account." "Judge this in 90 seconds." A mock or replay mode, and one-command local runs.
7. **Numbers instead of adjectives.** Measured latency, cost per request, idle cost per month, test counts, load-test results.
8. **It reaches beyond the screen.** Four of 14 used hardware (a watch, an ESP32, a smartwatch, an IoT sensor). Three met people on WhatsApp or Telegram. Several used Hindi, Hinglish or Punjabi voice.
9. **Indian names with an English tagline.** Suraksha, Vayu, Dhuaan, Teesri Shikayat, each paired with a sharp line like "A weather forecast for smoke."
10. **A serverless AWS stack, deployed as code.** Lambda, DynamoDB, Step Functions, EventBridge, S3 with CloudFront, Bedrock or Nova, Polly and Transcribe, with SAM or CDK. Almost nobody used containers. Lambda Function URLs (no API Gateway) appeared in three.
11. **Solo builders win.** Vayu, Beacon, Teesri Shikayat and Quench were all one person. Vayu was solo *with Claude*.
12. **Most winners wrote a Builder Center blog post.** There's no blog prize this time, but it adds credibility.

### Where the field is still thin, and where we can stand out
- **Visual identity.** Apart from CampusEvac (a game) and Magpie (a strict palette), winners won on substance and their UIs were functional. A distinctive, memorable visual language is mostly unclaimed.
- **Games.** Only one winner was a game, and it took Best UI. The Winter brief invites games ("fun to play or share").
- **Proof of cost.** Only Vayu and Quench published cost numbers. A measured cost-and-latency table with caps would still stand out.
- **Joy.** Every winner so far solved a pain point. Winter is the first theme that rewards *delight* ("festive cheer"), and nobody has a track record there yet.

---

## Gaps in this research
- Not read: the submission form (it opens at check-in), Discord announcements, and the full text of the Builder Center blog posts.
- CampusEvac and Factcade repos are now private, so they were judged only from the listing and the CampusEvac video transcript.
- Vayu's video ran 3:12 and still won, but the rule says under 3:00. Don't test it.
