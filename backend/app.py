"""One Lambda behind a Function URL. Everything that costs money needs a signed-in user.
  GET  /me                       -> what you have left today                          (signed in)
  POST /jobs {parts}             -> {id, uploads: one presigned POST per sound part}  (signed in)
  POST /jobs/{id}/transcribe     -> checks the real length, reserves your limits,
                                    starts one Transcribe job per part, side by side  (signed in, owner)
  GET  /jobs/{id}/parts/{k}      -> part k's status; when transcribed: cues + frame times (signed in, owner)
  POST /jobs/{id}/parts/{k}/look {frames: {cueIndex: [b64 jpeg]}, colours}
                                 -> Nova measures part k's moments from its frames, once     (signed in, owner)
  POST /jobs/{id}/write          {finale: [b64 jpeg]} -> one Nova call writes the whole recipe, streamed
  GET  /jobs/{id}/draft          -> the recipe so far: steps appear here while /write is still going
  DELETE /jobs/{id}              -> removes the sound, transcripts and recipe now        (signed in, owner)
The sound comes in PART_S-second parts so they are transcribed side by side; the recipe is then
written in one go, so every step knows what came before it.
  GET  /recipes/{id}             -> a finished recipe (ids are random and unguessable)
"""
import base64, copy, json, os, re, time, traceback, uuid
from concurrent.futures import ThreadPoolExecutor

import boto3
from botocore.config import Config

import guard
from andaaz import find_cues, frame_times, words_from_transcribe
from media import HEADER, BadAudio, wav_seconds
from recipe import (FINALE_PROMPT, OCR_PROMPT, finale_pick, RECIPE_PROMPT, amount_fact, caption_confirmed, check_recipe,
                    is_amount_caption, look_prompt, parse_json, partial_recipe, state_fact, state_prompt)

BUCKET = os.environ["BUCKET"]
MODEL = os.environ.get("MODEL_ID", "apac.amazon.nova-lite-v1:0")
MAX_FRAMES = 40                       # hard cap per recipe: cost guard
MAX_FINALE = 8                        # candidate frames for "your dish should look like this"
MAX_FRAME_BYTES = 200_000
PART_S, OVERLAP_S, LAST_EXTRA_S = 100, 2, 10   # the browser cuts the sound the same way
MAX_PART_S = PART_S + OVERLAP_S + LAST_EXTRA_S
MAX_PARTS = 7                         # 10 minutes
MAX_PART_BYTES = HEADER + (MAX_PART_S + 1) * 32000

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
            return _resp(200, new_job(user, body))
        if len(parts) >= 2 and parts[0] == "jobs":
            meta = _owned(parts[1], user)
            if method == "DELETE" and len(parts) == 2:
                return _resp(200, forget(parts[1]))
            if method == "POST" and parts[2:] == ["transcribe"]:
                return _resp(200, start(parts[1], user, meta))
            if method == "POST" and parts[2:] == ["write"]:
                return _resp(200, write(parts[1], meta, body))
            if method == "GET" and parts[2:] == ["draft"]:
                return _resp(200, draft(parts[1]))
            if len(parts) >= 4 and parts[2] == "parts" and parts[3].isdigit() and int(parts[3]) < meta.get("parts", 0):
                k = int(parts[3])
                if method == "GET" and len(parts) == 4:
                    return _resp(200, status(parts[1], meta, k))
                if method == "POST" and parts[4:] == ["look"]:
                    return _resp(200, look(parts[1], meta, k, body))
        return _resp(404, {"error": "not found"})
    except guard.Unauthorized as e:
        return _resp(401, {"error": str(e)})
    except Forbidden:
        return _resp(404, {"error": "not found"})          # don't reveal that someone else's job exists
    except guard.OverLimit as e:
        return _resp(429, {"error": str(e)})
    except (ValueError, BadAudio) as e:
        return _resp(400, {"error": str(e)})
    except s3.exceptions.NoSuchKey:
        return _resp(404, {"error": "not found"})
    except Exception:
        traceback.print_exc()                                # details go to CloudWatch, not the browser
        return _resp(500, {"error": "something went wrong on our side; please try again"})


