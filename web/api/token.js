// Vercel serverless function: gives each visitor a short-lived ticket to a fresh
// LiveKit room. The agent auto-joins every new room.
import { AccessToken } from 'livekit-server-sdk';

export default async function handler(req, res) {
  const { LIVEKIT_API_KEY, LIVEKIT_API_SECRET, LIVEKIT_URL } = process.env;
  if (!LIVEKIT_API_KEY || !LIVEKIT_API_SECRET || !LIVEKIT_URL) {
    return res.status(500).json({ error: 'Server is missing LiveKit settings' });
  }
  const room = 'call-' + Math.random().toString(36).slice(2, 10);
  const identity = 'caller-' + Math.random().toString(36).slice(2, 8);
  const at = new AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET, { identity, ttl: '15m' });
  at.addGrant({ room, roomJoin: true, canPublish: true, canSubscribe: true, canPublishData: true });
  res.setHeader('Cache-Control', 'no-store');
  return res.status(200).json({ url: LIVEKIT_URL, token: await at.toJwt(), room });
}
