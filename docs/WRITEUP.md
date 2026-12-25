# Khandani Nuskha · ख़ानदानी नुस्ख़ा

*Winter recipes that were never written down.*

## Who it's for, and why this season

Every winter, Indian kitchens make the same dishes the same way: sarson ka saag, gajar ka halwa, pinni,
adrak wali chai. Almost none of them are written down. They live in a grandmother's hands: *thoda sa
namak*, *itna ghee*, *jab tak pyaaz golden na ho jaye*. When someone finally films her cooking, the video
still can't be followed: "a little" and "until it looks right" mean nothing to a first-time cook.

Khandani Nuskha is for the grandchild who wants to cook her dish this winter. Give it a video of someone
cooking by feel, and it writes the recipe into an old family diary, in her own language, a step per line,
with a photo from her video beside every step.

## What it does

- **Listens for the vague words.** Amazon Transcribe finds *thoda sa*, *itna*, *jab tak* and their exact
  moments.
- **Looks exactly there.** The browser photographs only those moments, and Amazon Nova Lite judges them:
  which spoon, how full, what colour the onions have turned.
- **Turns "jab tak" into a colour.** "Fry until golden brown" becomes a swatch taken from her own pan, so
  you know when to stop.
- **Is honest about every amount.** Each one is marked *said in the video*, *estimated from the video*, or
  *couldn't verify*, with a ▶ to hear her say it. The model is never allowed to invent a number.
- **Writes it like a diary.** Dadi-ji tells each step; pages turn like paper; steps appear while it is
  still writing (about 10 seconds for a 6-minute video).
- **Keeps the video private.** The video never leaves the phone: only its sound is sent, and it is deleted
  within a day.

## Built on AWS

Amazon Transcribe, Amazon Bedrock (Nova Lite, streamed), AWS Lambda (ARM64, Function URL), Amazon S3,
Amazon CloudFront, Amazon Cognito, Amazon DynamoDB, all deployed with one AWS SAM template. The browser does
the heavy video work (WebCodecs), and daily limits keep the whole app under $5 a month.

## What was hard

- Lining up what she *says* with what she *does*: speech decides where the camera looks, so the model sees
  8 to 40 photos instead of the whole video.
- Stopping the model from guessing. Every number is checked against her words; borrowed or invented
  amounts are marked, not hidden.
- Hindi end to end: transcripts, steps written in Devanagari, and ingredient names kept when matching.

## AI tools used

Claude Code.

## Links

- Live: https://dnglaenyg4lfi.cloudfront.net
- Code: https://github.com/ArnavGoel28/khandani-nuskha
