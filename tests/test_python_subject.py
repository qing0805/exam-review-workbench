# -*- coding: utf-8 -*-
"""Python 程序设计科目（s4）验收测试
资料库「Python复习」文件夹 4 份文档录入后，验证：
1. 科目注册、题库六大题型数量与总题数
2. 客观题答案格式（单选字母 / 多选纯字母 / 判断对错）
3. 无空题干、空解析、引号双重转义
4. 组卷、交卷、记录、档案、今日任务全链路归属 s4
5. 复习大纲、原题查看有内容
"""
import os, sys
from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE_URL", "http://localhost:3100")
ok = 0; bad = 0
def ck(name, cond, extra=""):
    global ok, bad
    if cond: ok += 1; print("PASS ", name)
    else: bad += 1; print("FAIL ", name, extra)

with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=["--no-sandbox"])
    ctx = b.new_context(viewport={"width": 412, "height": 915})
    p = ctx.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.on("dialog", lambda d: d.accept())
    p.route("**/api/sync**", lambda r: r.fulfill(status=200, content_type="application/json",
        body='{"ok":true,"found":false}' if r.request.method == "GET" else '{"ok":true}'))
    p.goto(BASE + "/?sharecode=TESTS4&u=TESTS4", wait_until="domcontentloaded", timeout=45000)
    p.wait_for_timeout(1800)

    print("\n== 1. 科目注册 ==")
    ck("s4 已注册", p.evaluate("'s4' in SUBJ"))
    ck("s4 名称正确", p.evaluate("SUBJ.s4.name") == "Python程序设计", p.evaluate("SUBJ.s4.name"))
    ck("s4 简称 Python", p.evaluate("SUBJ.s4.short") == "Python")
    ck("科目数 >= 4", p.evaluate("subjIds().length") >= 4)

    print("\n== 2. 题库结构 ==")
    secs = p.evaluate("bankOf('s4').sections.map(s=>s.type+':'+s.questions.length)")
    expect = {'single': 38, 'multiple': 7, 'judge': 33, 'short': 4, 'coding': 16, 'comprehensive': 4}
    got = {x.split(':')[0]: int(x.split(':')[1]) for x in secs}
    for t, n in expect.items():
        ck("题型 %s 有 %d 道" % (t, n), got.get(t) == n, got)
    ck("总题数 102", p.evaluate("bankOf('s4').sections.reduce((a,s)=>a+s.questions.length,0)") == 102)

    print("\n== 3. 题目质量 ==")
    issues = p.evaluate("""() => {
      const bad=[];
      bankOf('s4').sections.forEach(sec=>sec.questions.forEach((q,i)=>{
        const tag=sec.type+'#'+i;
        if(!q.stem||!q.stem.trim()) bad.push(tag+' 空题干');
        if(!q.explain||!q.explain.trim()) bad.push(tag+' 空解析');
        if(sec.type==='single' && !/^[ABCD]$/.test(q.ans)) bad.push(tag+' 单选答案 '+q.ans);
        if(sec.type==='multiple' && !/^[ABCD]+$/.test(q.ans)) bad.push(tag+' 多选答案 '+q.ans);
        if(sec.type==='judge' && !['对','错'].includes(q.ans)) bad.push(tag+' 判断答案 '+q.ans);
        if(sec.type==='single' && (q.options||[]).length!==4) bad.push(tag+' 单选选项数 '+(q.options||[]).length);
        if(sec.type==='multiple' && (q.options||[]).length!==4) bad.push(tag+' 多选选项数 '+(q.options||[]).length);
        (q.options||[]).forEach(o=>{ if(o.t.indexOf('&quot;')>=0) bad.push(tag+' 选项引号双重转义'); });
        if(q.stem.indexOf('&quot;')>=0) bad.push(tag+' 题干引号双重转义');
        if(q.explain.indexOf('&quot;')>=0) bad.push(tag+' 解析引号双重转义');
      }));
      return bad;
    }""")
    ck("无空题干/空解析/答案格式错/引号转义问题", len(issues) == 0, issues[:8])

    print("\n== 4. 主观题字段 ==")
    ck("程序改错题 subjective=true", p.evaluate("bankOf('s4').sections.find(s=>s.type==='short').questions.every(q=>q.subjective===true)"))
    ck("编程题 subjective=true", p.evaluate("bankOf('s4').sections.find(s=>s.type==='coding').questions.every(q=>q.subjective===true)"))
    ck("编程题解析含参考代码", p.evaluate("bankOf('s4').sections.find(s=>s.type==='coding').questions.every(q=>q.explain.indexOf('参考代码')>=0)"))

    print("\n== 5. 复习大纲与原题 ==")
    ck("复习大纲有内容", p.evaluate("(reviewSeed.s4||'').length") > 500)
    ck("复习大纲含知识点速记", p.evaluate("(reviewSeed.s4||'').indexOf('核心知识点速记')>=0"))

    print("\n== 6. 组卷与交卷 ==")
    r = p.evaluate("""() => {
      newPaper('s4',{mode:'level'});
      const st=state.s4;
      const info={total:st.sections.reduce((a,s)=>a+s.questions.length,0)};
      st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{
        const k=si+'_'+qi;
        if(sec.type==='single'||sec.type==='judge') st.ans[k]=q.ans;
        else if(sec.type==='multiple') st.ans[k]=String(q.ans).split('');
        else { st.selfScore=st.selfScore||{}; st.selfScore[k]=sec.per; }
      }));
      submitPaper('s4');
      const log=jget('fx_log',{}).s4||[];
      const rec=log[log.length-1];
      info.round=rec.round; info.score=rec.total; info.full=rec.full; info.detail=rec.detail.length;
      info.best=getProfile().s4.best; info.hist=(getProfile().s4.history||[]).length;
      info.sets=(getDaily()[todayStr()]||{}).s4 && getDaily()[todayStr()].s4.sets;
      return info;
    }""")
    ck("组卷 47 道", r["total"] == 47, r["total"])
    ck("交卷后有记录", r.get("round") == 1, r)
    ck("满分 164 分", r.get("full") == 164, r.get("full"))
    ck("全对得 164", r.get("score") == 164, r.get("score"))
    ck("最高分 100", r.get("best") == 100, r.get("best"))
    ck("档案 1 条", r.get("hist") == 1, r.get("hist"))
    ck("今日 s4 套数 1", r.get("sets") == 1, r.get("sets"))

    print("\n== 7. 无报错 ==")
    ck("无 JS 报错", len(errs) == 0, errs[:3])

    b.close()

print("\n==== 通过 %d / 失败 %d ====" % (ok, bad))
sys.exit(0 if bad == 0 else 1)
