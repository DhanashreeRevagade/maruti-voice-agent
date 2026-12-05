// Vercel serverless function: gives each visitor a short-lived ticket to a fresh
// LiveKit room. The agent auto-joins every new room. API keys stay on the server.
import { AccessToken } from 'livekit-server-sdk';

// Rate limit: at most 4 new calls per visitor (IP) per 10 minutes, and 60 per 10 minutes overall.
// Kept in memory, so it is per server instance: enough to stop a script from burning the free
// credits, not a security boundary. A shared store (e.g. Upstash Redis) would make it global.
const WINDOW_MS = 10 * 60 * 1000;
const PER_IP = 4;
const GLOBAL = 60;
const hits = new Map();
let global = [];

function allowed(ip, now) {
  global = global.filter((t) => now - t < WINDOW_MS);
  const mine = (hits.get(ip) || []).filter((t) => now - t < WINDOW_MS);
  if (mine.length >= PER_IP || global.length >= GLOBAL) return false;
  mine.push(now); global.push(now); hits.set(ip, mine);
  if (hits.size > 5000) hits.clear();
  return true;
}

export default async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store');
  const { LIVEKIT_API_KEY, LIVEKIT_API_SECRET, LIVEKIT_URL } = process.env;
  if (!LIVEKIT_API_KEY || !LIVEKIT_API_SECRET || !LIVEKIT_URL) {
    return res.status(500).json({ error: 'Server is missing LiveKit settings' });
  }
  const ip = String(req.headers['x-forwarded-for'] || req.socket?.remoteAddress || 'unknown').split(',')[0].trim();
  if (!allowed(ip, Date.now())) {
    return res.status(429).json({ error: 'rate_limited' });
  }
  const room = 'call-' + Math.random().toString(36).slice(2, 10);
  const identity = 'caller-' + Math.random().toString(36).slice(2, 8);
  const at = new AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET, { identity, ttl: '15m' });
  at.addGrant({ room, roomJoin: true, canPublish: true, canSubscribe: true, canPublishData: true });
  return res.status(200).json({ url: LIVEKIT_URL, token: await at.toJwt(), room });
}
