"""Rebase the personal GPT Mini patches onto an installed version; never restore an old server."""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
ALLOWED = ('server.js', 'public/index.html', 'public/foldable.html')
BLOCK = re.compile(r"(?P<kind>const|var) encoded = \[(?P<data>.*?)\]\.join\(''\);", re.S)


class Incompatible(RuntimeError):
    pass


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def replace_once(source: str, old: str, new: str) -> str:
    count = source.count(old)
    if count != 1:
        raise Incompatible(f'Expected one compatibility anchor, found {count}: {old[:95]}')
    return source.replace(old, new, 1)


def decode(block, compressed=False):
    raw = base64.b64decode(''.join(re.findall(r'"([A-Za-z0-9+/=]+)"', block['data'])), validate=True)
    return (gzip.decompress(raw) if compressed else raw).decode('utf-8')


def repack(wrapper, block, source, compressed=False):
    raw = source.encode('utf-8')
    if compressed:
        raw = gzip.compress(raw, mtime=0)
    encoded = base64.b64encode(raw).decode('ascii')
    lines = ',\n'.join('  "' + encoded[i:i+96] + '"' for i in range(0, len(encoded), 96))
    replacement = block['kind'] + " encoded = [\n" + lines + "\n].join('');"
    return wrapper[:block.start()] + replacement + wrapper[block.end():]


NORMALIZER = r'''function normalizeLocalProjectKey(value) {
  const key = String(value || '');
  let path = key.replace(/\\/g, '/');
  if (/^\/\/\?\/UNC\//i.test(path)) path = '//' + path.slice(8);
  else if (path.startsWith('//?/')) path = path.slice(4);
  if (/^[a-z]:\//i.test(path) || path.startsWith('//')) return path.replace(/\/+$/, '').toLowerCase();
  return key;
}

'''

PAGE = '''function applyCodexDesktopProjectPage(threads = [], limit = DEFAULT_THREAD_LIST_LIMIT, offset = 0) {
  const pinned = [];
  const groups = new Map();
  for (const item of threads) {
    if (item.pinned) { pinned.push(item); continue; }
    const key = item.isProjectThread
      ? (item.isRemoteThread ? item.projectKey : normalizeLocalProjectKey(item.projectKey || item.projectPath || item.cwd))
      : 'conversation';
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(item);
  }
  const buckets = [...groups.values()];
  const ordered = [...pinned];
  const depth = Math.max(0, ...buckets.map(items => items.length));
  for (let index = 0; index < depth; index += 1) {
    for (const items of buckets) if (index < items.length) ordered.push(items[index]);
  }
  return applyThreadListPage(ordered, limit, offset);
}

'''

ROUTE = '''    // Public foldable UI: retain the existing authorization and lock gates.
    if ((req.method === 'GET' || req.method === 'HEAD') && new URL(req.url, 'http://localhost').pathname === '/codex/foldable-ui') {
      if (!isAuthorized(req)) return json(res, 401, { ok: false, code: 'UNAUTHORIZED' });
      const requested = new URL(req.url, 'http://localhost');
      req.url = '/foldable.html' + requested.search;
      return serveStatic(req, res);
    }
'''


def patch_server(wrapper):
    compressed = '// Generated at package time by scripts/build-protected-runtime.js.' in wrapper
    block = next((b for b in BLOCK.finditer(wrapper) if b['kind'] == 'const'), None) if compressed else None
    if compressed and block is None:
        raise Incompatible('Protected runtime encoding changed')
    source = decode(block, True) if compressed else wrapper
    original = source
    if 'function normalizeLocalProjectKey(' not in source:
        source = replace_once(source, 'function listCodexThreads(limit = 80, options = {}) {', NORMALIZER + 'function listCodexThreads(limit = 80, options = {}) {')
    if 'new Set([...options.allowedProjectKeys].map(normalizeLocalProjectKey))' not in source:
        source = replace_once(source, 'options.allowedProjectKeys.size ? options.allowedProjectKeys : null', 'options.allowedProjectKeys.size ? new Set([...options.allowedProjectKeys].map(normalizeLocalProjectKey)) : null')
    if 'allowedProjectKeys.has(normalizeLocalProjectKey(item.projectKey || item.projectPath))' not in source:
        source = replace_once(source, 'allowedProjectKeys.has(item.projectKey || item.projectPath)', 'allowedProjectKeys.has(normalizeLocalProjectKey(item.projectKey || item.projectPath))')
    if 'function applyCodexDesktopProjectPage(' not in source:
        # The first five-row draft is obsolete; do not silently retain that behavior.
        if 'applyCodexDesktopProjectPreviewPage' in source:
            raise Incompatible('Obsolete five-row preview patch: migrate explicitly before applying')
        source = replace_once(source, 'async function listCodexDesktopThreadsForCanary(', PAGE + 'async function listCodexDesktopThreadsForCanary(')
        source = replace_once(source, '  const pageResult = applyThreadListPage(threads, limit, options.offset);', '  const pageResult = applyCodexDesktopProjectPage(threads, limit, options.offset);')
    if "pathname === '/codex/foldable-ui'" not in source:
        anchor = "    if (req.method === 'GET' && req.url.startsWith('/codex/health')) return handleHealth(req, res);"
        source = replace_once(source, anchor, ROUTE + anchor)
    for marker in ['function applyCodexDesktopProjectPage(', 'applyCodexDesktopProjectPage(threads, limit, options.offset)', 'function normalizeLocalProjectKey(', "pathname === '/codex/foldable-ui'"]:
        if source.count(marker) != 1:
            raise Incompatible('Backend patch marker missing or ambiguous: ' + marker)
    result = wrapper if source == original else (repack(wrapper, block, source, True) if compressed else source)
    return result, source


