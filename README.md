# Khandani Nuskha · ख़ानदानी नुस्ख़ा

Her recipe was never written down. It was in her hands.

Khandani Nuskha turns a video of someone cooking by feel into a recipe a first-time cook can follow. It listens
for the vague words (*thoda sa*, *jab tak*, *itna*), looks closely at exactly those moments in the
video, and writes the recipe into an old diary, marking which amounts she said, which were estimated
from the video, and which it could not check.

Built for Winter Hacks 2026 (WeMakeDevs × AWS Builder Center). Full writeup coming; the build so far is
in [docs/DEVLOG.md](docs/DEVLOG.md) and the plan in [docs/PLAN.md](docs/PLAN.md).

## How it works on AWS

Browser → S3 (presigned upload) → Amazon Transcribe (Hindi + English word timings) → cue finder (plain
code) → the browser grabs frames at those moments → Amazon Nova Lite on Bedrock looks at only those
frames → quantity table and number checker (plain code) → recipe saved to S3. Lambda (ARM64) behind a
Function URL; the site is served from S3 through CloudFront; everything is deployed with AWS SAM.

## Run it

- Locally (the diary and sample recipes; no backend): `python -m http.server 5173 --directory web`
- Deploy (needs AWS CLI and SAM CLI, signed in): `bash scripts/deploy.sh`
- Tests: `python -m unittest discover -s tests`

## Credits

- Demo footage: **Nisha Madhulika**, *Gajar ka Halwa*, https://youtu.be/LKzDV94y4p4. Used to test and
  demonstrate; the video is not stored in this repository.
- Fonts: [Kalam](https://fonts.google.com/specimen/Kalam) and
  [Tiro Devanagari Hindi](https://fonts.google.com/specimen/Tiro+Devanagari+Hindi), SIL Open Font License, via Google Fonts.
- Music and sounds are synthesized in the browser; no recordings are used.
- Sample recipes in the diary are made-up data to show how it works.
- Built with Claude Code (Anthropic) as an AI pair programmer.
