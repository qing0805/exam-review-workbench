# -*- coding: utf-8 -*-
"""管理员手机端登录：慢 /api/auth/me 迟到响应不能把刚登录的后台踢回登录页；
本地存储被禁用时也能用内存令牌完成登录。"""
import os, asyncio
from playwright.async_api import async_playwright

BASE = os.environ.get('BASE_URL', 'http://localhost:3100')
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
ok = 0; bad = 0
def ck(name, cond, extra=''):
    global ok, bad
    if cond: ok += 1; print('  ✓', name)
    else: bad += 1; print('  ✗', name, extra)

async def ctx_mobile(b):
    return await b.new_context(viewport={'width': 390, 'height': 844},
                               is_mobile=True, has_touch=True, user_agent=UA)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()

        # 1) 手机视口直接登录
        ctx = await ctx_mobile(b); pg = await ctx.new_page()
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        await pg.goto(BASE + '/', wait_until='domcontentloaded'); await pg.wait_for_timeout(800)
        await pg.fill('#auth-l-user', 'admin'); await pg.fill('#auth-l-pass', 'admin123')
        await pg.click('#auth-form-login button[type=submit]'); await pg.wait_for_timeout(2000)
        ck('手机视口管理员登录进入后台', await pg.eval_on_selector('#admin-app', 'e=>getComputedStyle(e).display') == 'block'
           and await pg.eval_on_selector('#auth-gate', 'e=>getComputedStyle(e).display') == 'none')
        ck('后台用户列表已加载', 'admin' in await pg.inner_text('#ad-user-list'))
        ck('登录后错误提示已清空', (await pg.inner_text('#auth-err')).strip() == '', await pg.inner_text('#auth-err'))
        ck('无 JS 报错', not errs, errs)
        await ctx.close()

        # 2) 旧令牌的 /api/auth/me 迟到 2.2 秒才回 401：期间已重新登录，不能被踢出
        ctx = await ctx_mobile(b); pg = await ctx.new_page()
        async def slow_me(route):
            await asyncio.sleep(2.2)
            try:
                await route.fulfill(status=401, content_type='application/json',
                                    body='{"ok":false,"error":"未登录或登录已过期"}')
            except Exception:
                pass
        await pg.route('**/api/auth/me', slow_me)
        await pg.goto(BASE + '/', wait_until='domcontentloaded')
        await pg.evaluate("""() => {
          localStorage.setItem('fx_auth_token','old.expired.token');
          localStorage.setItem('fx_auth_user', JSON.stringify({username:'admin',nickname:'管理员',role:'admin',uid:'ADMINFX0001'}));
        }""")
        await pg.reload(wait_until='domcontentloaded'); await asyncio.sleep(0.2)
        await pg.fill('#auth-l-user', 'admin'); await pg.fill('#auth-l-pass', 'admin123')
        await pg.click('#auth-form-login button[type=submit]'); await asyncio.sleep(0.7)
        ck('重新登录后先进入后台', await pg.eval_on_selector('#admin-app', 'e=>getComputedStyle(e).display') == 'block')
        await asyncio.sleep(2.8)
        ck('旧 me 的 401 迟到后仍留在后台（不闪退）',
           await pg.eval_on_selector('#admin-app', 'e=>getComputedStyle(e).display') == 'block'
           and await pg.eval_on_selector('#auth-gate', 'e=>getComputedStyle(e).display') == 'none')
        ck('新登录令牌未被清掉', bool(await pg.evaluate("localStorage.getItem('fx_auth_token')")) and
           (await pg.evaluate("localStorage.getItem('fx_auth_token')")) != 'old.expired.token')
        ck('用户列表仍可加载', 'admin' in await pg.inner_text('#ad-user-list'))
        await ctx.close()

        # 3) 旧令牌快速失效：正常回登录页并预填账号，再登录仍成功
        ctx = await ctx_mobile(b); pg = await ctx.new_page()
        await pg.goto(BASE + '/', wait_until='domcontentloaded')
        await pg.evaluate("""() => {
          localStorage.setItem('fx_auth_token','old.expired.token');
          localStorage.setItem('fx_auth_user', JSON.stringify({username:'admin',nickname:'管理员',role:'admin',uid:'ADMINFX0001'}));
        }""")
        await pg.reload(wait_until='domcontentloaded'); await pg.wait_for_timeout(1600)
        ck('失效令牌打开时回到登录页', await pg.eval_on_selector('#auth-gate', 'e=>getComputedStyle(e).display') == 'flex')
        ck('登录页账号自动预填', await pg.input_value('#auth-l-user') == 'admin')
        await pg.fill('#auth-l-pass', 'admin123')
        await pg.click('#auth-form-login button[type=submit]'); await pg.wait_for_timeout(1800)
        ck('回登录页后重新登录成功', await pg.eval_on_selector('#admin-app', 'e=>getComputedStyle(e).display') == 'block')
        await ctx.close()

        # 4) 禁用 localStorage（无痕/隐私限制）：用内存令牌仍能登录并进后台
        ctx = await ctx_mobile(b); pg = await ctx.new_page()
        await pg.add_init_script("""
          (function(){
            var deny=function(){ throw new DOMException('The operation is insecure.','SecurityError'); };
            Object.defineProperty(window,'localStorage',{configurable:true,get:function(){ return {
              getItem:deny,setItem:deny,removeItem:deny,clear:deny,key:deny,get length(){return 0;}
            };}});
          })();
        """)
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        await pg.goto(BASE + '/', wait_until='domcontentloaded'); await pg.wait_for_timeout(800)
        await pg.fill('#auth-l-user', 'admin'); await pg.fill('#auth-l-pass', 'admin123')
        await pg.click('#auth-form-login button[type=submit]'); await pg.wait_for_timeout(2000)
        ck('禁用本地存储时仍能登录进后台',
           await pg.eval_on_selector('#admin-app', 'e=>getComputedStyle(e).display') == 'block'
           and await pg.eval_on_selector('#auth-gate', 'e=>getComputedStyle(e).display') == 'none')
        ck('禁用本地存储时用户列表仍能加载（令牌走内存）', 'admin' in await pg.inner_text('#ad-user-list'))
        ck('禁用本地存储无 JS 报错', not errs, errs)
        await ctx.close()

        await b.close()

    print('\n结果: %d 通过 / %d 失败' % (ok, bad))
    raise SystemExit(1 if bad else 0)

asyncio.run(main())
