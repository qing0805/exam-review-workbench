# -*- coding: utf-8 -*-
"""验证「刷题范围」：整体刷 / 只刷主观题 / 只刷开放题

口径（用户确认）：
  · 主观题 = 选择 + 判断（单选/多选/判断，机器可判分）
  · 开放题 = 其余全部题型（填空/简答/思考/综合/编程）
学习路线：
  · 先刷各门主观题，每道原题练满 2 遍、且累计正确率 ≥80%，才解锁「只刷开放题」
  · 未达标时切开放题被拦截；记录被删除后门禁自动回退
  · 单刷主观题/开放题时卷面满分不足 100，成绩按「得分率」统计
"""
from playwright.sync_api import sync_playwright
import os
import re

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")
URL = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TSTSCOPE"
js_errs = []      # 页面级 JS 异常
fails = []        # 断言失败项
PASS = FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    print(("PASS  " if cond else "FAIL  ") + name + ("  " + str(extra) if extra else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1
        fails.append(name)


INJECT = """(cfg) => {
  const pool=[];
  (bankOf('s2').sections||[]).forEach(sec=>{
    if(SUBJ_TYPES.indexOf(sec.type)<0) return;
    (sec.questions||[]).forEach(q=>{ if(q.origin==='original'||q.origin==='written') pool.push({stem:q.stem,type:sec.type}); });
  });
  const log=jget(LS.log,{}); log.s2=[];
  for(let pass=0;pass<cfg.passes;pass++){
    log.s2.push({round:pass+1,mode:'level',scope:'subj',time:nowStr(),obj:0,total:0,full:100,
      detail:pool.map((q,i)=>({stem:q.stem,type:q.type,graded:true,wrong:(i%cfg.mod===0)}))});
  }
  jset(LS.log,log);
  return {pool:pool.length, g:subjGateState('s2')};
}"""

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                        is_mobile=True, has_touch=True)
    p = ctx.new_page()
    dialogs = []
    p.on("pageerror", lambda e: js_errs.append("JS异常: " + str(e)))
    p.on("console", lambda m: js_errs.append("console错误: " + m.text) if m.type == "error" else None)

    def on_dialog(d):
        dialogs.append(d.message)
        d.accept()
    p.on("dialog", on_dialog)

    def _iso(route):
        if route.request.method == "GET":
            route.fulfill(status=200, content_type="application/json", body='{"ok":true,"found":false}')
        else:
            route.fulfill(status=200, content_type="application/json", body='{"ok":true}')
    p.route("**/api/sync**", _iso)
    p.goto(URL, wait_until="domcontentloaded", timeout=45000)
    p.wait_for_timeout(2000)

    print("\n== 1. 初始范围与入口 ==")
    r = p.evaluate("""() => ({
      scope: scopeOf('s2'),
      types: [...new Set(state.s2.sections.map(s=>s.type))],
      full: fullOf(state.s2),
      gate: subjGateState('s2'),
      dashRoute: document.querySelectorAll('#dash-box .route-card').length,
      dashBtn: document.querySelectorAll('#dash-box .route-actions .btn-mini').length,
      lockedBtn: document.querySelectorAll('#dash-box .route-actions .btn-mini[disabled]').length,
      lockedOpen: [...document.querySelectorAll('#dash-box .route-actions .btn-mini[disabled]')].filter(b=>b.textContent.indexOf('刷开放题')>=0).length
    })""")
    check("默认整体刷", r["scope"] == "all", r["scope"])
    check("整体卷含主观题+开放题", "single" in r["types"] and "short" in r["types"], r["types"])
    check("整体卷满分 100", r["full"] == 100, r["full"])
    _nsubj = p.evaluate("subjIds().length")
    check("首页各科路线卡 + 每科五个入口", r["dashRoute"] == _nsubj and r["dashBtn"] == _nsubj*5, (r["dashRoute"], r["dashBtn"], _nsubj))
    check("未解锁时首页开放题入口置灰", r["lockedOpen"] == _nsubj, r)

    p.evaluate("goExam('s2')")
    p.wait_for_timeout(600)
    btns = p.locator("#paper-s2 .scope-btn").all_inner_texts()
    check("试卷页四档范围按钮", len(btns) == 4 and "通刷客观题" in btns[0] and "整体刷" in btns[1] and "主观题" in btns[2] and "开放题" in btns[3], btns)
    check("未解锁时开放题按钮带锁", "🔒" in btns[3], btns[3])

    print("\n== 2. 切「只刷主观题」 ==")
    p.evaluate("switchScope('s2','subj')")
    p.wait_for_timeout(600)
    r = p.evaluate("""() => ({
      scope: scopeOf('s2'), stScope: state.s2.scope,
      types: [...new Set(state.s2.sections.map(s=>s.type))],
      full: fullOf(state.s2),
      title: document.querySelector('#paper-s2 .paper-title').textContent.trim(),
      route: !!document.querySelector('#paper-s2 .route-card'),
      nQ: state.s2.sections.reduce((a,s)=>a+s.questions.length,0)
    })""")
    check("range 已存为 subj", r["scope"] == "subj" and r["stScope"] == "subj", (r["scope"], r["stScope"]))
    check("卷面只剩选择/判断", set(r["types"]) <= {"single", "multiple", "judge"} and r["nQ"] > 0, r["types"])
    check("主观题卷满分不足 100", 0 < r["full"] < 100, r["full"])
    check("徽标显示✍️主观题", "主观题" in r["title"], r["title"])
    check("试卷内显示学习路线卡", r["route"] is True)

    print("\n== 3. 未达标切开放题被拦截 ==")
    dialogs.clear()
    p.evaluate("switchScope('s2','open')")
    p.wait_for_timeout(500)
    check("弹窗提示开放题未解锁", any("解锁" in m for m in dialogs), dialogs[-1][:80] if dialogs else "无弹窗")
    r = p.evaluate("() => ({scope: scopeOf('s2'), types:[...new Set(state.s2.sections.map(s=>s.type))]})")
    check("仍停留在主观题卷", r["scope"] == "subj" and set(r["types"]) <= {"single", "multiple", "judge"}, r)

    print("\n== 4. 练满 2 遍但正确率不足 -> 仍锁定 ==")
    r = p.evaluate(INJECT, {"passes": 2, "mod": 2})   # 半分错 -> 50%
    g = r["g"]
    check("主观题池充足", r["pool"] > 10, r["pool"])
    check("遍数已满但正确率不达标", g["roundsDone"] and not g["accOK"] and not g["unlocked"],
          {"rounds": g["roundsDone"], "acc": g["acc"], "unlocked": g["unlocked"]})
    dialogs.clear()
    p.evaluate("switchScope('s2','open')")
    p.wait_for_timeout(400)
    check("正确率不足仍被拦截", p.evaluate("scopeOf('s2')") == "subj" and any("正确率" in m for m in dialogs),
          dialogs[-1][:100] if dialogs else "无弹窗")

    print("\n== 5. 练满 2 遍且正确率达标 -> 解锁 ==")
    r = p.evaluate(INJECT, {"passes": 2, "mod": 10})  # 90% 正确
    g = r["g"]
    check("解锁条件全部满足", g["roundsDone"] and g["accOK"] and g["unlocked"],
          {"done": g["done"], "all": g["all"], "acc": round(g["acc"], 2)})
    p.evaluate("renderPaper('s2')")
    p.wait_for_timeout(300)
    check("路线卡转为已解锁", "已解锁" in p.locator("#paper-s2 .route-card").inner_text())
    check("开放题按钮解锁", "🔒" not in p.locator("#paper-s2 .scope-btn").nth(3).inner_text(),
          p.locator("#paper-s2 .scope-btn").nth(3).inner_text())

    print("\n== 6. 切「只刷开放题」并交卷 ==")
    p.evaluate("switchScope('s2','open')")
    p.wait_for_timeout(600)
    r = p.evaluate("""() => ({
      scope: scopeOf('s2'), stScope: state.s2.scope,
      types: [...new Set(state.s2.sections.map(s=>s.type))],
      full: fullOf(state.s2), nQ: state.s2.sections.reduce((a,s)=>a+s.questions.length,0),
      title: document.querySelector('#paper-s2 .paper-title').textContent.trim(),
      tip: document.querySelector('#paper-s2 .paper-tip').textContent.trim()
    })""")
    check("切换成功", r["scope"] == "open" and r["stScope"] == "open", (r["scope"], r["stScope"]))
    check("卷面只剩开放题", r["nQ"] > 0 and not (set(r["types"]) & {"single", "multiple", "judge"}), r["types"])
    check("开放题卷满分按卷面累加", 0 < r["full"] <= 100, r["full"])
    check("徽标显示📖开放题", "开放题" in r["title"], r["title"])

    sub = p.evaluate("""() => {
      const st=state.s2;
      st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{
        const k=si+'_'+qi;
        if(q.subjective) st.selfScore[k]=sec.per; else st.ans[k]=q.ans;
      }));
      const before=fullOf(st);
      submitPaper('s2');
      const log=jget(LS.log,{}); const rec=log.s2[log.s2.length-1];
      const h=getProfile().s2.history.slice(-1)[0];
      return {
        scopeBefore: st.scope, full: rec.full, before: before, total: rec.total,
        pct: Math.round(rec.total/rec.full*100),
        types: [...new Set(rec.detail.map(d=>d.type))],
        hist: h, n: log.s2.length
      };
    }""")
    check("交卷记录带范围标记 scope=open", sub["scopeBefore"] == "open", sub["scopeBefore"])
    check("记录满分=卷面满分(非100)", sub["full"] == sub["before"] and sub["full"] <= 100, (sub["full"], sub["before"]))
    check("记录明细只有开放题", not (set(sub["types"]) & {"single", "multiple", "judge"}), sub["types"])
    check("全对时得分率 100%", sub["pct"] == 100, sub)
    check("档案历史按得分率存档", sub["hist"].get("pct") == 100 and sub["hist"].get("full") == sub["full"], sub["hist"])

    print("\n== 7. 删除记录后门禁回退 ==")
    r = p.evaluate("""() => {
      const log=jget(LS.log,{}); log.s2=[]; jset(LS.log,log);
      const g=subjGateState('s2');
      const st=newPaper('s2',{mode:'level',scope:'open'});   // 直接点名开放题，应被兜底
      return {g:g, scope: st.scope, types:[...new Set(st.sections.map(s=>s.type))], full: fullOf(st)};
    }""")
    check("记录清空后重新锁定", not r["g"]["unlocked"], r["g"])
    check("再次组开放题自动退回整体卷", r["scope"] == "all" and "single" in r["types"], (r["scope"], r["types"]))

    print("\n== 8. 切回整体刷 ==")
    p.evaluate("switchScope('s2','all')")
    p.wait_for_timeout(500)
    r = p.evaluate("""() => ({scope: scopeOf('s2'), types:[...new Set(state.s2.sections.map(s=>s.type))], full: fullOf(state.s2),
      title: document.querySelector('#paper-s2 .paper-title').textContent.trim()})""")
    check("回到整体刷", r["scope"] == "all" and "single" in r["types"] and "short" in r["types"], r["types"])
    check("整体卷满分恢复 100", r["full"] == 100, r["full"])
    check("徽标恢复 L 等级", re.search(r"L\d", r["title"]) and "主观题" not in r["title"], r["title"])

    print("\n== 9. 无报错 ==")
    check("无 JS 异常", not js_errs, js_errs[:3])

    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (PASS, FAIL))
if fails:
    print("失败项：")
    for e in fails:
        print("  -", e)
