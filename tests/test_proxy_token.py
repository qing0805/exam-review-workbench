# -*- coding: utf-8 -*-
"""公网网关会改写 Authorization 头（Bearer sit_...）时，登录令牌仍能通过 query 参数生效：
管理员后台与普通用户工作台都不会被 401 踢回登录页。"""
import os, json, time, asyncio, urllib.request, urllib.error
from playwright.async_api import async_playwright

BASE = os.environ.get('BASE_URL', 'http://localhost:3100')
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
ok = 0; bad = 0
def ck(name, cond, extra=''):
    global ok, bad
    if cond: ok += 1; print('  ✓', name)
    else: bad += 1; print('  ✗', name, extra)

def call(path, payload=None, token=None):
    h = {'Content-Type': 'application/json'}
    if token: h['Authorization'] = token
    req = urllib.request.Request(BASE + path, json.dumps(payload).encode() if payload is not None else None, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode())
        except Exception: return e.code, {}

async def main():
    _, lg = call('/api/auth/login', {'username': 'admin', 'password': 'admin123'})
    at = lg.get('token', '')
    ck('管理员登录拿到令牌', bool(at))

    # 1) 后端：Authorization 被网关改成平台令牌时，query token 仍通过校验
    s, j = call('/api/auth/me', token='Bearer sit_FAKE_PLATFORM_TOKEN')
    ck('只带假 Authorization 时 401', s == 401, (s, j))
    s, j = call('/api/admin/users?token=' + at, token='Bearer sit_FAKE_PLATFORM_TOKEN')
    ck('假 Authorization + query token 访问后台 200', s == 200 and j.get('ok'), (s, j))
    s, j = call('/api/auth/me?token=' + at, token='Bearer sit_FAKE_PLATFORM_TOKEN')
    ck('假 Authorization + query token 访问 me 200', s == 200 and j.get('ok'), (s, j))
    s, j = call('/api/admin/materials?token=' + at,
                {'name': '代理测试科目', 'text': '这是一段用于验证代理令牌的测试资料正文内容。'},
                token='Bearer sit_FAKE_PLATFORM_TOKEN')
    ck('POST 假 Authorization + query token 可用', s == 200 and j.get('ok'), (s, j))
    mid = j.get('id')
    if mid:
        call('/api/admin/materials/delete?token=' + at, {'id': mid}, token='Bearer sit_FAKE_PLATFORM_TOKEN')

    async with async_playwright() as p:
        b = await p.chromium.launch()

        async def rewrite_auth(route):
            hdr = dict(route.request.headers)
            hdr['authorization'] = 'Bearer sit_REWRITTEN_BY_GATEWAY'
            await route.continue_(headers=hdr)

        # 2) 管理员：手机视口 + 网关改写 Authorization
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, user_agent=UA)
        pg = await ctx.new_page()
        errs = []; api_bad = []
        pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        def on_resp(r):
            if '/api/' in r.url and r.status in (401, 403) and '/api/auth/me' not in r.url:
                api_bad.append((r.status, r.url.split('/api/')[-1][:50]))
        pg.on('response', on_resp)
        await pg.route('**/api/**', rewrite_auth)
        await pg.goto(BASE + '/', wait_until='domcontentloaded'); await pg.wait_for_timeout(800)
        await pg.fill('#auth-l-user', 'admin'); await pg.fill('#auth-l-pass', 'admin123')
        await pg.click('#auth-form-login button[type=submit]'); await pg.wait_for_timeout(2200)
        ck('网关改写 Authorization 时管理员仍进入后台',
           await pg.eval_on_selector('#admin-app', 'e=>getComputedStyle(e).display') == 'block'
           and await pg.eval_on_selector('#auth-gate', 'e=>getComputedStyle(e).display') == 'none')
        ck('后台用户列表正常加载', 'admin' in await pg.inner_text('#ad-user-list'))
        ck('没有接口 401/403', not api_bad, api_bad)
        await ctx.close()

        # 3) 普通用户：同样经过网关改写，进入工作台且不闪退
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, user_agent=UA)
        pg = await ctx.new_page()
        errs2 = []; api_bad2 = []
        pg.on('pageerror', lambda e: errs2.append(str(e)[:200]))
        pg.on('response', lambda r: api_bad2.append((r.status, r.url.split('/api/')[-1][:50]))
               if ('/api/' in r.url and r.status in (401, 403) and '/api/auth/me' not in r.url) else None)
        await pg.route('**/api/**', rewrite_auth)
        await pg.goto(BASE + '/', wait_until='domcontentloaded'); await pg.wait_for_timeout(800)
        await pg.fill('#auth-l-user', 'gk'); await pg.fill('#auth-l-pass', 'gk123')
        await pg.click('#auth-form-login button[type=submit]'); await pg.wait_for_timeout(2500)
        ck('网关改写 Authorization 时普通用户进入工作台',
           await pg.eval_on_selector('.app', 'e=>getComputedStyle(e).display') == 'block'
           and await pg.eval_on_selector('#auth-gate', 'e=>getComputedStyle(e).display') == 'none')
        await pg.wait_for_timeout(2500)
        ck('停留数秒后仍未被踢回登录页',
           await pg.eval_on_selector('.app', 'e=>getComputedStyle(e).display') == 'block'
           and await pg.eval_on_selector('#auth-gate', 'e=>getComputedStyle(e).display') == 'none')
        ck('普通用户没有接口 401/403', not api_bad2, api_bad2)
        ck('无 JS 报错', not errs and not errs2, errs + errs2)
        await ctx.close()

        await b.close()

    print('\n结果: %d 通过 / %d 失败' % (ok, bad))
    raise SystemExit(1 if bad else 0)

asyncio.run(main())
