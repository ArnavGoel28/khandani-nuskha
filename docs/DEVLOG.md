# Dev log

Every request, decision and change made while building Khandani Nuskha (working name: Andaaz Se) for Winter Hacks 2026
(WeMakeDevs × AWS Builder Center, 17–20 Dec 2026). Built solo, pairing with Claude Code:
the ideas and every decision were the builder's; Claude Code proposed and wrote the technology.

Ground rule set on day one: *ideas are ours, technology is Claude's; stand out on UI and graphics;
use the same technology as everyone but spend the most care on cost and latency.*

---

## 1. Research and choosing what to build (17–18 Dec)

- **Asked:** research Winter Hacks, pick a track, plan something to put on GitHub by the 20 Dec deadline.
- **Found:** the rules that can disqualify an entry: git history must start after 17 Dec 8 AM IST; a
  public repo; a demo video under 3:00 with AWS visible on screen; a writeup naming the AI tools used;
  credit for anything we didn't make. Notes: [RESEARCH.md](RESEARCH.md).
- **Asked:** "make something crazier"; then reviewed the organisers' idea list.
- **Decided:** build **Andaaz Se**: turn a home-cooking video into a recipe a first-time cook can follow.
  The hard part: lining up what the cook *says* ("thoda sa", "jab tak rang na badle") with what she
  *does* at that moment.
- **Footage:** no Creative Commons video existed, so the demo uses Nisha Madhulika's public
  gajar ka halwa video (https://youtu.be/LKzDV94y4p4), credited in the README. The video is never committed.
- **Plan:** [PLAN.md](PLAN.md).

## 2. Architecture (cost and latency first)

- Upload straight from the browser to S3 with a presigned POST (no video through Lambda).
- **Amazon Transcribe** (Hindi + English, word timestamps).
- **Cue finder in plain code**, not a model: finds the vague words and the moments to look at.
- The **browser** grabs video frames at those moments, so only a few small JPEGs reach AWS.
- **Amazon Nova Lite on Bedrock** looks only at those frames and answers from fixed choices.
- **Quantity table in plain code** turns "a ladle, half full" into an amount.
- **Number checker:** flags any figure the cook never said and we never measured.
- Lambda (ARM64, Function URL), S3, CloudFront; deployed with SAM. Kill switch: `DISABLED=1`.
- Checked: Nova Lite answers in ap-south-1 through the APAC inference profile (469 ms, 11 tokens).

## 3. The diary look

- **Asked:** nostalgic background music and graphics that *feel* nostalgic; fix "Failed to fetch" on upload.
- **Decided:** "Diary + colour bloom": an old cloth-bound recipe diary whose photos come back from sepia
  into colour; music composed live in the browser (tanpura drone and santoor in Raag Bhupali, with
  radio crackle), so there are no audio files to licence.
- "Failed to fetch": expected locally (no backend until deployed); the message now says so.

## 4. Diary behaviour

- **Asked:** fix the margin alignment; after the cover flips, show the page directly; no scrolling,
  carry on to the next page instead; keep many recipes.
- **Done:** padding tied to the margin line; the cover is page 0 of the book; content is measured and
  split across pages (a heading never ends a page); recipes are saved in the browser (IndexedDB) and
  listed on a contents page.
- **Asked:** jumping from the contents should flip through the pages in between, smooth "like MacBook
  gestures: soft, smooth, fast and slow in sync".
- **Done:** spring timing, drag and two-finger trackpad swipes that follow the hand.
- **Asked:** sample recipes to try everything with.
- **Done:** three made-up sample recipes, clearly labelled "sample", with drawn pictures.

## 5. Page turns, sound and navigation

- **Asked:** a page-flip sound; a way back to the contents from a recipe; a more realistic, curved,
  physics-based page turn.
- **Done:** the turning page is drawn as a chain of thin strips that bend into a rolling curl, with
  shading, the paper's back and a cast shadow; a damped spring moves it (a drag hands its speed to
  the spring); a red सूची ribbon and a contents button lead back.
- **Asked (answered):** real recipes show real snapshots from the video at the moments she used a vague
  word; the drawn pictures are only in the samples.
- **Asked:** the sound should be soothing, not sharp; several pages should turn *together*, not curl one
  by one; tap the right half to go forward and the left half to go back; very fast taps must not hang.
- **Done:** softer sound; a jump turns pages as one fanned stack; taps by side; taps faster than 0.35 s
  (or while a page is still moving) get a light flat turn instead of the curl.
- **Asked:** every animation under 1 second however big the diary grows; the sound should be crisp; drop
  the "searching" animation and land straight on the recipe.
- **Done:** a jump always takes about 0.9 s: the lag between pages shrinks as the stack grows, and past
  12 pages only the 6 leaving and 6 arriving are drawn moving. Measured: 0.72–0.95 s for every turn,
  including a 120-page jump. Sound: a soft body, a bright swish, faint rustles and a clean landing tap,
  every part faded in and out so nothing clicks.

## 6. Shipping

- **Asked:** record all of this, commit each change separately, push to a public GitHub repo, deploy to AWS.

- **First deploy failed:** new AWS accounts can run 10 Lambda functions at once and may not reserve any
  of them; the template reserved 5 as a cost cap. Removed it: the account limit already caps spend,
  and `DISABLED=1` switches the API off. Nothing was billed; the failed stack rolled back empty.

## 7. New name

- **Asked:** a nostalgic, deeply rooted Hindi/Hinglish name, changed in the app, GitHub and AWS.
- **Decided:** **Khandani Nuskha** (ख़ानदानी नुस्ख़ा): the family recipe, handed down and never written.
  Renamed the app, the repo (`khandani-nuskha`) and the AWS stack. "Andaaz" stays where it names the
  idea of cooking by feel, and as a cue phrase cooks really say ("andaaz se").

## 8. Live

- Deployed with SAM to ap-south-1 as stack `khandani-nuskha`: https://dnglaenyg4lfi.cloudfront.net
- Smoke-tested: the site loads through CloudFront; the API issues an upload slot (1.9 s cold start)
  (CORS allows any origin: `AllowOrigins: ["*"]`, and the API has no auth); an unknown recipe returns 404. The empty failed `andaaz-se` stack was deleted.
- Not yet tested: the full pipeline (Transcribe + Nova) on a real video.

### Note on the commit history
The code was written in one working session before the first commit. The commits split that work by
feature, in the order it was built; their timestamps are the real times of committing, not backdated.
