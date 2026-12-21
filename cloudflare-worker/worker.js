// Amazing Pizza - Cloudflare Worker front door for the free ngrok static domain.
//
// Visitors use the stable https://<worker>.<subdomain>.workers.dev URL.
// This Worker fetches the same path from the ngrok tunnel and adds the
// ngrok-skip-browser-warning header server-side, so the ngrok Free "Visit Site"
// interstitial is never shown to visitors.
//
// It also forwards the real visitor IP (CF-Connecting-IP) in X-Client-IP so
// Django rate limiting sees each visitor separately instead of one shared
// ngrok/proxy IP. nginx maps X-Client-IP -> X-Real-IP (fallback: $remote_addr).

const DEFAULT_ORIGIN = 'https://carmaker-purging-hamper.ngrok-free.dev';

function rewriteLocation(location, origin, publicOrigin) {
  if (!location) return location;
  try {
    const target = new URL(location, origin);
    if (target.origin === new URL(origin).origin) {
      return publicOrigin + target.pathname + target.search + target.hash;
    }
  } catch {
    // Leave unusual Location values untouched.
  }
  return location;
}

export default {
  async fetch(request, env) {
    const origin = (env.ORIGIN || DEFAULT_ORIGIN).replace(/\/+$/, '');
    const incomingUrl = new URL(request.url);
    const targetUrl = new URL(incomingUrl.pathname + incomingUrl.search, origin);

    const headers = new Headers(request.headers);
    headers.set('ngrok-skip-browser-warning', 'true');
    headers.set('X-Forwarded-Host', incomingUrl.host);
    headers.set('X-Forwarded-Proto', incomingUrl.protocol.replace(':', ''));
    const visitorIp = request.headers.get('CF-Connecting-IP');
    if (visitorIp) {
      headers.set('X-Client-IP', visitorIp);
    } else {
      headers.delete('X-Client-IP');
    }
    headers.delete('host');

    const upstream = await fetch(targetUrl.toString(), {
      method: request.method,
      headers,
      body: ['GET', 'HEAD'].includes(request.method) ? undefined : request.body,
      redirect: 'manual',
    });

    const location = upstream.headers.get('Location');
    const rewrittenLocation = rewriteLocation(location, origin, incomingUrl.origin);
    if (rewrittenLocation && rewrittenLocation !== location) {
      const responseHeaders = new Headers(upstream.headers);
      responseHeaders.set('Location', rewrittenLocation);
      return new Response(upstream.body, {
        status: upstream.status,
        statusText: upstream.statusText,
        headers: responseHeaders,
      });
    }

    return upstream;
  },
};
