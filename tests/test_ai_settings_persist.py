# -*- coding: utf-8 -*-
"""AI 阅卷设置按账号保存在本机：退出/重新登录/刷新后无需重填；不串到别的账号、不上传云端。"""
import os, json, time, urllib.request, urllib.error
from playwright.sync_api import sync_playwright

BASE = os.environ.get('BASE_URL', 'http://localhost:3000')
ok = 0; bad = 0


def ck(name, cond, extra=''):
    global ok, bad
    if cond:
        ok += 1; print('  ✓', name)
    else:
        bad += 1; print('  ✗', name, extra)


def call(path, payload=None, token=None):
    h = {'Content-Type': 'application/json'}
    if token:
        h['Authorization'] = 'Bearer ' + token
    data = json.dumps(payload, ensure_ascii=False).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode())
        except Exception:
            return e.code, {}


stamp = str(int(time.time()))[-6:]
ua, ub = 'aikeyA' + stamp, 'aikeyB' + stamp
_, adm = call('/api/auth/login', {'username': 'admin', 'password': 'admin123'})
at = adm['token']
_, ra = call('/api/auth/register', {'username': ua, 'password': '1234', 'nickname': '账号A'})
_, rb = call('/api/auth/register', {'username': ub, 'password': '1234', 'nickname': '账号B'})
uid_a, uid_b = ra['user']['uid'], rb['user']['uid']
CFG_A = {'endpoint': 'https://api.deepseek.com/v1', 'model': 'deepseek-chat', 'apikey': 'sk-test-A-' + stamp}
CFG_B = {'endpoint': 'https://dashscope.aliyuncs.com/compatible-mode/v1', 'model': 'qwen-vl-max-latest', 'apikey': 'sk-test-B-' + stamp}


def login(pg, user):
    pg.wait_for_selector('#auth-l-user', state='visible', timeout=15000)
    pg.fill('#auth-l-user', user)
    pg.fill('#auth-l-pass', '1234')
    pg.evaluate('authLogin()')
    pg.wait_for_function('!document.getElementById("auth-gate") || document.getElementById("auth-gate").style.display==="none"', timeout=15000)
    pg.wait_for_timeout(900)


def logout(pg):
    pg.evaluate('authLogout()')
    pg.wait_for_timeout(1400)
    pg.wait_for_selector('#auth-l-user', state='visible', timeout=15000)