def patch_local_frontend(html):
    for block in BLOCK.finditer(html):
        source = decode(block)
        if 'function renderThreadMenu()' not in source:
            continue
        if 'normalizeLocalProjectKey' in source:
            if "normalizeLocalProjectKey(item.projectKey || item.projectPath || item.cwd || 'project')" not in source:
                raise Incompatible('Partially installed local frontend normalization')
            return html, source
        source = replace_once(source, '    function readOpenProjectKeys() {', NORMALIZER + '    function readOpenProjectKeys() {')
        for old, new in [
            ('keys.filter(Boolean) : []', 'keys.filter(Boolean).map(normalizeLocalProjectKey) : []'),
            ("const currentProjectKey = current?.isProjectThread ? current.projectKey : '';", "const currentProjectKey = current?.isProjectThread && !isRemoteThreadItem(current) ? normalizeLocalProjectKey(current.projectKey || current.projectPath || current.cwd || 'project') : (current?.isProjectThread ? current.projectKey : '');"),
            ("const key = item.projectKey || item.projectPath || item.cwd || 'project';", "const key = normalizeLocalProjectKey(item.projectKey || item.projectPath || item.cwd || 'project');"),
            ("const key = item.projectKey || item.projectPath || item.label || '';", "const key = normalizeLocalProjectKey(item.projectKey || item.projectPath || item.label || '');"),
            ("normalizeProjectOrderText(group.path || group.key || '')", "normalizeProjectOrderText(normalizeLocalProjectKey(group.path || group.key || ''))"),
            ("normalizeProjectOrderText(item.projectPath || '')", "normalizeProjectOrderText(normalizeLocalProjectKey(item.projectPath || ''))"),
        ]:
            if old == "const key = item.projectKey || item.projectPath || item.label || '';":
                if source.count(old) != 2:
                    raise Incompatible('Project list/order anchors changed')
                source = source.replace(old, new)
            else:
                source = replace_once(source, old, new)
        return repack(html, block, source), source
    raise Incompatible('Local frontend structure changed; adapt its grouping logic before installing')


