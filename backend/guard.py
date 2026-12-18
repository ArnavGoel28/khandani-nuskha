"""Who is asking, and are they still within their limits.

Sign-in: the browser signs in with Amazon Cognito and sends its access token. Cognito's GetUser
checks the token is genuine and unexpired; we then check it was issued by *our* user pool and app
client, so a token from someone else's pool can't get in.

Limits: minutes of video are what cost money (Transcribe bills per minute), and a count of videos
stops anyone splitting one long video into many short ones. Each new video reserves both, for
the person and for everyone together, in one DynamoDB transaction: if any limit would be crossed,
nothing is reserved.
"""
import base64, json, os, time
from datetime import datetime, timezone

import boto3

cognito = boto3.client("cognito-idp")
dynamo = boto3.client("dynamodb")
TABLE = os.environ.get("TABLE", "")
ISSUER = os.environ.get("ISSUER", "")          # https://cognito-idp.<region>.amazonaws.com/<pool id>
CLIENT_ID = os.environ.get("CLIENT_ID", "")


def _int(name, default):
    return int(os.environ.get(name, default))


LIMITS = {
    "video_s": _int("MAX_VIDEO_S", 600),            # one video: 10 minutes
    "user_day_videos": _int("USER_DAY_VIDEOS", 3),
    "user_day_s": _int("USER_DAY_S", 1200),         # 20 minutes
    "all_day_videos": _int("ALL_DAY_VIDEOS", 10),
    "all_day_s": _int("ALL_DAY_S", 2700),           # 45 minutes
    "all_month_s": _int("ALL_MONTH_S", 9000),       # 150 minutes: keeps Transcribe under ~$3.60
}


class Unauthorized(Exception):
    pass


class OverLimit(Exception):
    pass


_seen = {}   # token -> (user id, email, checked at): skips a Cognito call on every poll


def user_from(headers):
    auth = (headers or {}).get("authorization", "")
    if not auth.startswith("Bearer "):
        raise Unauthorized("sign in to make a recipe")
    token = auth[7:].strip()
    hit = _seen.get(token)
    if hit and time.time() - hit[2] < 300:
        return hit[0], hit[1]
    claims = _claims(token)
    if claims.get("iss") != ISSUER or claims.get("client_id") != CLIENT_ID or claims.get("token_use") != "access":
        raise Unauthorized("sign in to make a recipe")
    try:
        u = cognito.get_user(AccessToken=token)          # Cognito checks signature, expiry, sign-out
    except (cognito.exceptions.NotAuthorizedException, cognito.exceptions.UserNotFoundException):
        raise Unauthorized("your sign-in has expired; sign in again")
    attrs = {a["Name"]: a["Value"] for a in u["UserAttributes"]}
    if len(_seen) > 500:
        _seen.clear()
    _seen[token] = (attrs["sub"], attrs.get("email", ""), time.time())
    return attrs["sub"], attrs.get("email", "")


def _claims(token):
    try:
        payload = token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except Exception:
        raise Unauthorized("sign in to make a recipe")


def _keys(user, now=None):
    now = now or datetime.now(timezone.utc)
    day, month = now.strftime("%Y-%m-%d"), now.strftime("%Y-%m")
    return {"user_day": f"user#{user}#{day}", "all_day": f"all#{day}", "all_month": f"all#{month}"}


def reserve(user, seconds):
    """Reserve one video of `seconds` against every limit, or raise OverLimit saying which."""
    L = LIMITS
    if seconds > L["video_s"]:
        raise OverLimit(f"videos can be at most {L['video_s'] // 60} minutes")
    k, s = _keys(user), int(-(-seconds // 1))       # whole seconds, rounded up
    ttl = int(time.time()) + 40 * 86400

    def bump(key, max_videos, max_s):
        cond = "attribute_not_exists(secs) OR secs <= :room"
        vals = {":one": {"N": "1"}, ":s": {"N": str(s)}, ":room": {"N": str(max_s - s)}, ":ttl": {"N": str(ttl)}}
        if max_videos is not None:
            cond = "attribute_not_exists(secs) OR (secs <= :room AND videos < :maxv)"
            vals[":maxv"] = {"N": str(max_videos)}
        return {"Update": {"TableName": TABLE, "Key": {"pk": {"S": key}},
                           "UpdateExpression": "ADD videos :one, secs :s SET expires = :ttl",
                           "ConditionExpression": cond, "ExpressionAttributeValues": vals}}

    try:
        dynamo.transact_write_items(TransactItems=[
            bump(k["user_day"], L["user_day_videos"], L["user_day_s"]),
            bump(k["all_day"], L["all_day_videos"], L["all_day_s"]),
            bump(k["all_month"], None, L["all_month_s"]),
        ])
    except dynamo.exceptions.TransactionCanceledException as e:
        reasons = [r.get("Code") for r in e.response.get("CancellationReasons", [])]
        if reasons[:1] == ["ConditionalCheckFailed"]:
            raise OverLimit(f"you've reached today's limit: {L['user_day_videos']} videos or "
                            f"{L['user_day_s'] // 60} minutes of video a day. Try again tomorrow.")
        if "ConditionalCheckFailed" in reasons:
            raise OverLimit("the diary has reached its limit for now. Please try again later.")
        raise


def refund(user, seconds):
    """Give a reservation back (the transcription never started)."""
    k, s = _keys(user), int(-(-seconds // 1))
    for key in k.values():
        dynamo.update_item(TableName=TABLE, Key={"pk": {"S": key}},
                           UpdateExpression="ADD videos :m, secs :ms",
                           ExpressionAttributeValues={":m": {"N": "-1"}, ":ms": {"N": str(-s)}})


def usage(user):
    """What this person has left today."""
    k = _keys(user)
    item = dynamo.get_item(TableName=TABLE, Key={"pk": {"S": k["user_day"]}}).get("Item", {})
    used_v, used_s = int(item.get("videos", {}).get("N", 0)), int(item.get("secs", {}).get("N", 0))
    L = LIMITS
    return {"videos_left": max(0, L["user_day_videos"] - used_v),
            "minutes_left": max(0, (L["user_day_s"] - used_s) // 60),
            "max_video_minutes": L["video_s"] // 60}
