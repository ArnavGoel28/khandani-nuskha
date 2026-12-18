"""One Lambda behind a Function URL. Routes:
  POST /jobs                     -> {id, upload: presigned POST}     (video goes browser -> S3 directly)
  POST /jobs/{id}/transcribe     {duration} -> starts Amazon Transcribe (Hindi + English)
  GET  /jobs/{id}                -> status; when transcribed: cues + the frame times to capture
  POST /jobs/{id}/look           {frames: {cueIndex: [b64 jpeg]}, colours: {cueIndex: [[r,g,b]]}}
                                 -> Nova looks only at those frames, writes the recipe, saves it
  GET  /recipes/{id}             -> the finished recipe JSON
"""
import base64, json, os, re, time, uuid
from concurrent.futures import ThreadPoolExecutor

import boto3

from andaaz import find_cues, frame_times, words_from_transcribe
from recipe import (RECIPE_PROMPT, amount_fact, check_recipe, look_prompt, parse_json,
                    state_fact, state_prompt)

BUCKET = os.environ["BUCKET"]
MODEL = os.environ.get("MODEL_ID", "apac.amazon.nova-lite-v1:0")
MAX_FRAMES = 40                       # hard cap per recipe: cost guard
MAX_FRAME_BYTES = 200_000
MAX_VIDEO_BYTES = 300 * 1024 * 1024

s3 = boto3.client("s3")
transcribe = boto3.client("transcribe")
bedrock = boto3.client("bedrock-runtime")

ID = re.compile(r"^[0-9a-f]{32}$")


def handler(event, _ctx):
    if os.environ.get("DISABLED") == "1":  # kill switch
        return _resp(503, {"error": "paused"})
    method = event["requestContext"]["http"]["method"]
    path = event.get("rawPath", "/").rstrip("/")
    body = json.loads(event.get("body") or "{}") if method == "POST" else {}
    if event.get("isBase64Encoded") and method == "POST":
        body = json.loads(base64.b64decode(event["body"]))
    parts = path.strip("/").split("/")
    try:
        if method == "POST" and parts == ["jobs"]:
            return _resp(200, new_job())
        if len(parts) >= 2 and not ID.match(parts[1]):
            return _resp(404, {"error": "not found"})
        if method == "POST" and len(parts) == 3 and parts[2] == "transcribe":
            return _resp(200, start(parts[1], body))
        if method == "GET" and parts[0] == "jobs" and len(parts) == 2:
            return _resp(200, status(parts[1]))
        if method == "POST" and len(parts) == 3 and parts[2] == "look":
            return _resp(200, look(parts[1], body))
        if method == "GET" and parts[0] == "recipes" and len(parts) == 2:
            return _resp(200, _get_json(f"recipes/{parts[1]}.json"))
    except ValueError as e:
        return _resp(400, {"error": str(e)})
    except s3.exceptions.NoSuchKey:
        return _resp(404, {"error": "not found"})
    return _resp(404, {"error": "not found"})


def new_job():
    jid = uuid.uuid4().hex
    post = s3.generate_presigned_post(
        BUCKET, f"uploads/{jid}/video.mp4",
        Conditions=[["content-length-range", 1, MAX_VIDEO_BYTES], ["starts-with", "$Content-Type", "video/"]],
        ExpiresIn=900)
    return {"id": jid, "upload": post}


def start(jid, body):
    duration = float(body.get("duration") or 0)
    if not 5 <= duration <= 30 * 60:
        raise ValueError("video must be between 5 seconds and 30 minutes")
    _put_json(f"jobs/{jid}/meta.json", {"duration": duration, "started": time.time()})
    transcribe.start_transcription_job(
        TranscriptionJobName=f"nuskha-{jid}",
        Media={"MediaFileUri": f"s3://{BUCKET}/uploads/{jid}/video.mp4"},
        OutputBucketName=BUCKET, OutputKey=f"jobs/{jid}/transcript.json",
        IdentifyMultipleLanguages=True, LanguageOptions=["hi-IN", "en-IN"])
    return {"id": jid, "status": "transcribing"}


def status(jid):
    try:
        return _get_json(f"jobs/{jid}/cues.json")  # already done: serve the cached answer
    except s3.exceptions.NoSuchKey:
        pass
    job = transcribe.get_transcription_job(TranscriptionJobName=f"nuskha-{jid}")["TranscriptionJob"]
    st = job["TranscriptionJobStatus"]
    if st != "COMPLETED":
        return {"id": jid, "status": st.lower(), "reason": job.get("FailureReason")}
    meta = _get_json(f"jobs/{jid}/meta.json")
    words = words_from_transcribe(_get_json(f"jobs/{jid}/transcript.json"))
    cues = find_cues(words, meta["duration"])
    for c in cues:
        c["frames"] = frame_times(c)
    out = {"id": jid, "status": "ready", "duration": meta["duration"], "cues": cues,
           "transcribe_s": round(time.time() - meta["started"], 1),
           "said": _said(words)}
    _put_json(f"jobs/{jid}/cues.json", out)
    return out


def look(jid, body):
    job = status(jid)
    if job.get("status") != "ready":
        raise ValueError("transcript not ready")
    frames = {int(k): v for k, v in (body.get("frames") or {}).items()}
    colours = {int(k): v for k, v in (body.get("colours") or {}).items()}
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
        if cue["kind"] == "amount":
            return amount_fact(cue, seen)
        return state_fact(cue, seen, colours.get(i))

    with ThreadPoolExecutor(8) as pool:
        facts = list(pool.map(one, range(len(job["cues"]))))

    said = "\n".join(f"{s['t']:.0f}: {s['text']}" for s in job["said"])
    draft = parse_json(_converse([], RECIPE_PROMPT.format(
        said=said, facts=json.dumps(facts, ensure_ascii=False)), usage, 2000)) or {}
    recipe, problems = check_recipe(draft, said, facts)
    recipe.update({"id": jid, "facts": facts, "problems": problems, "duration": job["duration"],
                   "metrics": {"frames_sent": sum(len(v) for v in frames.values()),
                               "look_s": round(time.time() - t0, 1),
                               "transcribe_s": job.get("transcribe_s"), **usage}})
    _put_json(f"recipes/{jid}.json", recipe)
    return recipe


def _converse(images, prompt, usage, max_tokens):
    content = [{"image": {"format": "jpeg", "source": {"bytes": b}}} for b in images]
    content.append({"text": prompt})
    r = bedrock.converse(modelId=MODEL, messages=[{"role": "user", "content": content}],
                         inferenceConfig={"maxTokens": max_tokens, "temperature": 0})
    for k in ("inputTokens", "outputTokens"):
        usage[k] += r["usage"][k]
    usage["calls"] += 1
    return r["output"]["message"]["content"][0]["text"]


def _jpeg(b64):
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
