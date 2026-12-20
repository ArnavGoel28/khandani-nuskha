# Khandani Nuskha · ख़ानदानी नुस्ख़ा

Her recipe was never written down. It was in her hands.

Khandani Nuskha turns a video of someone cooking by feel into a recipe a first-time cook can follow. It listens
for the vague words (*thoda sa*, *jab tak*, *itna*), looks closely at exactly those moments in the
video, and writes the recipe into an old diary, marking which amounts she said, which were estimated
from the video, and which it could not check.

Winter is when families cook sarson ka saag, gajar ka halwa and pinni the way the elders always have,
by feel, and when those recipes, never written down, are lost a little more each year. Khandani Nuskha
writes one down while the person who knows it is still cooking.

Built for Winter Hacks 2026 (WeMakeDevs × AWS Builder Center). Live: https://dnglaenyg4lfi.cloudfront.net ·
writeup: [docs/WRITEUP.md](docs/WRITEUP.md) · build log: [docs/DEVLOG.md](docs/DEVLOG.md).

## How it works on AWS

1. **In the browser:** the video never leaves the device. The page takes out only the sound, in 100-second
   parts, and decodes photos straight from the file with WebCodecs (so it keeps working in a background tab).
2. **Amazon S3:** the sound parts go up through presigned uploads, and are deleted within a day.
3. **Amazon Transcribe** (Hindi and English, even mixed in one sentence; all parts at once) gives each word with its time.
4. **Cue finder** (plain code) picks the moments that matter: *thoda sa*, *itna*, *jab tak golden na ho jaye*.
   The browser photographs only those moments.
5. **Amazon Nova Lite on Bedrock** looks at those few photos: which spoon, how full, what colour.
6. **One streamed Nova call** writes the whole recipe in the cook's own language; steps appear in the diary
   while it is still writing.
7. **Number checker** (plain code) marks every amount: *said in the video*, *estimated from the video*, or
   *couldn't verify*. It never lets the model invent a number she didn't say.

**AWS Lambda** (ARM64) behind a Function URL runs it; **Amazon Cognito** signs people in; **Amazon DynamoDB**
keeps the daily limits; the site is served from S3 through **Amazon CloudFront**; it is all one **AWS SAM**
template. Daily limits keep the bill under $5 a month.

## Run it

- Locally (the diary and sample recipes; no backend): `python -m http.server 5173 --directory web`
- Deploy (needs AWS CLI and SAM CLI, signed in): `bash scripts/deploy.sh`
- Anyone can read the diary. Making a recipe needs an account (Amazon Cognito), and is limited to
  3 videos / 20 minutes a person a day, 10 minutes per video, so the AWS bill stays under $5 a month.
- Privacy: your video never leaves your device. Only its sound is uploaded, and it is deleted within a day, the transcript within a week, our copy of the recipe after 30 days.
- Tests: `python -m unittest discover -s tests`

## Credits

- Demo footage: **Nisha Madhulika** (YouTube): *Gajar ka Halwa*, https://youtu.be/LKzDV94y4p4, and *Sarson ka
  Saag*. Used to test and demonstrate; the videos are not stored in this repository.
- Dadi-ji, the diary's narrator: illustrations made for this project with Google Gemini, cut out by
  `scripts/cutout.py`. She is a character, not any real person.
- [mp4box.js](https://github.com/gpac/mp4box.js) (BSD-3-Clause) reads the video file for WebCodecs, in `web/vendor/mp4box`.
- Fonts: [Kalam](https://fonts.google.com/specimen/Kalam) and
  [Tiro Devanagari Hindi](https://fonts.google.com/specimen/Tiro+Devanagari+Hindi), SIL Open Font License, via Google Fonts.
- Music and sounds are synthesized in the browser; no recordings are used.
- Sample recipes in the diary are made-up data to show how it works.
- Built with Claude Code (Anthropic) as an AI pair programmer.
