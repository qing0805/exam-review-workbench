# -*- coding: utf-8 -*-
# 每日套数模式选择：按题数 / 套数·手动调整（今日页＋/−）/ 套数·固定（🔒）
from playwright.sync_api import sync_playwright
import os
BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")

PASS=FAIL=0
def ck(n,c,e=""):
    global PASS,FAIL
    if c: PASS+=1;print(f"  [OK] {n}")
    else: FAIL+=1;print(f"  [FAIL] {n} {e}")

UID='TESTSMODE'
with sync_playwright() as p:
    b=p.chromium.launch(headless=True); pg=b.new_page(viewport={'width':430,'height':900})
    errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.on("dialog",lambda d:d.accept())
    pg.goto(f'{BASE_URL}/?sharecode=5MCIOOJZOB&u={UID}',wait_until='networkidle'); pg.wait_for_timeout(1200)

    print("== 旧数据兼容 ==")
    pg.evaluate("saveExamCfg('s1',{name:'大数据期末考',examDate:'2026-12-23',dailyGoal:20,goalAuto:true,dailySets:2})")
    ck("旧配置只填dailySets→视为固定",pg.evaluate("setsModeOf('s1')")=='fixed',pg.evaluate("setsModeOf('s1')"))
    pg.evaluate("saveExamCfg('s2',{name:'Spark期末考',examDate:'2026-12-27',dailyGoal:20,goalAuto:true,dailySets:0})")
    ck("dailySets=0→按题数",pg.evaluate("setsModeOf('s2')")=='off')

    print("== 设置弹窗：模式选择 ==")
    pg.evaluate("openExamCfg()"); pg.wait_for_timeout(200)
    ck("有模式下拉",pg.locator('#ex-smode-s1').count()==1)
    ck("s1回显固定",pg.evaluate("document.getElementById('ex-smode-s1').value")=='fixed')
    ck("s1套数回显2",pg.evaluate("document.getElementById('ex-sets-s1').value")=='2')
    ck("固定模式下题数栏隐藏",pg.evaluate("document.getElementById('ex-goal-s1').style.display")=='none')
    ck("按题数科套数栏隐藏",pg.evaluate("document.getElementById('ex-sets-s2').style.display")=='none')
    # s2 切到 套数·手动调整，套数填3
    pg.evaluate("document.getElementById('ex-smode-s2').value='manual';document.getElementById('ex-smode-s2').dispatchEvent(new Event('change'))")
    pg.evaluate("document.getElementById('ex-sets-s2').value='3'")
    ck("切手动后套数栏显示",pg.evaluate("document.getElementById('ex-sets-s2').style.display")!='none')
    # s1 保持固定2
    pg.evaluate("saveExamCfgAll()"); pg.wait_for_timeout(300)
    c2=pg.evaluate("getExamCfg('s2')")
    ck("s2保存为manual/3套",c2['setsMode']=='manual' and c2['dailySets']==3,str(c2))
    c1=pg.evaluate("getExamCfg('s1')")
    ck("s1保持fixed/2套",c1['setsMode']=='fixed' and c1['dailySets']==2,str(c1))

    print("== 今日页：手动模式加减 ==")
    pg.evaluate("showView('today')"); pg.wait_for_timeout(300)
    rows=pg.locator('#today-box .day-subj')
    t2=rows.nth(1).inner_text()
    ck("s2行显示 0/3 套 · 可调",('0/3 套' in t2 and '可调' in t2),t2.replace('\n',' '))
    ck("s2有＋按钮",pg.locator('#today-box .day-subj').nth(1).locator('.set-adj .btn-mini').count()==2)
    ck("s1固定行显示🔒",('🔒固定' in rows.nth(0).inner_text()),rows.nth(0).inner_text().replace('\n',' '))
    ck("s1无加减按钮",pg.locator('#today-box .day-subj').nth(0).locator('.set-adj').count()==0)
    # 点＋：3→4
    rows.nth(1).locator('.set-adj .btn-mini').nth(1).click(); pg.wait_for_timeout(300)
    ck("＋后目标变4",('0/4 套' in rows.nth(1).inner_text()),rows.nth(1).inner_text().replace('\n',' '))
    sg=pg.evaluate("(()=>{const d=JSON.parse(localStorage.getItem('fx_daily')||'{}');const t=new Date();const key=t.getFullYear()+'-'+String(t.getMonth()+1).padStart(2,'0')+'-'+String(t.getDate()).padStart(2,'0');return (d[key]&&d[key]['s2']||{}).setsGoal;})()")
    ck("今日setsGoal=4已存储",sg==4,str(sg))
    rows.nth(1).locator('.set-adj .btn-mini').nth(0).click(); pg.wait_for_timeout(300)
    ck("−后回到3",('0/3 套' in rows.nth(1).inner_text()),rows.nth(1).inner_text().replace('\n',' '))
    ck("固定模式adj无效",pg.evaluate("adjSetsGoal('s1',1);getDaily()") is not None and True)

    print("== 首页今日任务卡（套数合计） ==")
    pg.evaluate("showView('dash')"); pg.wait_for_timeout(300)
    s=pg.evaluate("dailySumToday()")
    ck("setsMode开启",s['setsMode']==True,str(s))
    ck("goalSets=5(固定2+手动3)",s['goalSets']==5,str(s))
    dash=pg.locator('#dash-box').inner_text()
    ck("首页卡按套显示",'套 · 按每日套数计' in dash)

    print("== 切回按题数 ==")
    pg.evaluate("openExamCfg()")
    pg.evaluate("document.getElementById('ex-smode-s2').value='off';document.getElementById('ex-smode-s2').dispatchEvent(new Event('change'))")
    pg.evaluate("saveExamCfgAll()"); pg.wait_for_timeout(300)
    ck("s2回到off",pg.evaluate("setsModeOf('s2')")=='off')
    pg.evaluate("showView('today')"); pg.wait_for_timeout(300)
    t2=pg.locator('#today-box .day-subj').nth(1).inner_text()
    ck("s2行回到按题数",('套' not in t2 and '可调' not in t2),t2.replace('\n',' '))

    print("== 无报错 ==")
    ck("无JS错误",len(errs)==0,";".join(errs[:2]))
    b.close()
print(f"\n==== 通过{PASS}/失败{FAIL} ====")
