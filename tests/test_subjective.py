# -*- coding: utf-8 -*-
"""s1 大数据：简答题 / 思考题 / 综合题 加入后的回归测试。"""
import os, sys
from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE_URL", "http://localhost:3000")
URL = BASE + "/?sharecode=5MCIOOJZOB&u=TSTSUBJ"

PASS = FAIL = 0
def ck(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1; print("  [OK] " + name)
    else:
        FAIL += 1; print("  [FAIL] " + name + (" " + str(extra) if extra != "" else ""))

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 430, "height": 932}, is_mobile=True, has_touch=True)
    p = ctx.new_page()
    p.on("dialog", lambda d: d.accept())
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    def iso(route):
        if route.request.method == "GET":
            route.fulfill(status=200, content_type="application/json", body='{"ok":true,"found":false}')
        else:
            route.fulfill(status=200, content_type="application/json", body='{"ok":true}')
    p.route("**/api/sync**", iso)
    p.goto(URL, wait_until="domcontentloaded", timeout=45000)
    p.wait_for_timeout(1600)

    # ---------- 1. 卷面结构 ----------
    st = p.evaluate("""() => {
      newPaper('s1',{mode:'level'});
      const st=state.s1;
      return {secs: st.sections.map(s=>({t:s.type,n:s.questions.length,per:s.per})),
              total: st.sections.reduce((a,s)=>a+s.per*s.questions.length,0)};
    }""")
    types = [x["t"] for x in st["secs"]]
    ck("新卷有 5 个题型分区", types == ["single","multiple","short","think","comprehensive"], types)
    ck("单选 20 题", st["secs"][0]["n"] == 20, st["secs"][0])
    ck("多选 10 题", st["secs"][1]["n"] == 10, st["secs"][1])
    ck("简答 4 题 × 4 分", st["secs"][2]["n"] == 4 and st["secs"][2]["per"] == 4, st["secs"][2])
    ck("思考 2 题 × 10 分", st["secs"][3]["n"] == 2 and st["secs"][3]["per"] == 10, st["secs"][3])
    ck("综合 2 题 × 12 分", st["secs"][4]["n"] == 2 and st["secs"][4]["per"] == 12, st["secs"][4])
    ck("卷面满分 100", st["total"] == 100, st["total"])

    # ---------- 2. 主观题内容质量 ----------
    content = p.evaluate("""() => {
      const st=state.s1;
      const subj=st.sections.filter(s=>['short','think','comprehensive'].indexOf(s.type)>=0);
      const qs=[].concat(...subj.map(s=>s.questions));
      return {n:qs.length,
        noExplain: qs.filter(q=>!q.explain||q.explain.length<20).length,
        noKp: qs.filter(q=>!q.kp).length,
        noSrc: qs.filter(q=>!q.src).length,
        subjective: qs.filter(q=>q.subjective!==true).length,
        noOpts: qs.filter(q=>(q.options||[]).length).length,
        stems: qs.map(q=>q.stem.slice(0,12))};
    }""")
    ck("主观题共 8 道", content["n"] == 8, content["n"])
    ck("每道都有答案要点", content["noExplain"] == 0, content["noExplain"])
    ck("每道都有考点标签", content["noKp"] == 0, content["noKp"])
    ck("每道都标注资料出处", content["noSrc"] == 0, content["noSrc"])
    ck("全部标记为主观题", content["subjective"] == 0, content["subjective"])
    ck("主观题不带选项", content["noOpts"] == 0, content["noOpts"])

    # ---------- 3. 答完交卷：客观题自动判分 ----------
    p.evaluate("goExam('s1')"); p.wait_for_timeout(600)
    res = p.evaluate("""() => {
      const st=state.s1;
      st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{
        const k=si+'_'+qi;
        if(q.subjective){ st.ans[k]='（测试作答）'; }
        else if(sec.type==='single'){ st.ans[k]=q.ans; }
        else { st.ans[k]=String(q.ans).split(''); }
      }));
      submitPaper('s1');
      const objDone=st.sections.filter(s=>['single','multiple'].indexOf(s.type)>=0)
        .reduce((a,s)=>a+s.questions.length*s.per,0);
      return {objScore:st.objScore, objFull:objDone, total:totalOf(st),
        hasSelfBox: document.querySelectorAll('#paper-s1 .selfscore').length,
        subjAnswered: st.sections.filter(s=>s.subjective).length};
    }""")
    p.wait_for_timeout(700)
    ck("客观题满分 40 分且全对", res["objScore"] == 40 and res["objFull"] == 40, res)
    ck("未自评时总分只含客观分", res["total"] == 40, res["total"])
    ck("交卷后每道主观题出现自评框（8 个）", res["hasSelfBox"] == 8, res["hasSelfBox"])

    # ---------- 4. 自评满分 -> 总分 100 ----------
    after = p.evaluate("""() => {
      const st=state.s1;
      st.sections.forEach((sec,si)=>{ if(['short','think','comprehensive'].indexOf(sec.type)<0) return;
        sec.questions.forEach((q,qi)=>quickScore('s1',si+'_'+qi,sec.per,1)); });
      return {total:totalOf(st), rec:(()=>{const l=JSON.parse(localStorage.getItem('fx_log')||'{}');
        const a=l['s1']||[]; return a.length?a[a.length-1]:null;})()};
    }""")
    p.wait_for_timeout(600)
    ck("全部自评满分后总分 100", after["total"] == 100, after["total"])
    rec = after["rec"] or {}
    ck("记录已保存且总分 100", rec.get("total") == 100, rec.get("total"))
    det = rec.get("detail") or []
    ck("记录明细含 42 道题（20+10+8+4? 应为 38）", len(det) == 38, len(det))
    subj_items = [q for q in det if q.get("type") in ("short","think","comprehensive")]
    ck("明细含 8 道主观题", len(subj_items) == 8, len(subj_items))
    ck("主观题明细带自评分", all(q.get("selfScore") not in (None, "") for q in subj_items),
       [q.get("selfScore") for q in subj_items])

    # ---------- 5. 回看页 ----------
    p.evaluate("showView('history')"); p.wait_for_timeout(600)
    p.evaluate("""()=>{const rs=[...document.querySelectorAll('#view-history .rec')]; if(rs[0]) rs[0].open=true;}""")
    p.wait_for_timeout(400)
    txt = p.evaluate("()=>document.getElementById('view-history').innerText")
    ck("回看页显示简答题题干", "简答" in txt or "试述" in txt or "简述" in txt or "论述" in txt, txt[:120])
    ck("回看页显示 100 分", "100" in txt)
    ck("无 JS 错误", len(errs) == 0, ";".join(errs[:3]))

    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
