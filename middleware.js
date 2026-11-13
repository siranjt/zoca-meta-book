// Site-wide password (HTTP Basic Auth). Username can be anything; the password is env DASHBOARD_PASSWORD.
// /api/cron is excluded: Vercel Cron cannot send a password, so that function checks CRON_SECRET itself.
export const config = { matcher: ['/((?!api/cron).*)'] };

export default function middleware(request) {
  const password = process.env.DASHBOARD_PASSWORD;
  if (!password) {
    return new Response('Setup needed: DASHBOARD_PASSWORD is not set in Vercel.', { status: 503 });
  }
  const auth = request.headers.get('authorization') || '';
  if (auth.startsWith('Basic ')) {
    try {
      const decoded = atob(auth.slice(6));
      if (decoded.slice(decoded.indexOf(':') + 1) === password) return; // continue to the page / API
    } catch (e) { /* fall through to the prompt */ }
  }
  return new Response('Password required', {
    status: 401,
    headers: { 'WWW-Authenticate': 'Basic realm="Zoca Meta Book", charset="UTF-8"' },
  });
}