def build_foldable(html):
    if 'foldable-sidebar-js' in html:
        raise Incompatible('Supply the original hosted HTML, not an already patched page')
    hooks = [
        ('if(n||fo.classList.remove("is-open"),n)return x$(e,t,i,a);', 'if(n||window.__gptMiniFoldableSidebarActive||fo.classList.remove("is-open"),n)return x$(e,t,i,a);'),
        ('function fj(){Iq()', 'window.__gptMiniFoldToggle=()=>fj();function fj(){if(window.__gptMiniFoldableSidebarActive){window.clearTimeout(mj);fo.classList.remove("is-closing","is-swiping");const open=!fo.classList.contains("is-open");fo.classList.toggle("is-open",open);if(open){DC({quiet:!0});UC({detectTransitions:!0,renderMenu:"ifChanged"}).catch(()=>{});}return;}Iq()'),
        ('if(window.matchMedia("(min-width: 900px) and (min-height: 650px)").matches){const e=!document.body.classList.contains("desktop-thread-rail-collapsed")', 'if(!window.__gptMiniFoldableSidebarActive&&window.matchMedia("(min-width: 900px) and (min-height: 650px)").matches){const e=!document.body.classList.contains("desktop-thread-rail-collapsed")'),
        ('KA()||fo.contains(e.target)||xe.contains(e.target)', '(KA()||window.__gptMiniFoldableSidebarActive)||fo.contains(e.target)||xe.contains(e.target)'),
        ('r=(t,n,r)=>{const a=fo.classList.contains("is-open"),{rect:i}=o()', 'r=(t,n,r)=>{if(window.__gptMiniFoldableSidebarActive)return;const a=fo.classList.contains("is-open"),{rect:i}=o()'),
    ]
    for old, new in hooks:
        html = replace_once(html, old, new)
    for required in ['id="thread-menu"', 'id="thread-button"', 'class="composer-shell"', 'id="thread"']:
        if required not in html:
            raise Incompatible('Hosted DOM changed: ' + required)
    base = r'''<base href="/" id="mini-fold-document-base"><script id="mini-fold-base">(()=>{const match=location.pathname.match(/^\/codex-mini-beta\/[^/]+/);const base=document.getElementById('mini-fold-document-base');base.href=location.origin+(match?match[0]:'')+'/';window.__gptMiniFoldableSidebarActive=matchMedia('(min-width:600px) and (min-height:480px)').matches;})();</script>'''
    html = replace_once(html, '<head>', '<head>\n' + base)
    css = (HERE / 'assets/foldable-sidebar.css').read_text(encoding='utf-8')
    js = (HERE / 'assets/foldable-sidebar.js').read_text(encoding='utf-8')
    html = replace_once(html, '</head>', '<style id="foldable-sidebar-css">' + css + '</style>\n</head>')
    return replace_once(html, '</body>', '<script id="foldable-sidebar-js">' + js + '</script>\n</body>')


