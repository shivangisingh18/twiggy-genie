// Only the host has a bearer token. Guests receive a separate add-only invite.
export async function api(path, body, options = {}) {
  const token = localStorage.getItem("twiggy-token");
  const res = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...options.headers,
    },
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = (await res.json().catch(() => ({}))).detail;
    if (res.status === 401 && path !== "login")
      localStorage.removeItem("twiggy-token");
    throw Error(
      Array.isArray(detail)
        ? detail[0].msg
        : detail || "Could not connect. Try again.",
    );
  }
  if (path === "chat" || path === "events") return res;
  return res.json();
}

export async function readLines(response, callback) {
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    const lines = (buffer + value).split("\n");
    buffer = lines.pop();
    for (const line of lines) {
      if (line && !line.startsWith(":"))
        callback(JSON.parse(line.replace(/^data: /, "")));
    }
  }
}
