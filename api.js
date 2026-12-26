// ArogyaX API client — fetch wrapper with credentials + JWT CSRF double-submit.
// The access token lives in an HttpOnly cookie; only the CSRF token is readable here.
(function () {
  const defaultBase =
    window.location.port === "5000" && window.location.protocol.startsWith("http")
      ? window.location.origin
      : "http://127.0.0.1:5000";
  const BASE = (
    window.AROGYAX_API_BASE ||
    localStorage.getItem("arogyax_api_base") ||
    defaultBase
  ).replace(/\/+$/, "");

  function csrfToken() {
    const match = document.cookie.match(/(?:^|;\s*)csrf_access_token=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : "";
  }

  async function request(method, path, options) {
    options = options || {};
    const headers = {};
    const csrf = csrfToken();
    if (csrf) headers["X-CSRF-Token"] = csrf;
    let body;
    if (options.json !== undefined) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(options.json);
    } else if (options.form !== undefined) {
      body = options.form;
    }
    try {
      const res = await fetch(BASE + path, { method, headers, body, credentials: "include" });
      let data = null;
      try {
        data = await res.json();
      } catch {
        data = null;
      }
      return { status: res.status, ok: res.ok, data };
    } catch (networkError) {
      return {
        status: 0,
        ok: false,
        data: { error: "Cannot reach the ArogyaX API. Is the Flask server running?" },
      };
    }
  }

  window.ArogyaAPI = {
    base: BASE,
    get: (path) => request("GET", path),
    post: (path, json) => request("POST", path, { json: json === undefined ? {} : json }),
    postForm: (path, form) => request("POST", path, { form }),
    put: (path, json) => request("PUT", path, { json: json === undefined ? {} : json }),
    putForm: (path, form) => request("PUT", path, { form }),
    del: (path) => request("DELETE", path),
  };
})();
