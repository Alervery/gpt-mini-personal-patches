"""Optional route presentation. This module does not open ports or create a proxy."""
SERVER = r'''
function personalIpv6Routes() {
  let configured = {};
  const file = process.env.GPT_MINI_PUBLIC_ROUTES_FILE;
  if (file) try { configured = JSON.parse(fs.readFileSync(file, 'utf8')); } catch {}
  const result = {};
  for (const kind of ['local', 'relay', 'ipv6']) {
    const item = configured[kind];
    let baseUrl = '';
    try {
      const url = new URL(String(item?.baseUrl || ''));
      if (url.username || url.password || url.search || url.hash || url.pathname !== '/') throw Error();
      if (kind === 'ipv6' ? url.protocol !== 'https:' : !['http:', 'https:'].includes(url.protocol)) throw Error();
      baseUrl = url.origin;
    } catch {}
    result[kind] = {available: Boolean(baseUrl && item?.enabled === true), baseUrl,
      reason: baseUrl ? '用户配置；连通性需自行验证' : '未配置自己的服务入口'};
  }
  return result;
}
'''
ROUTE = r'''    // Optional public route menu, behind upstream authorization and lock gates.
    if (req.method === 'GET' && new URL(req.url, 'http://localhost').pathname === '/codex/personal-routes') {
      if (!isAuthorized(req)) return json(res, 401, {ok: false, code: 'UNAUTHORIZED'});
      return json(res, 200, {ok: true, routes: personalIpv6Routes()});
    }
'''