def new_job(user, body):
    n = body.get("parts")
    if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= MAX_PARTS:
        raise ValueError(f"parts must be 1 to {MAX_PARTS}")
    jid = uuid.uuid4().hex
    _put_json(f"jobs/{jid}/meta.json", {"owner": user, "created": time.time(), "parts": n})
    uploads = [s3.generate_presigned_post(
        BUCKET, f"uploads/{jid}/part{k}.wav",
        Conditions=[["content-length-range", 1, MAX_PART_BYTES], ["eq", "$Content-Type", "audio/wav"]],
        ExpiresIn=900) for k in range(n)]
    return {"id": jid, "uploads": uploads}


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
    n, lengths = meta["parts"], []
    for k in range(n):
        key = f"uploads/{jid}/part{k}.wav"
        try:
            size = s3.head_object(Bucket=BUCKET, Key=key)["ContentLength"]
        except Exception:
            raise ValueError("the sound hasn't finished uploading")
        head = s3.get_object(Bucket=BUCKET, Key=key, Range=f"bytes=0-{HEADER - 1}")["Body"].read()
        lengths.append(wav_seconds(head, size))             # the real length, from the file itself
    if max(lengths) > MAX_PART_S + 0.5:
        raise ValueError("a sound part is longer than the app makes")
    seconds = sum(lengths) - (n - 1) * OVERLAP_S            # the video's length; the overlaps aren't the cook's time
    if seconds < 5:
        raise ValueError("the video is too short to have a recipe in it")
    guard.reserve(user, seconds)
    try:
        for k in range(n):
            try:
                transcribe.start_transcription_job(
                    TranscriptionJobName=f"nuskha-{jid}-{k}", MediaFormat="wav", MediaSampleRateHertz=16000,
                    Media={"MediaFileUri": f"s3://{BUCKET}/uploads/{jid}/part{k}.wav"},
                    OutputBucketName=BUCKET, OutputKey=f"jobs/{jid}/transcript{k}.json",
                    IdentifyMultipleLanguages=True, LanguageOptions=["hi-IN", "en-IN"])
            except transcribe.exceptions.ConflictException:
                if k == 0:                                  # a double click: the first one is already running
                    guard.refund(user, seconds)
                    return {"id": jid, "status": "transcribing"}
    except Exception:
        guard.refund(user, seconds)
        raise
    meta.update({"started": time.time(), "duration": seconds})
    _put_json(f"jobs/{jid}/meta.json", meta)
    return {"id": jid, "status": "transcribing", "duration": seconds}


def part_words(words, k, n):
    """Part k's words on the video's clock. Overlaps are split at their middle, so each word is kept once."""
    off = k * PART_S
    lo = off + (OVERLAP_S / 2 if k else 0)
    hi = off + PART_S + OVERLAP_S / 2 if k < n - 1 else float("inf")
    moved = [{**w, "start": w["start"] + off, "end": w["end"] + off} for w in words]
    return [w for w in moved if lo <= w["start"] < hi]


def status(jid, meta, k):
    try:
        return _get_json(f"jobs/{jid}/cues{k}.json")  # already done: serve the cached answer
    except s3.exceptions.NoSuchKey:
        pass
    if not meta.get("started"):
        return {"id": jid, "status": "waiting"}
    job = transcribe.get_transcription_job(TranscriptionJobName=f"nuskha-{jid}-{k}")["TranscriptionJob"]
    st = job["TranscriptionJobStatus"]
    if st != "COMPLETED":
        return {"id": jid, "status": st.lower(), "reason": job.get("FailureReason")}
    words = part_words(words_from_transcribe(_get_json(f"jobs/{jid}/transcript{k}.json")), k, meta["parts"])
    cues = find_cues(words, meta["duration"], intro=k == 0)
    for c in cues:
        c["frames"] = frame_times(c)
    out = {"id": jid, "part": k, "status": "ready", "duration": meta["duration"], "cues": cues,
           "transcribe_s": round(time.time() - meta["started"], 1),
           "said": _said(words)}
    _put_json(f"jobs/{jid}/cues{k}.json", out)
    return out


def look(jid, meta, k, body):
    try:
        _get_json(f"jobs/{jid}/facts{k}.json")                # each part is looked at once, never again
        return {"part": k}
    except s3.exceptions.NoSuchKey:
        pass
    job = status(jid, meta, k)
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

    out = {"facts": facts, "frames_sent": sum(len(v) for v in frames.values()), "usage": usage}
    _put_json(f"jobs/{jid}/facts{k}.json", out)
    return {"part": k, "facts": len(facts)}


