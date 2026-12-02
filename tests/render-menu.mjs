// Runs api/menu-page.js locally, from the repo root: node tests/render-menu.mjs <host> [--fail]
// Prints "<status> <cache-control>" on the first line, then the HTML. --fail makes every Supabase fetch reject.
import handler from '../api/menu-page.js';

if (process.argv.includes('--fail')) globalThis.fetch = () => Promise.reject(new Error('simulated Supabase outage'));
console.error = () => {};  // the handler logs the fallback reason; keep stdout/stderr clean
const headers = {};
const res = {
  setHeader: (k, v) => { headers[k.toLowerCase()] = v; },
  status(code) { this.code = code; return this; },
  send(body) { process.stdout.write(`${this.code} ${headers['cache-control']}\n${body}`); }
};
await handler({ headers: { host: process.argv[2] || '127.0.0.1', 'x-forwarded-proto': 'http' } }, res);
