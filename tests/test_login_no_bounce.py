# -*- coding: utf-8 -*-
"""回归：登录成功后不应整页 reload、不应弹回登录页；me 接口抖动时也不弹回。"""
import os
from playwright.sync_api import sync_playwright

BASE = os.environ.get('BASE_URL', 'http://localhost:3100')
ok = 0
bad = 0

def ck(name, cond, extra=''):
    global ok, bad
    if cond:
        ok += 1; print('  ✓', name)
    else:
        bad += 1; print('  ✗', name, extra)

with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True, args=['--no-sandbox'])

    # 场景1：正常登录有云端进度的账号，不应整页 reload
    ctx = browser.new_context(viewport={'width': 412, 'height': 915})
    p = ctx.new_page()
    navs = []
    mes = []
    p.on('framenavigated', lambda f: navs.append(f.url) if f == p.main_frame else None)
    p.on('response', lambda r: mes.append(r.status) if '/api/auth/me' in r.url else None)
    p.goto(BASE + '/', wait_until='domcontentloaded')
    p.wait_for_timeout(500)
    p.fill('#auth-l-user', 'liaoqing')
    p.fill('#auth-l-pass', 'root')
    p.evaluate('authLogin()')
    p.wait_for_timeout(2500)
    ck('登录门已关闭', p.eval_on_selector('#auth-gate', 'e=>getComputedStyle(e).display') == 'none')
    ck('登录后未发生整页 reload（导航仅 1 次）', len(navs) == 1, str(navs))
    ck('登录后未触发 me 二次校验', len(mes) == 0, str(mes))
    ck('本机已带令牌', bool(p.evaluate("localStorage.getItem('fx_auth_token')")))
    n = p.evaluate("(()=>{try{const o=JSON.parse(localStorage.getItem('fx_log')||'{}');return Object.values(o).reduce((a,v)=>a+(Array.isArray(v)?v.length:0),0)}catch(e){return -1}})()")
    ck('本账号云端进度已加载', n > 0, 'records=%s' % n)
    ctx.close()

    # 场景2：me 接口失败（网络抖动）时，不应清 token 弹回登录页
    ctx = browser.new_context(viewport={'width': 412, 'height': 915})
    p = ctx.new_page()
    p.route('**/api/auth/me', lambda route: route.fulfill(
        status=500, content_type='application/json',
        body='{"ok":false,"error":"server glitch"}'))
    p.goto(BASE + '/', wait_until='domcontentloaded')
    p.wait_for_timeout(500)
    p.fill('#auth-l-user', 'liaoqing')
    p.fill('#auth-l-pass', 'root')
    p.evaluate('authLogin()')
    p.wait_for_timeout(2500)
    ck('me 失败时仍停留在应用内', p.eval_on_selector('#auth-gate', 'e=>getComputedStyle(e).display') == 'none')
    ck('me 失败时令牌未被清空', bool(p.evaluate("localStorage.getItem('fx_auth_token')")))
    ck('me 失败时账号仍正确', p.evaluate('AUTH_USER&&AUTH_USER.username') == 'liaoqing')
    ctx.close()

    browser.close()

print('\n结果: %d 通过 / %d 失败' % (ok, bad))
raise SystemExit(1 if bad else 0)