def write(jid, meta, body):
    """One Nova call over the whole video, streamed: each step lands in draft.json as soon as it is whole."""
    try:
        return _get_json(f"recipes/{jid}.json")              # written once, never again
    except s3.exceptions.NoSuchKey:
        pass
    if time.time() - meta.get("writing", 0) < 170:            # a retry while the first is still writing
        return {"id": jid, "status": "writing"}
    meta["writing"] = time.time()
    _put_json(f"jobs/{jid}/meta.json", meta)
    t0, said_lines, facts = time.time(), [], []
    usage, frames_sent = {"inputTokens": 0, "outputTokens": 0, "calls": 0}, 0
    for k in range(meta["parts"]):
        try:
            part = _get_json(f"jobs/{jid}/facts{k}.json")
        except s3.exceptions.NoSuchKey:
            raise ValueError("not every part has been looked at yet")
        facts += part["facts"]
        frames_sent += part["frames_sent"]
        for m in usage:
            usage[m] += part["usage"][m]
        said_lines += _get_json(f"jobs/{jid}/cues{k}.json")["said"]
    said = "\n".join(f"{s['t']:.0f}: {s['text']}" for s in said_lines)
    prompt = RECIPE_PROMPT.format(said=said, facts=json.dumps(facts, ensure_ascii=False))
    finale = body.get("finale") or []

    def pick():
        imgs = [_jpeg(b) for b in finale]
        return finale_pick(parse_json(_converse(imgs, FINALE_PROMPT.format(n=len(imgs), title="this dish"),
                                                usage, 30, labels=True)), len(imgs))

    with ThreadPoolExecutor(1) as pool:                     # the finished-dish photo is picked meanwhile
        picked = pool.submit(pick) if isinstance(finale, list) and 0 < len(finale) <= MAX_FINALE else None
        text, sizes = "", None
        for piece in _converse_stream(prompt, usage, 4000):
            text += piece
            part = partial_recipe(text)
            now = (len(part.get("ingredients", [])), len(part.get("steps", [])))
            if part.get("title") and now != sizes:
                sizes = now
                draft, _ = check_recipe(copy.deepcopy(part), said, facts)
                _put_json(f"jobs/{jid}/draft.json", {**draft, "id": jid, "facts": facts, "duration": meta["duration"],
                                                     "writing": True})
        draft = parse_json(text) or {}
        if not draft.get("steps") and said_lines:            # Nova sometimes cuts its JSON short: one more try
            draft = parse_json(_converse([], prompt, usage, 4000)) or {}
        recipe, problems = check_recipe(draft, said, facts)
        recipe["finale"] = picked.result() if picked else None
    recipe.update({"id": jid, "facts": facts, "problems": problems, "duration": meta["duration"],
                   "metrics": {"frames_sent": frames_sent, "look_s": round(time.time() - t0, 1), **usage}})
    _put_json(f"recipes/{jid}.json", recipe)
    return recipe


def forget(jid):
    """The owner removed this recipe from their diary: its sound, transcripts and recipe go now, not in a week."""
    keys = [o["Key"] for prefix in (f"uploads/{jid}/", f"jobs/{jid}/", f"recipes/{jid}")
            for page in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=prefix)
            for o in page.get("Contents", [])]
    for i in range(0, len(keys), 1000):
        s3.delete_objects(Bucket=BUCKET, Delete={"Objects": [{"Key": k} for k in keys[i:i + 1000]], "Quiet": True})
    return {"id": jid, "deleted": len(keys)}


def draft(jid):
    for key in (f"recipes/{jid}.json", f"jobs/{jid}/draft.json"):
        try:
            return _get_json(key)
        except s3.exceptions.NoSuchKey:
            pass
    return {"id": jid, "writing": True, "steps": []}


def _converse_stream(prompt, usage, max_tokens):
    r = bedrock.converse_stream(modelId=MODEL, messages=[{"role": "user", "content": [{"text": prompt}]}],
                                inferenceConfig={"maxTokens": max_tokens, "temperature": 0})
    usage["calls"] += 1
    for ev in r["stream"]:
        if "contentBlockDelta" in ev:
            yield ev["contentBlockDelta"]["delta"].get("text", "")
        elif "metadata" in ev:
            for m in ("inputTokens", "outputTokens"):
                usage[m] += ev["metadata"]["usage"][m]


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