def validate_js(source, node):
    with tempfile.TemporaryDirectory(prefix='gpt-mini-patch-check-') as folder:
        path = Path(folder) / 'check.js'
        path.write_text(source, encoding='utf-8')
        result = subprocess.run([node, '--check', str(path)], capture_output=True, text=True, encoding='utf-8',
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if result.returncode:
            raise Incompatible('JavaScript validation failed: ' + result.stderr[-1500:])


def prepare(root, upstream, node):
    package = json.loads((root / 'package.json').read_text(encoding='utf-8-sig'))
    if package.get('name') != 'codex-mini' or (package.get('version'), package.get('codexMiniVersionTag')) != ('5.11.1', 'v5.11.1a'):
        raise Incompatible('This public patch supports GPT Mini desktop 5.11.1 only; no files were changed')
    if upstream:
        raise Incompatible("Use the matching bundled page from this installation; omit --upstream-html")
    wrapper = (root / 'server.js').read_text(encoding='utf-8')
    server, source = patch_server(wrapper)
    from routes import ROUTE as PUBLIC_ROUTE, SERVER as PUBLIC_SERVER
    if 'function personalIpv6Routes(' in source:
        raise Incompatible('An existing deployment integration is present; use a clean upstream installation')
    health = "    if (req.method === 'GET' && req.url.startsWith('/codex/health')) return handleHealth(req, res);"
    source = replace_once(source, health, PUBLIC_ROUTE + health) + PUBLIC_SERVER
    block = next((b for b in BLOCK.finditer(server) if b['kind'] == 'const'), None)
    server = repack(server, block, source, True) if block else source
    local, js = patch_local_frontend((root / 'public/index.html').read_text(encoding='utf-8'))
    if 'id="public-foldable-patch"' in local:
        raise Incompatible('Input page is already patched; build from its original snapshot')
    # All connection/session/authentication code remains upstream. Only menu presentation changes.
    for old,new in [
        ("      if (!options.keepThreadMenu) threadMenu.classList.remove('is-open');", "      if (!window.__gptMiniFoldableSidebarActive && !options.keepThreadMenu) threadMenu.classList.remove('is-open');"),
        ("    function toggleThreadMenuFromTitle() {", "    window.__gptMiniFoldToggle = () => toggleThreadMenuFromTitle();\n    function toggleThreadMenuFromTitle() {"),
        ("      if (styles.position !== 'fixed') {", "      if (window.__gptMiniFoldableSidebarActive || styles.position !== 'fixed') {"),
        ("      if (!threadMenu.contains(event.target) && !threadButton.contains(event.target) && !newThreadButton.contains(event.target)", "      if (!window.__gptMiniFoldableSidebarActive && !threadMenu.contains(event.target) && !threadButton.contains(event.target) && !newThreadButton.contains(event.target)")
    ]:
        js=replace_once(js,old,new)
    block=next((b for b in BLOCK.finditer(local) if 'function renderThreadMenu()' in decode(b)),None)
    if not block:raise Incompatible('Bundled page payload changed')
    foldable=repack(local,block,js)
    boot="<meta id=\"public-foldable-patch\" content=\"1.0.0\"><script>window.__gptMiniFoldableSidebarActive=matchMedia('(min-width:600px) and (min-height:480px)').matches;</script>"
    css=(HERE/'assets/foldable-sidebar.css').read_text(encoding='utf-8')
    ui=(HERE/'assets/foldable-sidebar.js').read_text(encoding='utf-8')
    routes=(HERE/'assets/route-menu.js').read_text(encoding='utf-8')
    css+='\n'+(HERE/'assets/route-menu.css').read_text(encoding='utf-8')
    foldable=replace_once(foldable,'<head>','<head>\n<base href="/">'+boot+'<script id="personal-route-script">'+routes+'</script>')
    foldable=replace_once(foldable,'</head>','<style id="foldable-sidebar-css">'+css+'</style>\n</head>')
    foldable=replace_once(foldable,'</body>','<script id="foldable-sidebar-js">'+ui+'</script>\n</body>')
    for code in (source,js,ui,routes):validate_js(code,node)
    return {'server.js':server.encode('utf-8'),'public/index.html':local.encode('utf-8'),'public/foldable.html':foldable.encode('utf-8')},package


def restore(root, snapshot):
    record = json.loads((snapshot / 'snapshot.json').read_text(encoding='utf-8'))
    if Path(record['target']).resolve() != root:
        raise Incompatible('Snapshot belongs to a different installation')
    for rel, info in record['files'].items():
        if rel not in ALLOWED:
            raise Incompatible('Unknown snapshot file')
        current = root / rel
        if not current.exists() or digest(current.read_bytes()) != info['installedHash']:
            raise Incompatible('Installation changed since patching; refusing to undo a newer update: ' + rel)
        if info['existed'] and digest((snapshot / rel).read_bytes()) != info['originalHash']:
            raise Incompatible('Corrupt original backup: ' + rel)
    for rel, info in record['files'].items():
        current = root / rel
        if info['existed']:
            shutil.copy2(snapshot / rel, current)
        else:
            current.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['check', 'build', 'apply', 'rollback'])
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--upstream-html', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--snapshot', type=Path)
    parser.add_argument('--node', default=shutil.which('node') or 'node')
    args = parser.parse_args()
    root = args.root.resolve()
    if args.mode == 'rollback':
        if not args.snapshot:
            parser.error('rollback requires --snapshot')
        restore(root, args.snapshot.resolve())
        print('Rollback completed; restart only GPT Mini through its existing control panel.')
        return
    products, package = prepare(root, args.upstream_html, args.node)
    summary = {'compatible': True, 'version': package.get('version'), 'tag': package.get('codexMiniVersionTag'), 'mode': args.mode}
    if args.mode == 'check':
        summary['writesToInstallation'] = False
        print(json.dumps(summary, ensure_ascii=False))
        return
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = (args.out or HERE / 'builds' / stamp).resolve()
    if output == root or root in output.parents or output in root.parents:
        raise Incompatible('Build directory must be separate from the installation')
    output.mkdir(parents=True, exist_ok=False)
    for rel, data in products.items():
        target = output / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    if args.mode == 'apply':
        snapshot = HERE / 'snapshots' / stamp
        record = {'target': str(root), 'version': package.get('version'), 'files': {}}
        for rel, data in products.items():
            target = root / rel
            existed = target.exists()
            record['files'][rel] = {'existed': existed, 'originalHash': digest(target.read_bytes()) if existed else None, 'installedHash': digest(data)}
            if existed:
                backup = snapshot / rel
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, backup)
        snapshot.mkdir(parents=True, exist_ok=True)
        (snapshot / 'snapshot.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
        written = []
        try:
            for rel, data in products.items():
                written.append(rel)
                (root / rel).write_bytes(data)
        except Exception:
            for rel in written:
                if record['files'][rel]['existed']:
                    shutil.copy2(snapshot / rel, root / rel)
                else:
                    (root / rel).unlink(missing_ok=True)
            raise
        summary['snapshot'] = str(snapshot)
        summary['restartRequired'] = True
    summary['output'] = str(output)
    (output / 'build.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (Incompatible, ValueError, OSError) as error:
        print('NOT APPLIED: ' + str(error), file=sys.stderr)
        sys.exit(2)
