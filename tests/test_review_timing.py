from playwright.sync_api import sync_playwright
import os
BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")

PASS = FAIL = 0
def ck(n, c, e=""):
    global PASS, FAIL
    if c: PASS += 1; print(f"  [OK] {n}")
    else: FAIL += 1; print(f"  [FAIL] {n} {e}")

with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(viewport={'width': 430, 'height': 900})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    pg.goto(BASE_URL + '/?sharecode=5MCIOOJZOB&u=TESTREVIEW', wait_until='networkidle')
    pg.wait_for_timeout(1200)

    print("\n== 1. 计时：活跃时长准确 ==")
    # 造一份卷，设 activeMs=14分钟，交卷应记14分钟而非经过时间
    pg.evaluate("""
      () => {
        const st = newPaper('s1',{mode:'level'});
        st.activeMs = 14*60000;
        st.sections.forEach(function(sec){ sec.questions.forEach(function(q,qi){
          st.ans[sec.type+'_'+qi] = q.ans;
        }); });
        jset(LS.cur('s1'),st);
      }
    """)
    # 云同步会带回历史上累积的番茄钟，这里比较「增量」而不是绝对值
    pm0 = pg.evaluate("()=>{const l=pomoLog();return l[todayStr()]||{}}")
    pg.evaluate("submitPaper('s1')")
    pg.wait_for_timeout(300)
    mins = pg.evaluate("state['s1'].studyMin")
    ck("14分钟活跃时长记为14分钟", mins == 14, f"mins={mins}")
    # 回到首页再核对番茄钟
    pm = pg.evaluate("()=>{const l=pomoLog();return l[todayStr()]||{}}")
    d_sub = pm.get('bySub', {}).get('s1', 0) - pm0.get('bySub', {}).get('s1', 0)
    ck("计入番茄钟按科目", d_sub == 14, f"增量={d_sub} 全部={pm}")

    print("\n== 2. 计时：老卷兜底封顶15分钟 ==")
    pg.evaluate("""
      () => {
        const st = newPaper('s1',{mode:'level'});
        delete st.activeMs;
        st.startedMs = Date.now() - 5*3600000;  // 5小时前生成
        jset(LS.cur('s1'),st);
      }
    """)
    pg.evaluate("recordPaperStudyTime('s1',state['s1'])")
    m2 = pg.evaluate("state['s1'].studyMin")
    ck("老卷5小时只记15分钟", m2 == 15, f"mins={m2}")

    print("\n== 3. 交卷后分数下方逐题回看 ==")
    pg.evaluate("showView('subjects');switchSubject('s1');switchTab('s1','s1-exam')")
    pg.wait_for_timeout(300)
    pg.evaluate("""
      () => {
        const st = newPaper('s1',{mode:'level'});
        const qs = st.sections[0].questions;
        qs.forEach(function(q,i){ st.ans['0_'+i] = q.ans; st.correct['0_'+i] = (i<3); });
        st.submitted = true; st.objScore = 60;
        state['s1']=st; renderPaper('s1');
      }
    """)
    pg.wait_for_timeout(300)
    ck("分数卡片存在", pg.locator('#scoreboard-s1 .score-num').count() == 1)
    ck("逐题回看区存在", pg.locator('#rev-score-s1').count() == 1)
    fb = pg.locator('#rev-score-s1 .rev-fb').all_inner_texts()
    ck("三个筛选按钮", len(fb) == 3 and '仅看对' in fb[1] and '仅看错' in fb[2], str(fb))
    n_all = pg.locator('#rev-score-s1 .ra').count()
    pg.locator('#rev-score-s1 .rev-fb[data-f="wrong"]').click(); pg.wait_for_timeout(150)
    n_wrong = pg.locator('#rev-score-s1 .ra').count()
    pg.locator('#rev-score-s1 .rev-fb[data-f="right"]').click(); pg.wait_for_timeout(150)
    n_right = pg.locator('#rev-score-s1 .ra').count()
    # 卷内含未自评的开放题时，这些题既不算对也不算错，只出现在「全部」里
    n_un = pg.evaluate("(REVIEW_DATA['score-s1']||[]).filter(q=>!q.graded).length")
    ck("全部=对+错+未评价", n_all == n_wrong + n_right + n_un, f"{n_all}/{n_wrong}/{n_right}/{n_un}")
    ck("仅看错生效", 0 < n_wrong < n_all, f"wrong={n_wrong}")

    print("\n== 4. 做题记录本列表+点开回看 ==")
    pg.evaluate("showView('history')"); pg.wait_for_timeout(300)
    # 用真实数据里的记录（默认码有），此处测试码为空，造一条
    pg.evaluate("""
      () => {
        const st = newPaper('s1',{mode:'level'});
        st.submitted=true; st.objScore=80;
        st.sections[0].questions.forEach(function(q,i){ st.ans['0_'+i]=q.ans; });
        logRecord('s1',st);
        renderHistory();
      }
    """)
    pg.wait_for_timeout(300)
    ck("记录本是列表details", pg.locator('#history-box details.rec').count() >= 1)
    sm = pg.locator('#history-box details.rec summary').first.inner_text()
    ck("摘要含套数与分数", '第' in sm and '套' in sm and '分' in sm, sm)
    pg.locator('#history-box details.rec summary').first.click(); pg.wait_for_timeout(200)
    ck("点开有逐题回看", pg.locator('#history-box details.rec .rev-wrap').count() >= 1)
    ck("不再有回看全部按钮", pg.locator('#history-box .rec-allbtn').count() == 0)

    print("\n== 5. 分科第四个标签 ==")
    pg.evaluate("showView('subjects');switchSubject('s1')"); pg.wait_for_timeout(200)
    tabs = pg.locator('#s1 .tab').all_inner_texts()
    ck("每科4个标签", len(tabs) == 4 and '做题记录' in tabs[3], str(tabs))
    pg.click('#s1 .tab[data-tab="s1-history"]'); pg.wait_for_timeout(300)
    ck("分科记录面板显示", pg.locator('#subjectHist-s1 .rev-wrap, #subjectHist-s1 details.rec').count() >= 1)
    ck("分科记录有筛选", pg.locator('#subjectHist-s1 .rev-fb').count() >= 3)

    ck("无JS错误", len(errs) == 0, ";".join(errs[:2]))
    b.close()
print(f"\n==== 通过{PASS}/失败{FAIL} ====")
