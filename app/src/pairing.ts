export type Pairing = {host: string; port: number; token: string};

// audiohere://<host>:<port>?token=<26 base32>&v=1
export function parsePairingUri(s: string | null | undefined): Pairing | null {
  if (!s) {
    return null;
  }
  const m = /^audiohere:\/\/([^/:?#\s]+):(\d{1,5})\?(.*)$/.exec(s.trim());
  if (!m) {
    return null;
  }
  const port = parseInt(m[2], 10);
  if (port < 1 || port > 65535) {
    return null;
  }
  const params: Record<string, string> = {};
  for (const kv of m[3].split('&')) {
    const i = kv.indexOf('=');
    if (i > 0) {
      params[kv.slice(0, i)] = kv.slice(i + 1);
    }
  }
  if (params.v !== '1') {
    return null;
  }
  const token = (params.token ?? '').toUpperCase();
  if (!/^[A-Z2-7]{26}$/.test(token)) {
    return null;
  }
  return {host: m[1], port, token};
}
