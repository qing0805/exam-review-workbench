# -*- coding: utf-8 -*-
"""个人资料/密码修改（用户自助 + 管理员后台，双向同步）+ 每日做题/番茄时长同步打卡日历并分开展示。"""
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
uname = 'prof' + stamp
_, adm = call('/api/auth/login', {'username': 'admin', 'password': 'admin123'})
at = adm['token']
_, reg = call('/api/auth/register', {'username': uname, 'password': '1234', 'nickname': '旧昵称'})
ut = reg['token']

try:
    print('\n== 1. 用户自助修改昵称 / 密码 + 管理员端同步 ==')
    s, j = call('/api/auth/profile', {'nickname': '新昵称'}, token=ut)
    ck('用户自助改昵称成功', s == 200 and j.get('ok') and j['user'].get('nickname') == '新昵称', (s, j))
    ck('返回用户信息昵称已更新', (j.get('user') or {}).get('nickname') == '新昵称', j)
    s, j = call('/api/auth/me', token=ut)
    ck('/auth/me 同步新昵称', s == 200 and j['user'].get('nickname') == '新昵称', (s, j))
    s, j = call('/api/admin/users', token=at)
    me = next((x for x in j.get('users', []) if x['username'] == uname), {})
    ck('管理员后台看到用户改后的昵称', me.get('nickname') == '新昵称', me)

    s, j = call('/api/auth/profile', {'password': '5678'}, token=ut)
    ck('改密码不带当前密码被拒', s == 400 and not j.get('ok'), (s, j))
    s, j = call('/api/auth/profile', {'oldPassword': 'wrong', 'password': '5678'}, token=ut)
    ck('当前密码错误被拒', s == 400 and not j.get('ok'), (s, j))
    s, j = call('/api/auth/profile', {'oldPassword': '1234', 'password': '5678'}, token=ut)
    ck('正确当前密码可改密', s == 200 and j.get('ok') and j.get('token'), (s, j))
    nt = j.get('token')
    ck('改密后返回新令牌', bool(nt) and nt != ut, 'token changed')
    s, _ = call('/api/auth/me', token=ut)
    ck('改密后旧令牌立即失效', s == 401, s)
    s, _ = call('/api/auth/me', token=nt)
    ck('改密后新令牌仍可用', s == 200, s)
    s, _ = call('/api/auth/login', {'username': uname, 'password': '1234'})
    ck('旧密码无法再登录', s == 401, s)
    s, lj = call('/api/auth/login', {'username': uname, 'password': '5678'})
    ck('新密码可登录', s == 200 and lj.get('ok'), (s, lj))
    ut = lj['token']
    s, j = call('/api/admin/users', token=at)
    me = next((x for x in j.get('users', []) if x['username'] == uname), {})
    ck('管理员后台密码同步为新密码', me.get('password') == '5678', me)

    print('\n== 2. 管理员修改昵称 / 密码 → 用户端同步 ==')
    s, j = call('/api/admin/user/update', {'username': uname, 'nickname': '管理员改名'}, token=at)
    ck('管理员改昵称成功', s == 200 and j.get('ok') and j['user'].get('nickname') == '管理员改名', (s, j))
    s, j = call('/api/auth/me', token=ut)
    ck('用户端 /me 拿到管理员改后的昵称', s == 200 and j['user'].get('nickname') == '管理员改名', (s, j))
    s, j = call('/api/admin/user/update', {'username': uname, 'password': '7788'}, token=at)
    ck('管理员改用户密码成功', s == 200 and j.get('ok'), (s, j))
    s, _ = call('/api/auth/me', token=ut)
    ck('管理员改密后该用户旧令牌失效', s == 401, s)
    s, lj = call('/api/auth/login', {'username': uname, 'password': '7788'})
    ck('管理员改密后新密码可登录', s == 200 and lj.get('ok'), (s, lj))
    ut = lj['token']

    print('\n== 3. 前端：个人资料与密码弹窗 + 同步刷新 ==')
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, args=['--no-sandbox'])
        ctx = b.new_context(viewport={'width': 412, 'height': 915})
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('dialog', lambda d: d.accept())
        pg.goto(BASE + '/', wait_until='domcontentloaded', timeout=45000)
        pg.wait_for_timeout(500)
        pg.fill('#auth-l-user', uname)
        pg.fill('#auth-l-pass', '7788')
        pg.evaluate('authLogin()')
        pg.wait_for_timeout(1600)
        ck('测试用户登录进入工作台', not pg.locator('#auth-gate').is_visible())
        ck('顶栏显示原昵称', pg.locator('#auth-chip-name').inner_text() == '管理员改名',
           pg.locator('#auth-chip-name').inner_text())
        pg.evaluate('authUserMenu()'); pg.wait_for_timeout(200)
        ck('我的账号里有「修改资料 / 密码」入口', pg.locator('button', has_text='修改资料 / 密码').count() >= 1)
        pg.evaluate('authEditProfile()'); pg.wait_for_timeout(200)
        ck('资料弹窗含昵称和密码输入框',
           pg.locator('#pf-nick').count() == 1 and pg.locator('#pf-old').count() == 1
           and pg.locator('#pf-new').count() == 1 and pg.locator('#pf-new2').count() == 1)
        pg.fill('#pf-nick', '前端新昵称')
        old_token = pg.evaluate("localStorage.getItem('fx_auth_token')||''")
        pg.evaluate('authSaveProfile()')
        pg.wait_for_timeout(1000)
        ck('保存后顶栏昵称立即更新', pg.locator('#auth-chip-name').inner_text() == '前端新昵称',
           pg.locator('#auth-chip-name').inner_text())
        s, j = call('/api/admin/users', token=at)
        me = next((x for x in j.get('users', []) if x['username'] == uname), {})
        ck('用户自助改昵称同步到管理员后台', me.get('nickname') == '前端新昵称', me)
        # 前端改密码
        pg.evaluate('authEditProfile()'); pg.wait_for_timeout(200)
        pg.fill('#pf-nick', '前端新昵称')
        pg.fill('#pf-old', '7788')
        pg.fill('#pf-new', 'abcd')
        pg.fill('#pf-new2', 'abcd')
        pg.evaluate('authSaveProfile()')
        pg.wait_for_timeout(1100)
        ck('前端改密后当前设备保持登录', not pg.locator('#auth-gate').is_visible())
        new_token = pg.evaluate("localStorage.getItem('fx_auth_token')||''")
        ck('前端改密后本地令牌已更新', bool(new_token) and new_token != old_token)
        s, j = call('/api/auth/login', {'username': uname, 'password': 'abcd'})
        ck('前端改密后新密码可登录', s == 200 and j.get('ok'), (s, j))
        # 管理员后台改昵称 → 用户端自动同步
        call('/api/admin/user/update', {'username': uname, 'nickname': '后台再改'}, token=at)
        pg.evaluate('authRefreshMe(true)')
        pg.wait_for_timeout(900)
        ck('管理员改昵称后用户端自动同步显示', pg.locator('#auth-chip-name').inner_text() == '后台再改',
           pg.locator('#auth-chip-name').inner_text())
        # 管理员后台改密码 → 用户端旧登录态失效回到登录页
        call('/api/admin/user/update', {'username': uname, 'password': '9999'}, token=at)
        pg.evaluate('authRefreshMe(true)')
        pg.wait_for_timeout(900)
        ck('管理员改密后用户端旧登录态失效回登录页', pg.locator('#auth-gate').is_visible())
        ck('无 JS 异常', len(errs) == 0, ';'.join(errs[:2]))
        ctx.close(); b.close()

    print('\n== 4. 每日时长拆分 + 打卡日历 + 统计页单独显示番茄时长 ==')
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 412, 'height': 915})
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('dialog', lambda d: d.accept())
        pg.route('**/api/sync**', lambda r: r.fulfill(
            status=200, content_type='application/json',
            body='{"ok":true,"found":false}' if r.request.method == 'GET' else '{"ok":true}'))
        pg.goto(BASE + '/?sharecode=TESTPROFTIME&u=TESTPROFTIME', wait_until='domcontentloaded', timeout=45000)
        pg.wait_for_timeout(1400)
        vals = pg.evaluate("""() => {
          const t=todayStr(), d1=dayAdd(t,-1), d2=dayAdd(t,-2);
          const l={};
          l[t]={min:35,count:1,paperMin:20,pomoMin:15,bySub:{s1:35}};
          l[d1]={min:45,count:0,paperMin:45,pomoMin:0,bySub:{s1:45}};
          l[d2]={min:25,count:1,bySub:{s1:25}};   // 旧数据只有 min+count
          jset('fx_pomo_log',l);
          return {dm1:dayMinutes({min:30,count:1}), dm2:dayMinutes({min:30,count:0}),
                  dm3:dayMinutes({min:30,count:1,paperMin:10}), today:pomoToday()};
        }""")
        ck('旧数据按番茄估算拆分', vals['dm1'] == {'total': 30, 'paper': 0, 'pomo': 30, 'count': 1}, vals['dm1'])
        ck('旧数据无番茄时全算做题', vals['dm2']['paper'] == 30 and vals['dm2']['pomo'] == 0, vals['dm2'])
        ck('旧数据有 paperMin 时推算番茄', vals['dm3']['paper'] == 10 and vals['dm3']['pomo'] == 20, vals['dm3'])
        ck('pomoToday 返回拆分时长', vals['today']['min'] == 35 and vals['today']['paperMin'] == 20
           and vals['today']['pomoMin'] == 15, vals['today'])

        pg.evaluate("showView('pomo')"); pg.wait_for_timeout(400)
        stat_txt = pg.locator('#pomo-box .word-stats').inner_text()
        ck('番茄钟页今日统计分开显示总/做题/番茄',
           '35' in stat_txt and '20' in stat_txt and '15' in stat_txt, stat_txt.replace('\n', ' '))
        ck('打卡日历标记纯做题日（不只番茄日）', pg.locator('#pomo-box .pomo-day.on').count() == 3,
           pg.locator('#pomo-box .pomo-day.on').count())
        cal_sum = pg.locator('#pomo-box .pomo-cal-sum').inner_text()
        ck('打卡日历汇总总时长 105 分钟', '105' in cal_sum, cal_sum)
        ck('打卡日历单独显示做题 65′', '做题 65′' in cal_sum, cal_sum)
        ck('打卡日历单独显示番茄 40′', '番茄 40′' in cal_sum, cal_sum)
        y_title = pg.evaluate("() => {const t=dayAdd(todayStr(),-1); return document.querySelector('#pomo-box .pomo-day[title*=\"'+t+'\"]').title;}")
        ck('纯做题日日历提示含做题时长和番茄 0', '做题 45′' in y_title and '番茄 0′' in y_title, y_title)

        # 实际完成番茄后累加进总时长并单独记录番茄
        pg.evaluate("""() => {
          const t=todayStr();
          jset('fx_pomo_log',{[t]:{min:20,count:0,paperMin:20,pomoMin:0,bySub:{s1:20}}});
          recordFocusComplete(25,'s1');
        }""")
        day = pg.evaluate("pomoLog()[todayStr()]")
        ck('完成番茄后总时长 45、做题 20、番茄 25', day.get('min') == 45 and day.get('paperMin') == 20
           and day.get('pomoMin') == 25 and day.get('count') == 1, day)
        pg.evaluate("""() => {
          const t=todayStr();
          jset('fx_pomo_log',{[t]:{min:20,count:0,paperMin:20,pomoMin:0,bySub:{s1:20}}});
          recordPaperStudyTime('s1',{activeMs:10*60000,studyRecorded:false});
        }""")
        day2 = pg.evaluate("pomoLog()[todayStr()]")
        ck('交卷做题后总时长 30、做题 30、番茄保持 0', day2.get('min') == 30 and day2.get('paperMin') == 30
           and day2.get('pomoMin') == 0, day2)

        # 统计页
        pg.evaluate("""() => {
          const t=todayStr(), d1=dayAdd(t,-1), d2=dayAdd(t,-2);
          const l={};
          l[t]={min:35,count:1,paperMin:20,pomoMin:15,bySub:{s1:35}};
          l[d1]={min:45,count:0,paperMin:45,pomoMin:0,bySub:{s1:45}};
          l[d2]={min:25,count:1,pomoMin:25,bySub:{s1:25}};
          jset('fx_pomo_log',l);
          jset('fx_heat_scope','d7');
          showView('stats');
        }""")
        pg.wait_for_timeout(500)
        hero = pg.locator('#stats-box .stat-hero').inner_text()
        ck('统计页总时长 105 分钟', '105' in hero, hero.replace('\n', ' '))
        ck('统计页单独显示做题计时 65 分钟', '做题计时 65 分钟' in hero, hero.replace('\n', ' '))
        ck('统计页单独显示番茄钟专注 40 分钟', '番茄钟专注 40 分钟' in hero, hero.replace('\n', ' '))
        hm_sum = pg.locator('#stats-box .hm-sum').inner_text()
        ck('热力图汇总显示做题 65 / 番茄 40', '做题 65 分' in hm_sum and '番茄 40 分' in hm_sum, hm_sum)
        ck('热力图今天格显示总时长 35′',
           pg.locator('#stats-box .hm-day.is-today .hm-min').inner_text() == '35′',
           pg.locator('#stats-box .hm-day.is-today .hm-min').inner_text())
        ck('热力图今天格另显示番茄 15′',
           pg.locator('#stats-box .hm-day.is-today .hm-pomo').inner_text() == '🍅15′',
           pg.locator('#stats-box .hm-day.is-today .hm-pomo').inner_text())
        ck('每日柱状图含番茄分段', pg.locator('#stats-box .bar-pomo').count() == 2,
           pg.locator('#stats-box .bar-pomo').count())
        ck('每日柱状图含做题分段', pg.locator('#stats-box .bar-paper').count() == 2,
           pg.locator('#stats-box .bar-paper').count())
        ck('无 JS 异常', len(errs) == 0, ';'.join(errs[:2]))
        b.close()
finally:
    try:
        call('/api/admin/user/delete', {'username': uname}, token=at)
    except Exception:
        pass

print('\n结果: %d 通过 / %d 失败' % (ok, bad))
raise SystemExit(1 if bad else 0)
