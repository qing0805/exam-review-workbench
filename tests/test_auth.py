# -*- coding: utf-8 -*-
"""账号系统验收测试：登录 / 注册 / 管理员 / 进度隔离 / 前端登录门。

用法：
  BASE_URL=http://localhost:3100 python3 tests/test_auth.py
测试账号注册使用独立账号名，不改动真实 liaoqing / admin 账号的进度。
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


def call(path, payload=None, token=None):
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


print("== 1. 账号 API ==")
s, j = call("/api/auth/config")
ck("配置接口可用", s == 200 and j.get("auth") is True, (s, j))

s, j = call("/api/auth/login", {"username": "liaoqing", "password": "root"})
ck("liaoqing/root 登录成功", s == 200 and j.get("ok") and j["user"]["uid"] == "QQ0TGEHPO", (s, j))
ck("liaoqing 绑定原有进度码", j.get("user", {}).get("uid") == "QQ0TGEHPO", j)
li_token = j.get("token", "")

s, j = call("/api/auth/login", {"username": "liaoqing", "password": "wrong"})
ck("错误密码被拒", s == 401 and j.get("ok") is False, (s, j))

s, j = call("/api/auth/me", token=li_token)
ck("令牌可查询当前账号", s == 200 and j["user"]["username"] == "liaoqing", (s, j))

s, j = call("/api/auth/login", {"username": "admin", "password": "admin123"})
ck("管理员账号登录成功", s == 200 and j["user"]["role"] == "admin", (s, j))
admin_token = j.get("token", "")

s, j = call("/api/admin/users", token=admin_token)
users = {u["username"]: u for u in j.get("users", [])}
ck("管理员可查看全部账号", s == 200 and "liaoqing" in users and "admin" in users, (s, j))
ck("管理员可见账号密码", users.get("liaoqing", {}).get("password") == "root"
   and users.get("admin", {}).get("password") == "admin123", users)
ck("管理员可见记录数", isinstance(users.get("liaoqing", {}).get("records"), int), users)

s, j = call("/api/admin/users", token=li_token)
ck("普通用户访问管理接口被拒", s == 403, (s, j))

print("== 2. 注册与隔离 ==")
uname = "testauth" + str(int(time.time()))[-6:]
s, j = call("/api/auth/register", {"username": uname, "password": "5678"})
ck("新用户注册成功", s == 200 and j.get("ok") and j["user"]["role"] == "user", (s, j))
new_token = j.get("token", "")
new_uid = j.get("user", {}).get("uid", "")
ck("新用户分配独立进度码", len(new_uid) >= 6 and new_uid != "QQ0TGEHPO", new_uid)

s, j = call("/api/auth/register", {"username": uname, "password": "5678"})
ck("重复账号注册被拒", s == 409, (s, j))
s, j = call("/api/auth/register", {"username": "x", "password": "5678"})
ck("非法账号名被拒", s == 400, (s, j))
s, j = call("/api/auth/register", {"username": "validname", "password": "123"})
ck("过短密码被拒", s == 400, (s, j))

# 用令牌访问同步：即使请求里塞了别人的 uid，也只返回本账号的数据（不串号）
s, w = call("/api/sync", {"uid": new_uid, "data": {"fx_log": "b64:eyJzMSI6W119", "fx_authprobe": "yes"}}, token=new_token)
ck("新用户写入自己的进度", s == 200 and w.get("ok"), (s, w))
s, g = call("/api/sync?uid=QQ0TGEHPO", token=new_token)
ck("新用户带别人的 uid 只读到自己的进度", s == 200 and g.get("found")
   and g.get("data", {}).get("fx_authprobe") == "yes", (s, g))
s, g = call("/api/sync?uid=FAKEUID99", token=new_token)
ck("带错误 uid 仍返回本账号数据", s == 200 and g.get("found")
   and g.get("data", {}).get("fx_authprobe") == "yes", (s, g))
s, g = call("/api/sync?uid=" + new_uid, token=li_token)
ck("liaoqing 读不到新用户进度", s == 200 and not g.get("data", {}).get("fx_authprobe"), (s, g))

print("== 3. 前端登录门与进度隔离 ==")
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 412, "height": 915})
    p = ctx.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.on("dialog", lambda d: d.accept())

    # 未登录：显示登录门
    p.goto(BASE + "/", wait_until="domcontentloaded", timeout=45000)
    p.wait_for_timeout(600)
    ck("未登录显示登录门", p.locator("#auth-gate").is_visible())
    ck("默认显示登录表单", p.locator("#auth-form-login").is_visible())

    # 切到注册页
    p.evaluate("authTab('reg')")
    ck("可切换到注册表单", p.locator("#auth-form-reg").is_visible())

    # 错误密码登录
    p.evaluate("authTab('login')")
    p.fill("#auth-l-user", "liaoqing")
    p.fill("#auth-l-pass", "wrongpass")
    p.evaluate("authLogin()")
    p.wait_for_timeout(700)
    ck("前端错误密码有提示", "错误" in (p.locator("#auth-err").inner_text() or ""),
       p.locator("#auth-err").inner_text())
    ck("错误密码后仍在登录门", p.locator("#auth-gate").is_visible())

    # 正确登录 liaoqing
    p.fill("#auth-l-pass", "root")
    p.evaluate("authLogin()")
    p.wait_for_timeout(2500)
    ck("liaoqing 登录后进入工作台", not p.locator("#auth-gate").is_visible())
    ck("登录后顶栏显示账号", "清" in (p.locator("#auth-chip-name").inner_text() or ""),
       p.locator("#auth-chip-name").inner_text())
    ck("登录态写入本地", p.evaluate("localStorage.getItem('fx_auth_token')||''").startswith("eyJ"))
    ck("绑定进度码正确", p.evaluate("syncUid()") == "QQ0TGEHPO", p.evaluate("syncUid()"))
    ck("登录后首页正常渲染", p.evaluate("document.getElementById('dash-box').innerText.length") > 20)
    ck("无 JS 报错", len(errs) == 0, ";".join(errs[:2]))

    # 退出登录
    p.evaluate("authLogout()")
    p.wait_for_timeout(1200)
    ck("退出后回到登录门", p.locator("#auth-gate").is_visible())
    ck("退出后本地令牌清空", p.evaluate("localStorage.getItem('fx_auth_token')") is None)

    # 新用户注册（前端）
    ru = "ftest" + str(int(time.time()))[-5:]
    p.evaluate("authTab('reg')")
    p.fill("#auth-r-user", ru)
    p.fill("#auth-r-pass", "abcd")
    p.fill("#auth-r-pass2", "abcd")
    p.evaluate("authRegister()")
    p.wait_for_timeout(2500)
    ck("前端注册后进入工作台", not p.locator("#auth-gate").is_visible())
    ck("新账号进度码不同于 liaoqing", p.evaluate("syncUid()") != "QQ0TGEHPO", p.evaluate("syncUid()"))
    ck("新账号无做题记录", p.evaluate("Object.values(JSON.parse(localStorage.getItem('fx_log')||'{}')).reduce((a,b)=>a+b.length,0)") == 0)
    ck("新账号无 JS 报错", len(errs) == 0, ";".join(errs[:2]))
    b.close()

# 清理本测试创建的账号，避免在真实环境留下测试用户
try:
    _, adm = call('/api/auth/login', {'username': 'admin', 'password': 'admin123'})
    at = adm.get('token')
    for name in (uname, ru):
        call('/api/admin/user/delete', {'username': name}, token=at)
except Exception:
    pass

print("\n==== 通过 %d / 失败 %d ====" % (ok, bad))
raise SystemExit(0 if bad == 0 else 1)