try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, args=['--no-sandbox'])
        ctx = b.new_context(viewport={'width': 412, 'height': 915})
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('dialog', lambda d: d.accept())
        pg.goto(BASE + '/', wait_until='domcontentloaded', timeout=45000)
        pg.wait_for_timeout(700)

        print('\n== 1. 账号 A 填写 AI 设置并按账号保存 ==')
        login(pg, ua)
        pg.evaluate('saveAI(%s)' % json.dumps(CFG_A))
        pg.wait_for_timeout(200)
        st = pg.evaluate("""() => ({
          legacy: localStorage.getItem('fx_ai_cfg'),
          mine: localStorage.getItem('fx_ai_cfg_'+AUTH_UID),
          key: aiCfgStorageKey(), uid: AUTH_UID, ready: aiReady(), cfg: getAI()
        })""")
        ck('配置存到当前账号专属键', st['key'] == 'fx_ai_cfg_' + uid_a and st['mine'] is not None, st['key'])
        ck('不再写全局键', st['legacy'] is None, st['legacy'])
        ck('getAI 读到刚保存的 Key', st['ready'] and st['cfg'].get('apikey') == CFG_A['apikey'], st['cfg'])
        ck('AI 配置不进入同步数据（普通/精简）',
           pg.evaluate("""() => { const a=syncCollect(false), c=syncCollect(true);
             const has=o=>Object.keys(o).some(k=>k.indexOf('fx_ai_cfg')===0);
             return !has(a) && !has(c); }"""))
        ck('同步数据里不含 Key 明文',
           pg.evaluate("""(k) => { const s=JSON.stringify(syncCollect(false))+JSON.stringify(syncCollect(true));
             return s.indexOf(k) < 0; }""", CFG_A['apikey']))

        print('\n== 2. 刷新页面 / 退出再登录，无需重填 ==')
        pg.reload(wait_until='domcontentloaded')
        pg.wait_for_timeout(1200)
        ck('刷新后仍自动读取 AI 配置', pg.evaluate('aiReady() && getAI().apikey') == CFG_A['apikey'])
        logout(pg)
        ck('退出登录后本机仍保留 A 的配置', pg.evaluate("localStorage.getItem(%s)!==null" % json.dumps('fx_ai_cfg_' + uid_a)))
        login(pg, ua)
        ck('重新登录 A 后无需重填，aiReady 为真', pg.evaluate('aiReady()') is True)
        ck('重新登录 A 后 Key 与原来一致', pg.evaluate('getAI().apikey') == CFG_A['apikey'])
        pg.evaluate('openAISettings()'); pg.wait_for_timeout(250)
        ck('设置弹窗自动带出已保存的 Key', pg.input_value('#ai-apikey') == CFG_A['apikey'])
        ck('设置弹窗带出已保存的接口/模型',
           pg.input_value('#ai-endpoint') == CFG_A['endpoint'] and pg.input_value('#ai-model') == CFG_A['model'])
        pg.evaluate('closeCfg()')

        print('\n== 3. 换账号互不串 Key ==')
        logout(pg)
        login(pg, ub)
        ck('账号 B 默认没有 AI 配置（不继承 A 的 Key）', pg.evaluate('aiReady()') is False, pg.evaluate('getAI()'))
        pg.evaluate('saveAI(%s)' % json.dumps(CFG_B))
        pg.wait_for_timeout(200)
        ck('B 的配置存到 B 自己名下',
           pg.evaluate("localStorage.getItem('fx_ai_cfg_'+AUTH_UID)!==null") and pg.evaluate('getAI().apikey') == CFG_B['apikey'])
        ck('B 保存不影响 A 的配置',
           pg.evaluate("localStorage.getItem(%s)" % json.dumps('fx_ai_cfg_' + uid_a)) is not None
           and CFG_A['apikey'] in pg.evaluate("localStorage.getItem(%s)" % json.dumps('fx_ai_cfg_' + uid_a)))
        logout(pg)
        login(pg, ua)
        ck('切回 A 仍是 A 自己的 Key', pg.evaluate('getAI().apikey') == CFG_A['apikey'])
        logout(pg)
        login(pg, ub)
        ck('切回 B 仍是 B 自己的 Key', pg.evaluate('getAI().apikey') == CFG_B['apikey'])

        print('\n== 4. 旧版全局配置自动迁移 + 清空配置 ==')
        pg.evaluate("""(cfg) => {
          localStorage.removeItem('fx_ai_cfg_'+AUTH_UID);
          localStorage.setItem('fx_ai_cfg', JSON.stringify(cfg));
          authApplyUser(AUTH_USER);
        }""", {'endpoint': 'https://old.example/v1', 'model': 'old-model', 'apikey': 'sk-legacy'})
        pg.wait_for_timeout(200)
        mig = pg.evaluate("""() => ({legacy: localStorage.getItem('fx_ai_cfg'),
          mine: localStorage.getItem('fx_ai_cfg_'+AUTH_UID), key: getAI().apikey})""")
        ck('旧全局配置迁移到当前账号名下', mig['legacy'] is None and mig['key'] == 'sk-legacy'
           and mig['mine'] and 'sk-legacy' in mig['mine'], mig)
        pg.evaluate('clearAISettings()'); pg.wait_for_timeout(300)
        ck('清空本账号配置后 aiReady 为假', pg.evaluate('aiReady()') is False)
        ck('清空只影响当前账号，A 的配置仍在',
           pg.evaluate("localStorage.getItem(%s)!==null" % json.dumps('fx_ai_cfg_' + uid_a)))
        logout(pg)
        login(pg, ua)
        ck('A 重新登录后配置依旧存在（未被 B 清空影响）', pg.evaluate('getAI().apikey') == CFG_A['apikey'])

        ck('全程无 JS 异常', len(errs) == 0, ';'.join(errs[:2]))
        ctx.close(); b.close()
finally:
    try:
        call('/api/admin/user/delete', {'username': ua}, token=at)
        call('/api/admin/user/delete', {'username': ub}, token=at)
    except Exception:
        pass

print('\n结果: %d 通过 / %d 失败' % (ok, bad))
raise SystemExit(1 if bad else 0)
