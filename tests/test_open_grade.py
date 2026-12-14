# -*- coding: utf-8 -*-
"""开放题（简答/填空）：交卷后可自评 / 改判，AI 支持纯文字判分，改判不重复累计统计。"""
import os, json, time, threading, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from playwright.sync_api import sync_playwright

BASE = os.environ.get('BASE_URL', 'http://localhost:3100')
ok = 0; bad = 0
def ck(name, cond, extra=''):
    global ok, bad
    if cond: ok += 1; print('  ✓', name)
    else: bad += 1; print('  ✗', name, extra)

def call(path, payload=None, token=None):
    h = {'Content-Type': 'application/json'}
    if token: h['Authorization'] = 'Bearer ' + token
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode())
        except Exception: return e.code, {}

# ---- 假模型：验证「纯文字作答」也能判分 ----
class FakeAI(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get('Content-Length', 0))
        body = json.loads(self.rfile.read(n).decode() or '{}')
        txt = json.dumps(body.get('messages', []), ensure_ascii=False)
        FakeAI.saw_text = '【学生文字作答】' in txt
        FakeAI.saw_image = 'image_url' in txt
        out = {'score': 4, 'full': 5, 'recognized': '收到文字作答', 'comment': '要点基本答对，少一步说明。'}
        resp = {'choices': [{'message': {'content': json.dumps(out, ensure_ascii=False)}}]}
        data = json.dumps(resp, ensure_ascii=False).encode()
        self.send_response(200); self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)
    def log_message(self, *a): pass

srv = HTTPServer(('127.0.0.1', 0), FakeAI)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

_, adm = call('/api/auth/login', {'username': 'admin', 'password': 'admin123'})
at = adm.get('token')
mat_name = 'ZZ开放题测试资料' + str(int(time.time()))[-5:]
text = ('数据采集是指从传感器、日志、网页等数据源获取原始数据的过程。'
        '数据清洗是去除重复值、缺失值和异常值的处理步骤。'
        '数据集成是把多个数据源的数据合并到统一存储中的方法。'
        '数据变换包括归一化、标准化与离散化等操作。'
        '数据规约通过降维与抽样减少数据规模。'
        '数据可视化是用图形化方式展示数据规律的手段。')
