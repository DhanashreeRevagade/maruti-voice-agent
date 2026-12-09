// Vercel serverless function: gives each visitor a short-lived ticket to a fresh
// LiveKit room. The agent auto-joins every new room. API keys stay on the server.
import { AccessToken, RoomServiceClient } from 'livekit-server-sdk';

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
  if (req.query && req.query.warm) return warm(res, ip);
  if (!allowed(ip, Date.now())) {
    return res.status(429).json({ error: 'rate_limited' });
  }
  const room = 'call-' + Math.random().toString(36).slice(2, 10);
  const identity = 'caller-' + Math.random().toString(36).slice(2, 8);
  const at = new AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET, { identity, ttl: '15m' });
  at.addGrant({ room, roomJoin: true, canPublish: true, canSubscribe: true, canPublishData: true });
  return res.status(200).json({ url: LIVEKIT_URL, token: await at.toJwt(), room });
}

// Wake-up ping, sent when someone opens the page. On LiveKit's free plan the agent sleeps when no
// call is running, and waking it took 30+ seconds on 9 Dec 2026. Creating a tiny "warm-" room
// makes LiveKit start the agent while the visitor is still reading, so Start call is quick. The
// agent never joins that room (no free agent minutes used). The room must outlive a full cold
// start: with the old 20 s it closed before the agent arrived. At most one ping every 30 s per
// server, 3 per visitor per 10 min. The "Keep Riya awake" workflow sends the same kind of room.
const WARM_ROOM_SECONDS = 120;
let lastWarm = 0;
const warmHits = new Map();
async function warm(res, ip) {
  const now = Date.now();
  const mine = (warmHits.get(ip) || []).filter((t) => now - t < WINDOW_MS);
  if (now - lastWarm < 30 * 1000 || mine.length >= 3) return res.status(200).json({ warm: 'skipped' });
  lastWarm = now; mine.push(now); warmHits.set(ip, mine);
  if (warmHits.size > 5000) warmHits.clear();
  const { LIVEKIT_API_KEY, LIVEKIT_API_SECRET, LIVEKIT_URL } = process.env;
  try {
    const svc = new RoomServiceClient(LIVEKIT_URL.replace(/^ws/, 'http'), LIVEKIT_API_KEY, LIVEKIT_API_SECRET);
    await svc.createRoom({ name: 'warm-' + Math.random().toString(36).slice(2, 10), emptyTimeout: WARM_ROOM_SECONDS, departureTimeout: 5 });
    return res.status(200).json({ warm: 'sent' });
  } catch (e) {
    return res.status(200).json({ warm: 'failed' });
  }
}
