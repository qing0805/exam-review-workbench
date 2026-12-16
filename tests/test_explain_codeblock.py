# -*- coding: utf-8 -*-
"""做题记录回看里的解析代码块，展示形式与原题查看一致：保留 pre、深色底、不挤成内联紫字。"""
from playwright.sync_api import sync_playwright
import os

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3102")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TSTEXPLAIN"
PASS = FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    print(("  [OK] " if cond else "  [FAIL] ") + name + ("  " + str(extra) if extra else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1


EXPL = ('<b>错误之处：</b><br/>① 判断符号：温度严格大于80应为 temp &gt; 80<br/>'
        '<br/><b>修改后的正确代码：</b><br/><pre><code>def find_warning(devices):\n'
        '    warning = []\n    for device in devices:\n        if device["temperature"] &gt; 80:\n'
        '            warning.append(device["id"])\n    return warning</code></pre>')

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1100, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))

    def _iso(route):
        body = '{"ok":true,"found":false}' if route.request.method == "GET" else '{"ok":true}'
        route.fulfill(status=200, content_type="application/json", body=body)
    pg.route("**/api/sync**", _iso)
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(1400)

    pg.evaluate("""(explain) => {
      const rec={sid:'s4',round:1,time:'2026-01-01 10:00',scope:'all',obj:0,total:8,full:10,
        detail:[{stem:'程序改错·设备温度检测',type:'short',per:10,ans:'',explain:explain,
          kp:'字典',src:'Python程序设计',userAns:'略',selfScore:8,graded:true,wrong:false}]};
      const log=jget(LS.log,{});log.s4=[rec];jset(LS.log,log);showView('history');
    }""", EXPL)
    pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('#history-box details.rec').open=true")
    pg.wait_for_timeout(250)
    pg.evaluate("document.querySelector('#history-box details.ra-ex').open=true")
    pg.wait_for_timeout(250)

    rec = pg.evaluate("""() => {
      const pre=document.querySelector('#history-box details.ra-ex pre');
      const code=pre&&pre.querySelector('code');
      const cs=pre?getComputedStyle(pre):null;
      return {hasPre:!!pre, bg:cs?cs.backgroundColor:'', color:cs?cs.color:'',
        newline:code?code.textContent.includes('\\n'):false,
        indented:code?code.textContent.includes('    warning'):false};
    }""")
    ck("做题记录解析保留 pre 代码块", rec["hasPre"], rec)
    ck("代码块为深色底", rec["bg"] in ("rgb(15, 23, 42)", "rgb(30, 41, 59)"), rec["bg"])
    ck("代码块浅色文字", rec["color"] in ("rgb(226, 232, 240)", "rgb(226, 232, 240)"), rec["color"])
    ck("代码换行与缩进保留", rec["newline"] and rec["indented"], rec)

    # 原题查看同款解析
    pg.evaluate("""(explain) => {
      buildSubjectDOM(); showView('subjects'); switchSubject('s4'); switchTab('s4','s4-original');
      // 直接复用同一段解析，构造一个展示单元对比样式
      const box=document.getElementById('originalBox-s4');
      box.innerHTML='<div class="orig-q"><details class="ans" open><div class="body">'
        +'<div class="orig-explain">'+explain+'</div></div></details></div>';
    }""", EXPL)
    pg.wait_for_timeout(250)
    orig = pg.evaluate("""() => {
      const pre=document.querySelector('#originalBox-s4 pre');
      const cs=pre?getComputedStyle(pre):null;
      return {bg:cs?cs.backgroundColor:'', color:cs?cs.color:''};
    }""")
    ck("与原题查看底色一致", rec["bg"] == orig["bg"], (rec["bg"], orig["bg"]))
    ck("与原题查看文字色一致", rec["color"] == orig["color"], (rec["color"], orig["color"]))

    ck("无 JS 异常", not errs, errs[:3])
    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
