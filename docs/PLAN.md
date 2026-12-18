> Written on 18 Dec 2026, before the demo footage was chosen. "Riya" and "dadi" are an imagined user, not real people. The demo uses Nisha Madhulika's public YouTube video (credited in the README); we do not present her as anyone's dadi.

# Khandani Nuskha: build plan (written under the working name "Andaaz Se")

**Approved 18 Dec:** building solo; Recipe register look; the speech-decides-where-to-look approach. Footage will come from YouTube (licence rules in section 5).

Deadline: **Sun 20 Dec, midnight IST.** Internal target: submitted by **10 PM**, leaving 2 hours of buffer.

---

## 1. The story (in the winners' pattern)

**The person and the moment.** Riya is 20 and living in a hostel. It's her first winter away from home. She wants to make her dadi's gajar ka halwa, but dadi's recipe was never written down: *"thoda sa ghee, jab tak rang na badle, phir doodh."* ("A little ghee, until the colour changes, then the milk.")

**The one answer.** One recording of dadi cooking becomes a recipe Riya can follow. Every vague cue is tied to the exact moment in the video where dadi did it.

**The tagline (draft).** *"Her recipe was never written down. It was in her hands."*

**The hard part (the organisers' words).** Lining up what she says with what she does, especially when "thoda sa" comes with a gesture the microphone can't capture.

---

## 2. The core idea: let speech decide where the camera looks

Most teams will send the whole video to a model and ask for a recipe. That approach is slow, expensive, and vague at exactly the moments that matter.

We do it the other way round:

1. **Transcribe** the audio in Hindi and English, with a timestamp on every word.
2. **The code finds the vague moments.** A fixed list of andaaz words (*thoda sa, chutki, mutthi bhar, itna, bas, jab tak, halka sa, katori*) gives us exact timestamps such as "thoda sa at 3:42.1".
3. **The browser grabs sharp frames at those moments** from the video already on the user's phone or laptop. There's no server-side video processing.
4. **The vision model looks only at those frames**, about 30 images instead of 15 minutes of footage. It answers narrow questions: "Which vessel or hand gesture is this? How full is the spoon?"
5. **The code decides the quantity.** A fixed table maps each gesture or vessel to a range (chutki is about ⅛ tsp; katori is about 150 ml). The AI only identifies what's in the frame.
6. **The code also decides the visual cues.** When she says "jab tak rang na badle" ("until the colour changes"), we sample the pan's colour from frames across that step. The recipe card shows a real **colour bar** that ends at "stop at this colour".

**Why this wins:** it's cheaper, faster and more honest. Every quantity shows where it came from (the frame and the second) and how sure we are. It's the "code decides, AI only words" pattern that won before, applied to the organisers' own stated hard part.

---

## 3. What the user sees

1. **Upload.** Pick the video. It uploads directly to S3 (no server in between), and a progress view shows what's happening: "Listening to her… Finding the andaaz moments… Looking closely…"
2. **The recipe card**, made of:
   - Ingredients with *estimated* quantities. Each one is tappable to show the frame it came from and dadi's own voice clip saying it.
   - Steps, each with a short clip or still from the exact moment.
   - The **colour bar** for steps like "cook until…".
   - Labels that are honest: "Heard clearly", "Estimated from her hand at 3:42", "Couldn't see: confirm with dadi".
3. **Share link.** The finished recipe is one static page that anyone in the family can open instantly.

**Not building:** a hands-free cooking mode, accounts, a recipe library, editing, or multiple dishes. *One recording becomes one recipe that works.*

---

## 4. Technology (my side, for your review)

| Piece | Choice | Why (cost and speed) |
|---|---|---|
| Frontend | Static site on **S3 + CloudFront** | Fast from the edge, and costs almost nothing |
| Upload | **S3 presigned PUT** straight from the browser | No server handles the video bytes |
| Speech | **Amazon Transcribe**, batch job, Hindi with multi-language identification (Hindi and English, for Hinglish) | Confirmed: Hindi is supported in batch mode, and language identification handles mixed Hindi and English |
| Cue finder | Plain code in **Lambda (ARM)** | Deterministic and free to run; no model call |
| Frames | Browser `<video>` + canvas at the cue timestamps | Zero server cost; full-resolution frames |
| Vision | **Amazon Nova Lite** on Bedrock, given images only | Narrow questions over about 30 frames instead of about 276k tokens for a full 16-minute video (AWS docs: Nova samples video at 1 fps and squashes it to 672×672, too coarse for a pinch of salt) |
| Recipe wording | Nova Lite, one call, given the structured facts | AI only words it; quantities come from code |
| Storage | **DynamoDB** (job status) and the **S3 recipe JSON** | On-demand, so an idle app costs nothing |
| Function calls | **Lambda Function URLs** (no API Gateway) | Fewer hops and no API Gateway charge |
| Infrastructure as code | **AWS SAM** | One-command deploy; it's also on the organisers' list |

**What we'll measure and publish in the README and video:** cost per recipe in ₹, time from upload to recipe, and frames sent to the model compared with a full-video approach.

**Not using:** a Strands agent loop. A fixed pipeline makes fewer model calls and is easier to predict. (Strands is suggested by the organisers but not required. If you want it visible, we can use it for one bounded "ask dadi's recipe a question" feature later.)

**Still to check:** whether Nova Lite is available in the Mumbai region (ap-south-1) or needs cross-region inference, current Transcribe and Nova pricing, and the free-tier coverage on your AWS account.

---

## 5. Critical path: the recording

Everything depends on **one real recording** of someone cooking. Without it, there's no demo.

- **Who:** dadi, nani, mom, or any elder who cooks *by andaaz*.
- **What:** a winter dish, ideally gajar ka halwa (the organisers' example, so judges recognise it instantly). Any dish your family really makes is fine, though; authenticity wins.
- **How:** phone held horizontally on a stand, the stove and her hands in frame, 8–15 minutes. Ask her to talk as she cooks.
- **Consent:** her permission to appear in a public video and repo. We blur nothing, so ask her first.
- **When:** **Saturday morning at the latest.** Before then I'll build and test on a short stand-in clip.

**Decision: footage from YouTube.** Licence rules, since the rulebook says anything you didn't make needs a credit *and* a licence that allows its use:
- Filter YouTube search to **Creative Commons** (Filters → Features → Creative Commons). Those videos are CC BY, so they're free to reuse with credit.
- **Final call (yours):** use a YouTube video and credit the creator in the README. No permission request and no filming of our own. Try the Creative Commons filter first, since it costs a minute and removes the risk. If nothing fits, use a regular video and accept the risk.
- **Never commit the video file to the repo.** Link to the source and credit the creator in the README and the video.
- In the demo video, show only the short moments the app highlights, not long stretches of their footage.
- Check for: Hindi or Hinglish narration, hands visible, and vague measures said out loud.

---

## 6. Schedule

| When | Work |
|---|---|
| **Fri night (18th)** | Approve the plan. Set up the AWS account and Bedrock model access. Create a fresh repo (first commit after the start time). Upload → Transcribe working end to end |
| **Sat morning (19th)** | Record the real cooking video. Build the cue finder, frame capture and Nova calls |
| **Sat evening** | Recipe JSON and the recipe card UI, plus the colour bar and voice clips |
| **Sun morning (20th)** | Deploy with SAM and CloudFront. Add honesty labels and the cost and latency measurements. Write the README |
| **Sun 4–8 PM** | Script and record the video (under 3:00), upload it to YouTube unlisted, and test it signed out |
| **Sun 8–10 PM** | Writeup (listing the AI tools used), submit, and verify student status on Builder Center |

---

## 7. The demo video (draft beats, under 3:00)
1. **0:00–0:20:** Dadi cooking in her real kitchen. "Thoda sa ghee…" Caption: *her recipe was never written down.*
2. **0:20–0:45:** Riya fails using an internet recipe. "How much is thoda sa?"
3. **0:45–1:50:** Upload, then the andaaz moments light up on the timeline, then the frame zooms on her hand, then "~1 tsp (from her hand at 3:42)", then the colour bar ends at "stop here".
4. **1:50–2:30:** Where AWS fits: an architecture diagram, plus the numbers (₹ per recipe, seconds, frames vs full video).
5. **2:30–2:55:** Riya's halwa next to dadi's. "Andaaz se."
