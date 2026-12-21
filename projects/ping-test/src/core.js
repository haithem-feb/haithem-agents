export function ping(payload) {
  if (typeof payload !== "string" || payload.length === 0) {
    throw new TypeError("payload must be a non-empty string");
  }
  return "pong";
}