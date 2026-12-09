# -*- coding: utf-8 -*-
from playwright.sync_api import sync_playwright
import os
BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")

U='TESTFIVE'
BASE=BASE_URL + '/?sharecode=5MCIOOJZOB&u='+U
PASS=FAIL=0
def ck(n,c,e=""):
    global PASS,FAIL
    if c: PASS+=1; print(f"  [OK] {n}")
    else: FAIL+=1; print(f"  [FAIL] {n} {e}")

with sync_playwright() as p:
    b=p.chromium.launch(headless=True)
    pg=b.new_page(viewport={'width':430,'height':900})
    errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    pg.goto(BASE,wait_until='networkidle'); pg.wait_for_timeout(1500)

    print("\n== 1. 三科按题复考 ==")
    gate=pg.evaluate("GATE_SUBJ")
    ck("三科都启用复考", set(['s1','s2','s3']).issubset(set(gate)), str(gate))
    st1=pg.evaluate("gateState('s1')")
    ck("s1已补主观题（简答/思考/综合）", st1['hasSubj'] and st1['subj'] > 0, str(st1)[:120])
    pg.evaluate("showView('subjects');switchSubject('s1')"); pg.wait_for_timeout(400)
    pg.click('#s1 .tab[data-tab="s1-exam"]'); pg.wait_for_timeout(400)
    pageTxt=pg.locator('#paper-s1').inner_text()
    ck("s1试卷显示刷题范围切换", pg.locator('#paper-s1 .scope-btn').count() == 4, pageTxt[:80])
    ck("s1试卷显示学习路线卡", pg.locator('#paper-s1 .route-card').count() == 1)

    print("\n== 2. 交卷后自动出新卷 ==")
    # 当前卷作答全部并交卷
    pg.evaluate("""()=>{
      const st=state['s1'];
      st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{
        if(q.subjective){ st.selfScore[si+'_'+qi]=sec.per; }
        else if(sec.type==='single'){ st.ans[si+'_'+qi]=q.ans; }
        else if(sec.type==='multiple'){ st.ans[si+'_'+qi]=(q.ans||'').split(''); }
      }));
    }""")
    roundBefore=pg.evaluate("state['s1'].round")
    pg.evaluate("submitPaper('s1')"); pg.wait_for_timeout(600)
    ck("交卷后显示下一套按钮", pg.locator('#paper-s1 .next-paper-btn').count()>0)
    # 再进做题页应自动换新卷
    pg.evaluate("showView('dash');showView('subjects');switchSubject('s1')"); pg.wait_for_timeout(400)
    roundAfter=pg.evaluate("state['s1'].round")
    ck("重新进入自动出新卷", roundAfter>roundBefore, f"before={roundBefore} after={roundAfter}")
    ck("新卷未提交", not pg.evaluate("state['s1'].submitted"))

    print("\n== 3. 做题计时接入番茄钟 ==")
    # 造一份活跃做题45分钟的卷再交卷（新计时口径：只算活跃时长）
    pg.evaluate("""()=>{
      const st=state['s1'];
      st.activeMs=45*60000;
      st.studyRecorded=false;
      st.sections.forEach((sec,si)=>sec.questions.forEach((q,qi)=>{
        st.ans[si+'_'+qi]= sec.type==='single'?q.ans:((q.ans||'').split(''));
      }));
      submitPaper('s1');
    }""")
    pg.wait_for_timeout(500)
    studymin=pg.evaluate("state['s1'].studyMin")
    ck("记录本套用时约45分钟", 43<=studymin<=46, f"studyMin={studymin}")
    plog=pg.evaluate("pomoLog()")
    import datetime
    td=datetime.date.today().isoformat()
    day=plog.get(td,{})
    ck("番茄钟当日时长增加45分", day.get('min',0)>=45, f"min={day.get('min')}")
    ck("时长按s1科目计入", day.get('bySub',{}).get('s1',0)>=45, f"bySub={day.get('bySub')}")
    ck("有做题时长标记", day.get('paperMin',0)>=45, f"paperMin={day.get('paperMin')}")
    # 重复交卷不重复计
    min1=pg.evaluate(f"pomoLog()['{td}'].min")
    pg.evaluate("recordPaperStudyTime('s1',state['s1'])"); pg.wait_for_timeout(200)
    min2=pg.evaluate(f"pomoLog()['{td}'].min")
    ck("重复调用不重复计时", min1==min2, f"{min1}->{min2}")

    print("\n== 4. 正确率按科目分开 ==")
    accs=pg.evaluate("subjectAccuracy()")
    ck("有s1正确率数据", any(x['sid']=='s1' and x['total']>0 for x in accs), str(accs)[:150])
    pg.evaluate("showView('stats')"); pg.wait_for_timeout(400)
    statsTxt=pg.locator('#stats-box').inner_text()
    ck("统计页显示各科正确率卡片", '各科正确率' in statsTxt)
    ck("统计页显示s1正确率数值", '%' in statsTxt)
    ck("离开做题页浮动按钮隐藏", pg.evaluate("getComputedStyle(document.getElementById('floatSubmit')).display")=='none')

    print("\n== 5. 右侧浮动交卷按钮 ==")
    # 新卷未交卷 -> 显示
    pg.evaluate("nextPaper('s1');showView('subjects');switchSubject('s1')"); pg.wait_for_timeout(400)
    disp=pg.evaluate("getComputedStyle(document.getElementById('floatSubmit')).display")
    ck("做题页显示浮动按钮", disp!='none', f"display={disp}")
    txt=pg.locator('#floatSubmit').inner_text()
    ck("浮动按钮显示交卷与进度", '交卷' in txt and '/' in txt, txt)
    pos=pg.evaluate("getComputedStyle(document.getElementById('floatSubmit')).position")
    ck("浮动按钮为fixed定位", pos=='fixed', pos)
    # 交卷后隐藏
    pg.evaluate("submitPaper('s1')"); pg.wait_for_timeout(400)
    disp2=pg.evaluate("getComputedStyle(document.getElementById('floatSubmit')).display")
    ck("交卷后浮动按钮隐藏", disp2=='none', f"display={disp2}")

    print("\n== 无报错 ==")
    ck("无JS错误", len(errs)==0, ";".join(errs[:3]))
    b.close()
print(f"\n==== 通过{PASS}/失败{FAIL} ====")
