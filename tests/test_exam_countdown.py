# -*- coding: utf-8 -*-
"""测试顶栏考试倒计时：首页显示最近考试，做题页显示当前选中科目。"""
import sys
from playwright.sync_api import sync_playwright
import os
BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000")

BASE = BASE_URL + "/?sharecode=5MCIOOJZOB&u=TESTEXAMD"
PASS = FAIL = 0
def ck(n,c,e=""):
    global PASS,FAIL
    if c: PASS+=1;print(f"  [OK] {n}")
    else: FAIL+=1;print(f"  [FAIL] {n} {e}")

with sync_playwright() as p:
    b=p.chromium.launch(headless=True)
    pg=b.new_page(viewport={'width':430,'height':900})
    errs=[]; pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.goto(BASE, wait_until="networkidle", timeout=30000)
    pg.wait_for_timeout(1500)

    # 注入考试配置（测试码是空的），s1=16天后 s2=20天后 s3=30天后
    from datetime import date, timedelta
    t=date.today()
    cfg={
      's1':{'name':'大数据采集期末考','examDate':str(t+timedelta(days=16)),'dailyGoal':20},
      's2':{'name':'Spark期末考','examDate':str(t+timedelta(days=20)),'dailyGoal':20},
      's3':{'name':'神经网络期末考','examDate':str(t+timedelta(days=30)),'dailyGoal':20},
    }
    pg.evaluate("(c)=>localStorage.setItem('fx_exams',JSON.stringify(c))",cfg)
    pg.reload(wait_until="networkidle"); pg.wait_for_timeout(1500)

    print("\n== 1. 首页显示最近考试 ==")
    exp = pg.evaluate("['s1','s2','s3'].map(s=>daysLeft(s))")
    d1,d2,d3 = exp
    pg.evaluate("showView('dash')"); pg.wait_for_timeout(300)
    badge=pg.locator('#tb-exam').inner_text()
    ck("首页含『距最近考试』",'距最近考试' in badge,badge)
    ck("首页最近考是大数据",'大数据' in badge and str(d1) in badge,badge)
    print("   标签:",badge)

    print("\n== 2. 做题页显示当前科目 ==")
    pg.evaluate("showView('subjects')"); pg.wait_for_timeout(200)
    # 默认选中第一科 s1
    pg.evaluate("switchSubject('s1')"); pg.wait_for_timeout(200)
    b1=pg.locator('#tb-exam').inner_text()
    ck("选大数据显示该科倒计时",'大数据' in b1 and str(d1) in b1,b1)
    ck("做题页带⏳",'⏳' in b1,b1)
    print("   s1:",b1)

    pg.evaluate("switchSubject('s2')"); pg.wait_for_timeout(200)
    b2=pg.locator('#tb-exam').inner_text()
    ck("切Spark显示Spark倒计时",'Spark' in b2 and str(d2) in b2,b2)
    print("   s2:",b2)

    pg.evaluate("switchSubject('s3')"); pg.wait_for_timeout(200)
    b3=pg.locator('#tb-exam').inner_text()
    ck("切神经网络显示该科倒计时",'神经网络' in b3 and str(d3) in b3,b3)
    print("   s3:",b3)

    print("\n== 3. 回首页恢复最近考试 ==")
    pg.evaluate("showView('dash')"); pg.wait_for_timeout(200)
    bd=pg.locator('#tb-exam').inner_text()
    ck("回首页显示最近考试",'距最近考试' in bd and str(d1) in bd,bd)
    print("   标签:",bd)

    print("\n== 4. 点击科目按钮也能更新 ==")
    pg.evaluate("showView('subjects')"); pg.wait_for_timeout(200)
    pg.click('.subj-btn[data-sub="s2"]'); pg.wait_for_timeout(200)
    bc=pg.locator('#tb-exam').inner_text()
    ck("点按钮切科更新倒计时",'Spark' in bc and str(d2) in bc,bc)

    print("\n== 5. 无报错 ==")
    ck("无JS错误",len(errs)==0,";".join(errs[:2]))
    b.close()
print(f"\n==== 通过{PASS}/失败{FAIL} ====")
sys.exit(0 if FAIL==0 else 1)
