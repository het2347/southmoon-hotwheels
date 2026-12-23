/**
 * API helper for SouthMoon Hot Wheels Store.
 * Supports both HttpOnly cookies and Bearer token auth cleanly.
 */
(function () {
  const TOKEN_KEY = "southmoon_auth_token";
  const USER_KEY = "southmoon_user";

  function getBaseUrl() {
    return (window.SOUTHMOON_CONFIG && window.SOUTHMOON_CONFIG.API_BASE_URL) || "http://localhost:5000/api";
  }

  function getToken() {
    try {
      return localStorage.getItem(TOKEN_KEY) || "";
    } catch {
      return "";
    }
  }

  function setSession(token, user) {
    try {
      if (token) localStorage.setItem(TOKEN_KEY, token);
      if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
    } catch {
      // ignore storage errors
    }
  }

  function clearSession() {
    try {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
    } catch {
      // ignore
    }
  }

  function getCachedUser() {
    try {
      const raw = localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  async function request(path, options = {}) {
    const headers = { ...(options.headers || {}) };
    const isFormData = options.body instanceof FormData;
    if (!isFormData && options.body && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    const token = getToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    const fetchOpts = {
      method: options.method || "GET",
      headers,
      credentials: "include",
    };
    if (options.body) {
      fetchOpts.body = isFormData ? options.body : JSON.stringify(options.body);
    }

    let response;
    try {
      response = await fetch(`${getBaseUrl()}${path}`, fetchOpts);
    } catch {
      const err = new Error("Unable to reach the SouthMoon server. Make sure the backend is running.");
      err.status = 0;
      throw err;
    }

    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = { success: false, message: "Unexpected server response." };
    }

    if (!response.ok || payload.success === false) {
      const err = new Error(payload.message || `Request failed (${response.status})`);
      err.status = response.status;
      err.code = payload.code;
      err.errors = payload.errors;
      throw err;
    }

    return payload;
  }

  window.SM_API = {
    get: (path) => request(path, { method: "GET" }),
    post: (path, body) => request(path, { method: "POST", body }),
    patch: (path, body) => request(path, { method: "PATCH", body }),
    del: (path) => request(path, { method: "DELETE" }),
    upload: (path, formData) => request(path, { method: "POST", body: formData }),
    getToken,
    setSession,
    clearSession,
    getCachedUser,
  };
})();
