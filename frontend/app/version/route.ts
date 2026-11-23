// Build identity for deployment checks. No user or runtime configuration is returned.
export const dynamic = 'force-dynamic';
export async function GET() {
  const value = process.env.RITMO_REVISION || '';
  const revision = /^[0-9a-f]{40}$/.test(value) ? value : 'unknown';
  return Response.json({service: 'web', revision}, {headers: {'Cache-Control': 'no-store'}});
}
