// Sign-in with Amazon Cognito, straight from the browser: no SDK, just Cognito's public JSON API.
// The password goes only to Cognito, over HTTPS. We keep the session (not the password) in
// localStorage so you stay signed in; the access token lasts an hour and is refreshed quietly.
window.Auth = (() => {
  const cfg = window.NUSKHA_AUTH || {};
  const url = `https://cognito-idp.${cfg.region}.amazonaws.com/`;
  const KEY = "nuskha-session";
  let s = null;
  try { s = JSON.parse(localStorage.getItem(KEY)); } catch {}

  const plain = {
    NotAuthorizedException: "Wrong email or password.",
    UserNotFoundException: "Wrong email or password.",
    UsernameExistsException: "There's already an account with this email. Sign in instead.",
    InvalidPasswordException: "Use a password of at least 8 characters.",
    CodeMismatchException: "That code doesn't match. Check the email and try again.",
    ExpiredCodeException: "That code has expired. Ask for a new one.",
    LimitExceededException: "Too many tries. Wait a few minutes and try again.",
    TooManyRequestsException: "Too many tries. Wait a few minutes and try again.",
    InvalidParameterException: "Check the email address and password.",
  };
  async function call(action, body) {
    if (!cfg.clientId) throw new Error("sign-in isn't set up on this copy of the diary (it works once deployed)");
    let r;
    try {
      r = await fetch(url, { method: "POST", body: JSON.stringify({ ClientId: cfg.clientId, ...body }),
        headers: { "content-type": "application/x-amz-json-1.1", "x-amz-target": `AWSCognitoIdentityProviderService.${action}` } });
    } catch { throw new Error("can't reach the sign-in service. Check your connection."); }
    const j = await r.json().catch(() => ({}));
    if (!r.ok) {
      const type = String(j.__type || "").split("#").pop();
      const e = new Error(plain[type] || j.message || "Sign-in failed.");
      e.type = type;
      throw e;
    }
    return j;
  }
  function keep(res, email) {
    s = { access: res.AccessToken, refresh: res.RefreshToken || s?.refresh, exp: Date.now() + res.ExpiresIn * 1000, email: email || s?.email };
    localStorage.setItem(KEY, JSON.stringify(s));
  }
  function forget() { s = null; localStorage.removeItem(KEY); }

  return {
    get email() { return s?.email || ""; },
    get signedIn() { return !!s?.refresh; },
    async signIn(email, password) {
      const r = await call("InitiateAuth", { AuthFlow: "USER_PASSWORD_AUTH", AuthParameters: { USERNAME: email, PASSWORD: password } });
      keep(r.AuthenticationResult, email);
    },
    signUp: (email, password) => call("SignUp", { Username: email, Password: password, UserAttributes: [{ Name: "email", Value: email }] }),
    confirm: (email, code) => call("ConfirmSignUp", { Username: email, ConfirmationCode: code.trim() }),
    resend: (email) => call("ResendConfirmationCode", { Username: email }),
    // A fresh access token, or null if the session is over.
    async token() {
      if (!s) return null;
      if (s.exp - Date.now() > 60_000) return s.access;
      try {
        const r = await call("InitiateAuth", { AuthFlow: "REFRESH_TOKEN_AUTH", AuthParameters: { REFRESH_TOKEN: s.refresh } });
        keep(r.AuthenticationResult);
        return s.access;
      } catch { forget(); return null; }
    },
    async signOut() {
      const refresh = s?.refresh;
      forget();
      if (refresh) await call("RevokeToken", { Token: refresh }).catch(() => {});   // ends it on the server too
    },
    forget,
  };
})();
