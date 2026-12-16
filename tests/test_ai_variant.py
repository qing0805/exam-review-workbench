# -*- coding: utf-8 -*-
"""AI 实时变式题：后端出题端点解析 + 前端异步组卷 + 失败降级。"""
from playwright.sync_api import sync_playwright
import os

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3106")
MOCK = os.environ.get("MOCK_URL", "http://127.0.0.1:3199")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TSTAIVAR"
PASS = FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    print(("  [OK] " if cond else "  [FAIL] ") + name + ("  " + str(extra) if extra else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1


def iso_sync(r):
    if "/api/sync" in r.request.url:
        body = '{"ok":true,"found":false}' if r.request.method == "GET" else '{"ok":true}'
        r.fulfill(status=200, content_type="application/json", body=body)
    else:
        r.continue_()


with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 430, "height": 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/api/sync**", iso_sync)
    pg.goto(URL, wait_until="domcontentloaded")
    pg.wait_for_timeout(1400)

    print("\n== 0. 后端端点直连（用 mock 模型）==")
    direct = pg.evaluate("""async () => {
      const c={endpoint:MOCK_AI, apikey:'sk-test', model:'mock-model'};
      const r=await fetch('/api/gen_variant',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({...c, subject:'Python', kps:['数据结构'],
          requests:[{type:'short',count:2,per:10,sample_stems:['原题样例']}]})});
      const d=await r.json();
      return {status:r.status, ok:d.ok, err:d.error, secs:d.sections, n:d.sections&&d.sections.reduce((a,s)=>a+s.questions.length,0)};
    }""".replace("MOCK_AI", "'" + MOCK + "'"))
    ck("端点返回 ok", direct.get("ok") is True, direct.get("err", ""))
    ck("解析出 sections", isinstance(direct.get("secs"), list) and len(direct["secs"]) >= 1, str(direct.get("n")))
    if direct.get("secs"):
        q0 = direct["secs"][0]["questions"][0]
        ck("题目带 AI 新编标记", "AI新编" in q0["stem"], q0["stem"][:24])
        ck("题目带变式元数据", q0.get("origin") == "adapted" and q0.get("tier") == "variant")
        ck("题干/答案/解析齐全", all(q0.get(k) for k in ("stem", "ans", "explain", "kp")))

    print("\n== 1. 未配置 AI 降级到题库 ==")
    pg.evaluate("saveAI({endpoint:'',apikey:'',model:''})")
    pg.on("dialog", lambda d: d.accept())
    pg.evaluate("""() => {
      const bank=bankOf('s4'); const det=[];
      (bank.sections||[]).forEach(sec=>(sec.questions||[]).slice(0,2).forEach(q=>{
        det.push(Object.assign({},q,{graded:true,wrong:true,userAns:'x'}));}));
      const rec={sid:'s4',round:1,time:nowStr(),scope:'all',obj:0,total:0,full:100,detail:det};
      const log=jget(LS.log,{});log.s4=[rec];jset(LS.log,log);
      syncWrong('s4',{sections:[],ans:{},selfScore:{},correct:{},submitted:true});
      buildSubjectDOM();
    }""")
    pg.wait_for_timeout(200)
    pg.evaluate("wrongDrill('s4')")
    pg.wait_for_timeout(500)
    fb = pg.evaluate("""() => {const s=state.s4;return s?{scope:s.scope,aiGen:!!s.aiGen,types:s.sections.map(x=>x.type)}:null;}""")
    ck("降级生成了卷子", fb is not None and fb.get("scope") == "open", str(fb))
    ck("降级卷标记为非AI", fb is not None and fb.get("aiGen") is False)

    print("\n== 2. 已配置 AI 现场编题组卷 ==")
    pg.evaluate("saveAI({endpoint:MOCK_AI,apikey:'sk-test',model:'mock-model'})".replace("MOCK_AI", "'" + MOCK + "'"))
    pg.evaluate("wrongDrill('s4')")
    pg.wait_for_timeout(1200)
    gen = pg.evaluate("""() => {
      const s=state.s4; if(!s) return null;
      const stems=[]; s.sections.forEach(sec=>sec.questions.forEach(q=>stems.push(q.stem)));
      return {scope:s.scope, aiGen:!!s.aiGen, mode:s.mode,
        types:s.sections.map(x=>x.type), stems:stems.slice(0,4),
        hasAIBrand:stems.some(x=>x.indexOf('AI新编')>=0)};
    }""")
    ck("AI 卷生成成功", gen is not None, str(gen))
    ck("标记为 AI 生成", gen is not None and gen.get("aiGen") is True)
    ck("AI 题干进入卷面", gen is not None and gen.get("hasAIBrand") is True, str(gen and gen.get("stems")))
    ck("只出开放题无客观题", gen is not None and not set(["single", "judge", "blank"]).intersection(gen["types"]), str(gen and gen["types"]))

    print("\n== 3. AI 卷提示文案 ==")
    # 测试注入流程下 paper-s4 容器可能不存在，手动建容器再渲染，验证 tip 逻辑本身
    tip = pg.evaluate("""() => {
      let box=document.getElementById('paper-s4');
      if(!box){ box=document.createElement('div'); box.id='paper-s4'; document.body.appendChild(box); }
      renderPaper('s4');
      const e=box.querySelector('.paper-tip'); return e?e.textContent:'';
    }""")
    ck("提示含 AI 现场编题", "AI 现场编题" in tip, tip[:40])

    print("\n== 4. 无 JS 错误 ==")
    ck("页面无 JS 报错", len(errs) == 0, str(errs[:2]))

    print("\n==== 结果：%d/%d 通过 ====" % (PASS, PASS + FAIL))
    b.close()
    if FAIL:
        raise SystemExit(1)
