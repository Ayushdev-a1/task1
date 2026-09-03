const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.trim() || "http://127.0.0.1:8000";
const WS_URL =
  import.meta.env.VITE_WS_URL?.trim() || "ws://127.0.0.1:8000/chat";
const API_KEY = import.meta.env.VITE_API_KEY?.trim() || "";

function withApiKeyQuery(url, apiKey) {
  if (!apiKey) return url;
  const separator = url.includes("?") ? "&" : "?";
  return `${url}${separator}api_key=${encodeURIComponent(apiKey)}`;
}

export const appConfig = {
  apiBaseUrl: API_BASE_URL,
  wsUrl: WS_URL,
  apiKey: API_KEY,
  wsUrlWithApiKey: withApiKeyQuery(WS_URL, API_KEY),
};
