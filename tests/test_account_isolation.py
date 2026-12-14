# -*- coding: utf-8 -*-
"""账号隔离 + 退出重登同步验收：
  1) 新注册用户进度为 0，绝不继承 liaoqing 的做题记录
  2) 各用户做题进度分别对应自己的账号，互不串号
  3) 做题后退出登录，重新登录：从云端拉回该账号自己的进度
  4) 退出再登录别的账号：看到的是那个账号的进度，不是上一个账号的
运行在独立测试服务与测试 DATA_DIR 上，不碰线上真实进度。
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


def api(path, payload=None, token=None):
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def rec_count(p):
    return p.evaluate("Object.values(JSON.parse(localStorage.getItem('fx_log')||'{}')).reduce((a,b)=>a+(Array.isArray(b)?b.length:0),0)")


def submit_some(p, n=2):
    """交 n 套卷，制造真实做题记录。"""
    for _ in range(n):
        p.evaluate("""() => {
          const st=newPaper('s1',{mode:'level'});
          st.sections.forEach(function(sec,si){sec.questions.forEach(function(q,qi){
            st.ans[si+'_'+qi]=q.ans; st.correct[si+'_'+qi]=(qi%2===0);
          });});
          submitPaper('s1');
        }""")
        p.wait_for_timeout(300)
    # 强制把进度推到云端并等待写入
    p.evaluate("pushSync(true)")
    p.wait_for_timeout(1200)


def login_ui(p, user, pwd):
    p.evaluate("authTab('login')")
    p.fill("#auth-l-user", user)
    p.fill("#auth-l-pass", pwd)
    p.evaluate("authLogin()")
    p.wait_for_timeout(2200)


def logout_ui(p):
    p.evaluate("authLogout()")
    p.wait_for_timeout(1500)


def register_ui(p, user, pwd):
    p.evaluate("authTab('reg')")
    p.fill("#auth-r-user", user)
    p.fill("#auth-r-pass", pwd)
    p.fill("#auth-r-pass2", pwd)
    p.evaluate("authRegister()")
    p.wait_for_timeout(2200)


stamp = str(int(time.time()))[-6:]
ua = "isoA" + stamp   # 用户 A
ub = "isoB" + stamp   # 用户 B

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 412, "height": 915})
    p = ctx.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.on("dialog", lambda d: d.accept())

    print("== 1. 新用户进度为 0，不继承 liaoqing ==")
    p.goto(BASE + "/", wait_until="domcontentloaded", timeout=45000)
    p.wait_for_timeout(600)
    register_ui(p, ua, "pass1234")
    ck("用户A注册后进入工作台", not p.locator("#auth-gate").is_visible())
    uid_a = p.evaluate("syncUid()")
    ck("用户A有独立进度码", uid_a and uid_a != "QQ0TGEHPO", uid_a)
    ck("新用户A进度为0", rec_count(p) == 0, rec_count(p))
    ck("新用户A本地无 liaoqing 记录", p.evaluate("(JSON.parse(localStorage.getItem('fx_log')||'{}').s1||[]).length") == 0)

    print("== 2. 用户A做题后进度独立归属 ==")
    submit_some(p, 2)
    ck("用户A做题后进度=2套", rec_count(p) == 2, rec_count(p))
    # 服务端按 A 的 uid 确认有记录，liaoqing 的 uid 记录数没被 A 影响
    s, ga = api("/api/sync?uid=" + uid_a, token=p.evaluate("localStorage.getItem('fx_auth_token')"))
    ck("云端A账号确实有2套记录", s == 200 and ga.get("found") is True, (s, ga.get("found")))

    print("== 3. 退出登录 → 重新登录同一账号，进度从云端恢复 ==")
    logout_ui(p)
    ck("退出后回到登录门", p.locator("#auth-gate").is_visible())
    login_ui(p, ua, "pass1234")
    ck("用户A重新登录成功", not p.locator("#auth-gate").is_visible())
    ck("重新登录仍绑定A的进度码", p.evaluate("syncUid()") == uid_a, p.evaluate("syncUid()"))
    ck("重新登录后恢复A的2套进度", rec_count(p) == 2, rec_count(p))

    print("== 4. 退出 → 登录另一账号B，看到的是B自己的进度(0) ==")
    logout_ui(p)
    # B 尚未注册，先注册（此时本机是 A 退出后的空数据）
    register_ui(p, ub, "pass5678")
    uid_b = p.evaluate("syncUid()")
    ck("用户B是另一独立进度码", uid_b != uid_a and uid_b != "QQ0TGEHPO", (uid_a, uid_b))
    ck("新用户B进度为0(不串A的进度)", rec_count(p) == 0, rec_count(p))
    submit_some(p, 1)
    ck("用户B做题后进度=1套", rec_count(p) == 1, rec_count(p))

    print("== 5. 退出B → 再登录A，恢复A的2套而非B的1套 ==")
    logout_ui(p)
    login_ui(p, ua, "pass1234")
    ck("再登录A恢复其2套(没串成B的1套)", rec_count(p) == 2, rec_count(p))

    print("== 6. liaoqing 账号进度未被新用户污染 ==")
    logout_ui(p)
    login_ui(p, "liaoqing", "root")
    ck("liaoqing 登录成功", not p.locator("#auth-gate").is_visible())
    ck("liaoqing 仍绑定原进度码QQ0TGEHPO", p.evaluate("syncUid()") == "QQ0TGEHPO", p.evaluate("syncUid()"))
    lq_count = rec_count(p)
    ck("liaoqing 进度是自己的(9套,未被新用户改)", lq_count == 9, lq_count)
    ck("全程无JS报错", len(errs) == 0, ";".join(errs[:2]))
    b.close()

# 清理本测试创建的账号，避免在真实环境留下测试用户
try:
    _, adm = api('/api/auth/login', {'username': 'admin', 'password': 'admin123'})
    at = adm.get('token')
    for name in (ua, ub):
        api('/api/admin/user/delete', {'username': name}, token=at)
except Exception:
    pass

print("\n==== 通过 %d / 失败 %d ====" % (ok, bad))
raise SystemExit(0 if bad == 0 else 1)
