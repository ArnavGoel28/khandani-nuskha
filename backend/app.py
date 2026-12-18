"""One Lambda behind a Function URL. Everything that costs money needs a signed-in user.
  GET  /me                       -> what you have left today                          (signed in)
  POST /jobs                     -> {id, upload: presigned POST}                      (signed in)
  POST /jobs/{id}/transcribe     -> checks the real length, reserves your limits,
                                    starts Amazon Transcribe (Hindi + English)       (signed in, owner)
  GET  /jobs/{id}                -> status; when transcribed: cues + frame times      (signed in, owner)
  POST /jobs/{id}/look           {frames: {cueIndex: [b64 jpeg]}, colours: {...}}
                                 -> Nova looks only at those frames; runs once per job (signed in, owner)
  GET  /recipes/{id}             -> a finished recipe (ids are random and unguessable)
"""
import base64, json, os, re, time, traceback, uuid
from concurrent.futures import ThreadPoolExecutor

import boto3
from botocore.config import Config

import guard
from andaaz import find_cues, frame_times, words_from_transcribe
from media import NotAVideo, video_info
from recipe import (FINALE_PROMPT, OCR_PROMPT, finale_pick, RECIPE_PROMPT, amount_fact, caption_confirmed, check_recipe,
                    is_amount_caption, look_prompt, parse_json, state_fact, state_prompt)

BUCKET = os.environ["BUCKET"]
MODEL = os.environ.get("MODEL_ID", "apac.amazon.nova-lite-v1:0")
MAX_FRAMES = 40                       # hard cap per recipe: cost guard
MAX_FINALE = 8                        # candidate frames for "your dish should look like this"
MAX_FRAME_BYTES = 200_000
MAX_VIDEO_BYTES = 200 * 1024 * 1024

REGION = os.environ.get("AWS_REGION", "ap-south-1")
# Regional address: the global one answers uploads outside us-east-1 with a redirect browsers won't follow.
s3 = boto3.client("s3", region_name=REGION, endpoint_url=f"https://s3.{REGION}.amazonaws.com",
                  config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))
transcribe = boto3.client("transcribe")
bedrock = boto3.client("bedrock-runtime", config=Config(read_timeout=60, retries={"max_attempts": 2}))

ID = re.compile(r"^[0-9a-f]{32}$")


class Forbidden(Exception):
    pass


def handler(event, _ctx):
    if os.environ.get("DISABLED") == "1":  # kill switch
        return _resp(503, {"error": "paused"})
    try:
        method = event["requestContext"]["http"]["method"]
        parts = event.get("rawPath", "/").strip("/").split("/")
        raw = event.get("body") or "{}"
        if event.get("isBase64Encoded"):
            raw = base64.b64decode(raw)
        body = json.loads(raw) if method == "POST" else {}
        if not isinstance(body, dict):
            raise ValueError("expected a JSON object")
        if len(parts) >= 2 and parts[0] in ("jobs", "recipes") and not ID.match(parts[1]):
            return _resp(404, {"error": "not found"})
        if method == "GET" and parts[0] == "recipes" and len(parts) == 2:
            return _resp(200, _get_json(f"recipes/{parts[1]}.json"))

        user, _email = guard.user_from(event.get("headers"))
        if method == "GET" and parts == ["me"]:
            return _resp(200, guard.usage(user))
        if method == "POST" and parts == ["jobs"]:
            return _resp(200, new_job(user))
        if len(parts) >= 2 and parts[0] == "jobs":
            meta = _owned(parts[1], user)
            if method == "POST" and parts[2:] == ["transcribe"]:
                return _resp(200, start(parts[1], user, meta))
            if method == "GET" and len(parts) == 2:
                return _resp(200, status(parts[1], meta))
            if method == "POST" and parts[2:] == ["look"]:
                return _resp(200, look(parts[1], meta, body))
        return _resp(404, {"error": "not found"})
    except guard.Unauthorized as e:
        return _resp(401, {"error": str(e)})
    except Forbidden:
        return _resp(404, {"error": "not found"})          # don't reveal that someone else's job exists
    except guard.OverLimit as e:
        return _resp(429, {"error": str(e)})
    except (ValueError, NotAVideo) as e:
        return _resp(400, {"error": str(e)})
    except s3.exceptions.NoSuchKey:
        return _resp(404, {"error": "not found"})
    except Exception:
        traceback.print_exc()                                # details go to CloudWatch, not the browser
        return _resp(500, {"error": "something went wrong on our side; please try again"})


