# -*- coding: utf-8 -*-
"""回归：公开体验账号 gk/gk123 可登录、登录页有提示、进度独立且不与 liaoqing 串号。"""
import os
from playwright.sync_api import sync_playwright

BASE = os.environ.get('BASE_URL', 'http://localhost:3100')
ok = 0
bad = 0
def ck(name, cond, extra=''):
    global ok, bad
    if cond: ok += 1; print('  ✓', name)
    else: bad += 1; print('  ✗', name, extra)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=['--no-sandbox'])

    # 登录页应显示公开账号提示，点击可填入
    ctx = b.new_context(viewport={'width': 412, 'height': 915})
    p = ctx.new_page()
    p.goto(BASE + '/', wait_until='domcontentloaded'); p.wait_for_timeout(500)
    pub = p.locator('.auth-public')
    ck('登录页显示公开账号提示', pub.count() == 1 and pub.is_visible())
    ck('提示含账号 gk', 'gk' in (pub.inner_text() if pub.count() else ''))
    p.evaluate('authFillPublic()'); p.wait_for_timeout(200)
    ck('点击填入账号 gk', p.input_value('#auth-l-user') == 'gk')
    ck('点击填入密码 gk123', p.input_value('#auth-l-pass') == 'gk123')
    ctx.close()

    # gk 登录成功，且进度独立（初始为 0，不含 liaoqing 的 9 套记录）
    ctx = b.new_context(viewport={'width': 412, 'height': 915})
    p = ctx.new_page()
    p.goto(BASE + '/', wait_until='domcontentloaded'); p.wait_for_timeout(500)
    p.fill('#auth-l-user', 'gk'); p.fill('#auth-l-pass', 'gk123')
    p.evaluate('authLogin()'); p.wait_for_timeout(2200)
    ck('gk 登录成功进入应用', p.eval_on_selector('#auth-gate', 'e=>getComputedStyle(e).display') == 'none')
    ck('gk 账号名正确', p.evaluate('AUTH_USER&&AUTH_USER.username') == 'gk')
    ck('gk 进度码独立', p.evaluate('AUTH_UID') == 'PUBLICGK0001')
    n = p.evaluate("(()=>{try{const o=JSON.parse(localStorage.getItem('fx_log')||'{}');return Object.values(o).reduce((a,v)=>a+(Array.isArray(v)?v.length:0),0)}catch(e){return -1}})()")
    ck('gk 不继承 liaoqing 的记录（初始为0）', n == 0, 'records=%s' % n)
    ctx.close()

    b.close()
print('\n结果: %d 通过 / %d 失败' % (ok, bad))
raise SystemExit(1 if bad else 0)
