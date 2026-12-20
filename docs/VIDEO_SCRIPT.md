# Demo video script · 3:00

Voice: you, speaking slowly and warmly (about 130 words a minute: this script is ~390 words).
Hindi lines in *italics* are said in Hindi. Cooking footage is Nisha Madhulika's (YouTube), credited on screen
whenever it shows; she is the cook in the video, never "my dadi".

| Time | On screen | Voice |
|---|---|---|
| **0:00–0:18** · *the feeling* | Dark screen, a stove clicks on. Slow fade to the diary's closed red cover: रसोई की डायरी · *winter recipes that were never written down*. | Every winter, the same smell fills our kitchen: sarson ka saag, gajar ka halwa. And every winter, someone asks, "how much salt?" And the answer is always the same: *"Thoda sa, beta. Andaaz se."* |
| **0:18–0:35** · *the problem* | Cooking clip: a hand drops salt into the cooker (Saag 1:12–1:20). Caption: *Video: Nisha Madhulika, YouTube*. Text fades in: **thoda sa · itna · jab tak**. | The best recipes in India were never written down. They live in someone's hands. Even when we film them, a video can't tell a first-time cook how much "thoda sa" is, or when "jab tak" is over. Every winter, a little more of them is lost. |
| **0:35–0:50** · *meet it* | The cover opens with the page-curl; page 1: *Her recipe was never written down. It was in her hands.* | So I built Khandani Nuskha: a family diary that listens to someone cook, and writes the recipe down. |
| **0:50–1:15** · *upload* | Sign in, "Choose a cooking video", pick the Saag video. The status line runs: *Opening the video… Taking out the sound… Sending only the sound… Listening…* Zoom on the privacy note. | You give it a cooking video. The video never leaves your phone: only the sound is sent. Amazon Transcribe listens, in Hindi and English, and finds the words that matter: *thoda sa*, *itna*, *jab tak*. |
| **1:15–1:45** · *the diary writes itself* | The recipe chapter: steps appear one by one in Hindi, each with Dadi-ji telling it and a photo from that exact moment of the video. A page turns as the next four steps arrive. | Then it looks only at those moments. The browser takes photos right there, and Amazon Nova, on Bedrock, reads them. And the diary starts writing, step by step, in the cook's own language, with a photo from her video beside every line. |
| **1:45–2:10** · *itna namak* | Ingredient list: badges *said in the video* · *estimated from the video* · *couldn't verify*. Then the salt step: photo strip and *"The cook said थोड़ा. That's about 1.2–1.8 tsp: a heaping teaspoon of salt (estimated from the video, high confidence)."* Tap ▶ *hear her*: her own voice plays. | Here's the part I love. When she says *"thoda sa namak"*, Nova looks at her spoon and says: about one and a half teaspoons. And it's honest: every amount says whether she said it, whether it was estimated from the video, or whether it couldn't be checked. Tap, and you hear her say it. |
| **2:10–2:30** · *jab tak* | Onion step: *"दो से तीन कटे हुए प्याज डालें"*, then the colour strip from her pan, *stop at this colour →*, beside the clip of onions going golden (Saag 4:53–5:05). | And *"jab tak pyaaz sunehra na ho jaye"*? It takes the colour from her own pan, and shows you where to stop. |
| **2:30–2:45** · *AWS* | Simple diagram: Phone → S3 → Transcribe → Lambda → Nova on Bedrock → diary; Cognito, DynamoDB, CloudFront underneath. | It runs on AWS: Transcribe and Nova do the listening and looking, Lambda and S3 do the work, CloudFront serves the diary, all from one SAM template, for under five dollars a month. |
| **2:45–3:00** · *the ending* | The last page: *Your पंजाबी सरसों का साग is ready*, with the finished dish. The diary closes. Text: **Write one down this winter.** · Khandani Nuskha · link. | This winter, before the recipe is gone: sit with her, film her cooking, and write it down. Khandani Nuskha. |

## Recording tips

- Record the screen on your phone for the upload part (it's a phone app at heart), or the browser at 1280×720.
- Speak the Hindi lines naturally; don't translate them on screen except *thoda sa · itna · jab tak*.
- Keep the background music low: the diary's own music (♪ on) works.
- Upload to YouTube as **unlisted**, under 3:00, and paste the link in the submission.
