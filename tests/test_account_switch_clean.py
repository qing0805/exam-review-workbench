# -*- coding: utf-8 -*-
"""同一浏览器切换账号不串进度：
  1) A 做完题后，不退出、直接清登录态再登录 B —— B 本地必须从 0 开始
  2) B 的云端进度也必须是 0（没把 A 的记录推上去）
  3) A 的云端进度保持不动
  4) 归属标记被改坏时，推送被拦截，不会污染云端
"""
import os, json, time, urllib.request, urllib.error
from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE_URL", "http://localhost:3100")
ok = 0
bad = 0


def ck(name, cond, extra=""):
    global ok, bad
    if cond:
        ok += 1
        print("PASS ", name)
    else:
        bad += 1
        print("FAIL ", name, str(extra)[:300])


def api(path, payload=None, token=None, method=None):
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def rec_count(p):
    return p.evaluate("Object.values(JSON.parse(localStorage.getItem('fx_log')||'{}')).reduce((a,b)=>a+(Array.isArray(b)?b.length:0),0)")


def submit_some(p, n=2):
    for _ in range(n):
        p.evaluate("""() => {
          const st=newPaper('s1',{mode:'level'});
          st.sections.forEach(function(sec,si){sec.questions.forEach(function(q,qi){
            st.ans[si+'_'+qi]=q.ans; st.correct[si+'_'+qi]=(qi%2===0);
          });});
          submitPaper('s1');
        }""")
        p.wait_for_timeout(300)
    p.evaluate("pushSync(true)")
    p.wait_for_timeout(1400)


def cloud_records(token):
    s, j = api('/api/sync', token=token)
    if not j.get('found'):
        return 0
    raw = (j.get('data') or {}).get('fx_log', '')
    if isinstance(raw, str) and raw.startswith('b64:'):
        import base64
        raw = base64.b64decode(raw[4:]).decode('utf-8')
    try:
        o = json.loads(raw or '{}')
        return sum(len(v) for v in o.values() if isinstance(v, list))
    except Exception:
        return 0


tag = str(int(time.time()))[-6:]
ua, ub = 'swa' + tag, 'swb' + tag

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 430, 'height': 900})
    p = ctx.new_page()
    errs = []
    p.on('pageerror', lambda e: errs.append(str(e)))
    p.on('dialog', lambda d: d.accept())
    p.goto(BASE + '/', wait_until='domcontentloaded')
    p.wait_for_timeout(700)

    print('== 1. A 注册并做 2 套 ==')
    p.evaluate("authTab('reg')")
    p.fill('#auth-r-user', ua); p.fill('#auth-r-pass', 'pass1234'); p.fill('#auth-r-pass2', 'pass1234')
    p.evaluate('authRegister()'); p.wait_for_timeout(2200)
    ck('A 登录成功', p.eval_on_selector('#auth-gate', 'e=>getComputedStyle(e).display') == 'none')
    submit_some(p, 2)
    ck('A 本地 2 套', rec_count(p) == 2, rec_count(p))
    tok_a = p.evaluate("localStorage.getItem('fx_auth_token')")
    uid_a = p.evaluate("syncUid()")
    ck('A 云端 2 套', cloud_records(tok_a) == 2, cloud_records(tok_a))

    print('== 2. 不退出，直接清登录态 → 登录门重新出现，本地进度仍在 ==')
    p.evaluate("localStorage.removeItem('fx_auth_token');localStorage.removeItem('fx_auth_user');localStorage.removeItem('fx_auth_owner')")
    p.reload(wait_until='networkidle'); p.wait_for_timeout(900)
    ck('登录门出现', p.eval_on_selector('#auth-gate', 'e=>getComputedStyle(e).display') != 'none')
    ck('本地仍残留 A 的 2 套（模拟旧版切号场景）', rec_count(p) == 2, rec_count(p))

    print('== 3. 登录 B（全新账号）==')
    p.evaluate("authTab('reg')")
    p.fill('#auth-r-user', ub); p.fill('#auth-r-pass', 'pass5678'); p.fill('#auth-r-pass2', 'pass5678')
    p.evaluate('authRegister()'); p.wait_for_timeout(2400)
    ck('B 登录成功', p.eval_on_selector('#auth-gate', 'e=>getComputedStyle(e).display') == 'none')
    ck('B 本地进度清零，不继承 A', rec_count(p) == 0, rec_count(p))
    ck('B 归属标记是自己的 uid', p.evaluate("localStorage.getItem('fx_auth_owner')") == p.evaluate("syncUid()"),
       (p.evaluate("localStorage.getItem('fx_auth_owner')"), p.evaluate("syncUid()")))
    tok_b = p.evaluate("localStorage.getItem('fx_auth_token')")
    ck('B 云端也是 0 套（没把 A 的记录推上去）', cloud_records(tok_b) == 0, cloud_records(tok_b))

    print('== 4. A 的进度不受影响 ==')
    ck('A 云端仍是 2 套', cloud_records(tok_a) == 2, cloud_records(tok_a))

    print('== 5. 归属标记被改坏时阻断推送 ==')
    p.evaluate("localStorage.setItem('fx_auth_owner','SOMEONE_ELSE')")
    ck('归属校验不通过', p.evaluate("syncOwnerOk()") is False)
    p.evaluate("""() => {
      const st=newPaper('s1',{mode:'level'});
      st.sections.forEach(function(sec,si){sec.questions.forEach(function(q,qi){ st.ans[si+'_'+qi]=q.ans; });});
      submitPaper('s1');
    }""")
    p.wait_for_timeout(400)
    p.evaluate("pushSync(true)"); p.wait_for_timeout(1200)
    ck('被拦截后 B 云端仍是 0 套', cloud_records(tok_b) == 0, cloud_records(tok_b))
    ck('全程无 JS 报错', not errs, str(errs[:2]))

    ctx.close()
    b.close()

print('\n==== 通过 %d / 失败 %d ====' % (ok, bad))
raise SystemExit(0 if bad == 0 else 1)