def new_job(user):
    jid = uuid.uuid4().hex
    _put_json(f"jobs/{jid}/meta.json", {"owner": user, "created": time.time()})
    post = s3.generate_presigned_post(
        BUCKET, f"uploads/{jid}/video",
        Conditions=[["content-length-range", 1, MAX_VIDEO_BYTES], ["starts-with", "$Content-Type", "video/"]],
        ExpiresIn=900)
    return {"id": jid, "upload": post}


def _owned(jid, user):
    try:
        meta = _get_json(f"jobs/{jid}/meta.json")
    except s3.exceptions.NoSuchKey:
        raise Forbidden()
    if meta.get("owner") != user:
        raise Forbidden()
    return meta


def start(jid, user, meta):
    if meta.get("started"):
        return {"id": jid, "status": "transcribing"}        # a retry: don't start (or charge) twice
    key = f"uploads/{jid}/video"
    try:
        size = s3.head_object(Bucket=BUCKET, Key=key)["ContentLength"]
    except Exception:
        raise ValueError("the video hasn't finished uploading")

    def read(offset, length):
        end = min(size, offset + length) - 1
        return s3.get_object(Bucket=BUCKET, Key=key, Range=f"bytes={offset}-{end}")["Body"].read()

    seconds, kind = video_info(read, size)                  # the real length, from the file itself
    if seconds < 5:
        raise ValueError("the video is too short to have a recipe in it")
    guard.reserve(user, seconds)
    try:
        # MOV and MP4 are the same box format; Transcribe is told "mp4" for both.
        transcribe.start_transcription_job(
            TranscriptionJobName=f"nuskha-{jid}", MediaFormat="mp4",
            Media={"MediaFileUri": f"s3://{BUCKET}/{key}"},
            OutputBucketName=BUCKET, OutputKey=f"jobs/{jid}/transcript.json",
            IdentifyMultipleLanguages=True, LanguageOptions=["hi-IN", "en-IN"])
    except transcribe.exceptions.ConflictException:
        guard.refund(user, seconds)                         # a double click: the first one is already running
        return {"id": jid, "status": "transcribing"}
    except Exception:
        guard.refund(user, seconds)
        raise
    meta.update({"started": time.time(), "duration": seconds, "kind": kind})
    _put_json(f"jobs/{jid}/meta.json", meta)
    return {"id": jid, "status": "transcribing", "duration": seconds}


def status(jid, meta):
    try:
        return _get_json(f"jobs/{jid}/cues.json")  # already done: serve the cached answer
    except s3.exceptions.NoSuchKey:
        pass
    if not meta.get("started"):
        return {"id": jid, "status": "waiting"}
    job = transcribe.get_transcription_job(TranscriptionJobName=f"nuskha-{jid}")["TranscriptionJob"]
    st = job["TranscriptionJobStatus"]
    if st != "COMPLETED":
        return {"id": jid, "status": st.lower(), "reason": job.get("FailureReason")}
    words = words_from_transcribe(_get_json(f"jobs/{jid}/transcript.json"))
    cues = find_cues(words, meta["duration"])
    for c in cues:
        c["frames"] = frame_times(c)
    out = {"id": jid, "status": "ready", "duration": meta["duration"], "cues": cues,
           "transcribe_s": round(time.time() - meta["started"], 1),
           "said": _said(words)}
    _put_json(f"jobs/{jid}/cues.json", out)
    return out


