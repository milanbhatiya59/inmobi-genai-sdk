export function fireBeacon(url: string): void {
  try {
    if (typeof navigator !== "undefined" && navigator.sendBeacon) {
      navigator.sendBeacon(url);
    } else {
      fetch(url, { method: "GET", keepalive: true }).catch(() => {});
    }
  } catch {
    // best-effort
  }
}