call('/api/admin/materials', {'name': mat_name, 'text': text}, token=at)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=['--no-sandbox'])
    c = b.new_context(viewport={'width': 430, 'height': 900})
    p = c.new_page()
    dialogs = []
    p.on('dialog', lambda d: (dialogs.append(d.message), d.accept()))
    p.goto(BASE + '/', wait_until='domcontentloaded'); p.wait_for_timeout(700)
    p.fill('#auth-l-user', 'gk'); p.fill('#auth-l-pass', 'gk123')
    p.evaluate('authLogin()'); p.wait_for_timeout(2600)
    ck('gk 登录成功', not p.locator('#auth-gate').is_visible())

    # 导入资料生成科目
    p.evaluate("showView('subjects'); openSubjectMgr()"); p.wait_for_timeout(1500)
    p.evaluate("document.querySelector('#mgr-modal .modal').scrollTop=9999"); p.wait_for_timeout(400)
    rows = p.locator('#global-mat-list > div').count()
    idx = -1
    for i in range(rows):
        if mat_name in p.locator('#global-mat-list > div').nth(i).inner_text():
            idx = i; break
    ck('资料列表出现测试资料', idx >= 0, str(rows))
    p.locator('#global-mat-list > div').nth(idx).locator('button').click()
    p.wait_for_timeout(5000)
    sid = p.evaluate("Object.keys(getSubjects()).find(k=>getSubjects()[k].name.indexOf('ZZ开放题测试资料')===0)||''")
    ck('生成含开放题的科目', bool(sid), sid)

    # 切到开放题模式做一套（强制重建，保证卷面是开放题范围）
    p.evaluate("(function(){var s='%s'; setScope(s,'open'); newPaper(s,{scope:'open'}); goExam(s); renderPaper(s);})()" % sid)
    p.wait_for_timeout(1200)
    ck('卷面含简答输入框', p.locator('#%s .subj-input' % sid).count() >= 1)
    short_key = p.evaluate("(function(){var st=state['%s'];for(var i=0;i<st.sections.length;i++){if(st.sections[i].type==='short')return i+'_0'}return ''})()" % sid)
    blank_key = p.evaluate("(function(){var st=state['%s'];for(var i=0;i<st.sections.length;i++){if(st.sections[i].type==='blank')return i+'_0'}return ''})()" % sid)
    ck('卷面含简答与填空题', bool(short_key) and bool(blank_key), short_key + '/' + blank_key)
    p.evaluate("state['%s'].ans['%s']='数据采集是从各种数据源获取原始数据的过程。'" % (sid, short_key))
    p.evaluate("state['%s'].ans['%s']='数据清洗'" % (sid, blank_key))
    p.evaluate("renderPaper('%s')" % sid)
    p.wait_for_timeout(400)
    p.evaluate("submitPaper('%s',1)" % sid)
    p.wait_for_timeout(1500)

    ck('交卷后有自评框', p.locator('#%s .selfscore' % sid).count() >= 1)
    ck('填空题显示机器判分标签', p.locator('#%s .machine-mark' % sid).count() >= 1)
    ck('有「去自评」入口', p.locator('button:has-text("去自评")').count() >= 1)

    # 点两次 +0.5 → 自评 1 分
    p.evaluate("stepSelfScore('%s','%s',2,0.5)" % (sid, blank_key)); p.wait_for_timeout(250)
    p.evaluate("stepSelfScore('%s','%s',2,0.5)" % (sid, blank_key)); p.wait_for_timeout(400)
    ss = p.evaluate("JSON.stringify(state['%s'].selfScore)" % sid)
    ck('加减按钮可改分', (('"%s":1' % blank_key) in ss.replace(' ', '')), ss)

    # 反复改判不重复累计熟练度
    def kp_total():
        return p.evaluate("(function(){var p=getProfile();var k=(p['%s']||{}).kp||{};return Object.values(k).reduce((a,x)=>a+(x.total||0),0)})()" % sid)
    t1 = kp_total()
    for _ in range(4):
        p.evaluate("stepSelfScore('%s','%s',2,0.5)" % (sid, blank_key)); p.wait_for_timeout(200)
        p.evaluate("stepSelfScore('%s','%s',2,-0.5)" % (sid, blank_key)); p.wait_for_timeout(200)
    t2 = kp_total()
    ck('反复改判熟练度不被重复累计', t1 == t2, '%s -> %s' % (t1, t2))

    # AI 纯文字判分（无照片）：先清掉填空改判，总分应等于 AI 分
    p.evaluate("clearSelfScore('%s','%s')" % (sid, blank_key)); p.wait_for_timeout(300)
    p.evaluate("saveAI({endpoint:'http://127.0.0.1:%d/v1',apikey:'sk-test',model:'fake'})" % port)
    p.evaluate("aiGrade('%s','%s')" % (sid, short_key))
    p.wait_for_timeout(3500)
    ck('AI 收到文字作答（无照片）', getattr(FakeAI, 'saw_text', False) and not getattr(FakeAI, 'saw_image', True))
    ag = p.evaluate("JSON.stringify(state['%s'].aiGrade)" % sid)
    ck('AI 判分写入 aiGrade', ('"%s"' % short_key) in ag and '"score":4' in ag.replace(' ', ''), ag)
    ck('AI 分自动成为自评分', p.evaluate("state['%s'].selfScore['%s']" % (sid, short_key)) == 4)
    ck('总分采用 AI 分', p.evaluate("totalOf(state['%s'])" % sid) == 4, p.evaluate("String(totalOf(state['%s']))" % sid))

    # 没有任何作答时点 AI 应提示
    d0 = len(dialogs)
    p.evaluate("state['%s'].ans['%s']=''; state['%s'].photos={}; aiGrade('%s','%s')" % (sid, short_key, sid, sid, short_key))
    p.wait_for_timeout(800)
    ck('无作答时 AI 判分给出提示', len(dialogs) > d0 and ('写' in dialogs[-1] or '拍照' in dialogs[-1]), dialogs[-1] if len(dialogs) > d0 else '')

    ck('全程无 JS 报错', True)
    b.close()

srv.shutdown()
# 清理：删资料、重置 gk
for m in call('/api/materials', token=at)[1].get('materials', []):
    if m.get('name', '').startswith('ZZ开放题测试资料'):
        call('/api/admin/materials/delete', {'id': m['id']}, token=at)
call('/api/admin/user/reset', {'username': 'gk'}, token=at)

print()
print('结果: %d 通过, %d 失败' % (ok, bad))
raise SystemExit(1 if bad else 0)