def look(jid, meta, body):
    try:
        return _get_json(f"recipes/{jid}.json")              # Nova runs once per video, never again
    except s3.exceptions.NoSuchKey:
        pass
    job = status(jid, meta)
    if job.get("status") != "ready":
        raise ValueError("transcript not ready")
    n = len(job["cues"])
    frames = {int(k): v for k, v in (body.get("frames") or {}).items() if 0 <= int(k) < n and isinstance(v, list)}
    colours = {int(k): v for k, v in (body.get("colours") or {}).items() if 0 <= int(k) < n}
    if sum(len(v) for v in frames.values()) > MAX_FRAMES:
        raise ValueError(f"at most {MAX_FRAMES} frames")
    t0, usage = time.time(), {"inputTokens": 0, "outputTokens": 0, "calls": 0}

    def one(i):
        cue = job["cues"][i]
        if cue["kind"] == "taste":
            return {"kind": "taste", "said": cue["phrase"], "t": cue["start"]}
        imgs = [_jpeg(b) for b in frames.get(i, [])]
        prompt = (look_prompt if cue["kind"] == "amount" else state_prompt)(cue["said"], len(imgs))
        seen = parse_json(_converse(imgs, prompt, usage, 250)) if imgs else None
        if cue["kind"] == "amount" and seen and is_amount_caption(seen.get("caption")):
            k = seen.get("caption_frame")
            frame = imgs[k - 1] if isinstance(k, int) and 1 <= k <= len(imgs) else imgs[len(imgs) // 2]
            if not caption_confirmed(seen["caption"], _converse([frame], OCR_PROMPT, usage, 60)):
                seen["caption"] = None                                 # not really on screen: fall back to the estimate
        if cue["kind"] == "amount":
            return amount_fact(cue, seen)
        return state_fact(cue, seen, colours.get(i))

    with ThreadPoolExecutor(8) as pool:
        facts = list(pool.map(one, range(n)))

    said = "\n".join(f"{s['t']:.0f}: {s['text']}" for s in job["said"])
    draft = parse_json(_converse([], RECIPE_PROMPT.format(
        said=said, facts=json.dumps(facts, ensure_ascii=False)), usage, 2000)) or {}
    recipe, problems = check_recipe(draft, said, facts)
    finale = body.get("finale") or []
    if isinstance(finale, list) and 0 < len(finale) <= MAX_FINALE:
        imgs = [_jpeg(b) for b in finale]
        prompt = FINALE_PROMPT.format(n=len(imgs), title=recipe.get("title") or "this dish")
        recipe["finale"] = finale_pick(parse_json(_converse(imgs, prompt, usage, 30, labels=True)), len(imgs))
    recipe.update({"id": jid, "facts": facts, "problems": problems, "duration": job["duration"],
                   "metrics": {"frames_sent": sum(len(v) for v in frames.values()),
                               "look_s": round(time.time() - t0, 1),
                               "transcribe_s": job.get("transcribe_s"), **usage}})
    _put_json(f"recipes/{jid}.json", recipe)
    return recipe


def _converse(images, prompt, usage, max_tokens, labels=False):
    content = []
    for k, b in enumerate(images, 1):
        if labels:
            content.append({"text": f"Frame {k}:"})
        content.append({"image": {"format": "jpeg", "source": {"bytes": b}}})
    content.append({"text": prompt})
    r = bedrock.converse(modelId=MODEL, messages=[{"role": "user", "content": content}],
                         inferenceConfig={"maxTokens": max_tokens, "temperature": 0})
    for k in ("inputTokens", "outputTokens"):
        usage[k] += r["usage"][k]
    usage["calls"] += 1
    return r["output"]["message"]["content"][0]["text"]


def _jpeg(b64):
    if not isinstance(b64, str):
        raise ValueError("frames must be JPEGs under 200 KB")
    raw = base64.b64decode(b64.split(",")[-1])
    if len(raw) > MAX_FRAME_BYTES or raw[:3] != b"\xff\xd8\xff":
        raise ValueError("frames must be JPEGs under 200 KB")
    return raw


def _said(words, gap=1.0):
    """Group words into short timed lines, for the recipe prompt and the UI."""
    lines, cur = [], []
    for w in words:
        if cur and (w["start"] - cur[-1]["end"] > gap or len(cur) >= 14):
            lines.append({"t": cur[0]["start"], "text": " ".join(x["w"] for x in cur)})
            cur = []
        cur.append(w)
    if cur:
        lines.append({"t": cur[0]["start"], "text": " ".join(x["w"] for x in cur)})
    return lines


def _get_json(key):
    return json.loads(s3.get_object(Bucket=BUCKET, Key=key)["Body"].read())


def _put_json(key, obj):
    s3.put_object(Bucket=BUCKET, Key=key, Body=json.dumps(obj, ensure_ascii=False).encode(),
                  ContentType="application/json")


def _resp(code, obj):
    return {"statusCode": code, "headers": {"content-type": "application/json"},
            "body": json.dumps(obj, ensure_ascii=False)}
