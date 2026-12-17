# -*- coding: utf-8 -*-
"""期末 / 考研板块：默认只有期末复习，需要时点「添加考研板块」才出现，可再移除。

用法：
  BASE_URL=http://localhost:3100 python3 tests/test_board_optional.py
"""
import os, time
from playwright.sync_api import sync_playwright

BASE = os.environ.get('BASE_URL', 'http://localhost:3100')
ok = 0
bad = 0


def ck(name, cond, extra=''):
    global ok, bad
    if cond:
        ok += 1
        print('  ✓', name)
    else:
        bad += 1
        print('  ✗', name, extra)


with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width': 430, 'height': 900})
    p = ctx.new_page()
    errs = []
    p.on('pageerror', lambda e: errs.append(str(e)))
    p.on('dialog', lambda d: d.accept())
    # 用独立测试恢复码，跳过登录门且不碰真实账号
    U = 'TSTBRD' + str(int(time.time()))[-6:]
    p.goto(BASE + '/?sharecode=5MCIOOJZOB&u=' + U, wait_until='networkidle')
    p.wait_for_timeout(900)

    print('== 1. 默认只有期末复习 ==')
    ck('页面正常加载', '考试复习工作台' in p.title(), p.title())
    ck('考研板块默认关闭', p.evaluate("kyOn()") is False)
    ck('当前板块是期末', p.evaluate("currentBoard()") == 'final')
    ck('顶栏没有考研按钮', p.locator('#board-switch [data-board="kaoyan"]').count() == 0)
    ck('顶栏有「添加考研板块」', p.locator('#board-switch [data-ky-add]').count() == 1)
    ck('菜单里同样只有添加入口', p.locator('#menu-board-switch [data-board="kaoyan"]').count() == 0)
    ck('底部导航是期末的 8 项(v94新增4项仅平板/电脑显示)', p.locator('#tabbar .tabbar-item').count() == 8,
       p.locator('#tabbar .tabbar-item').count())
    ck('默认没有 JS 报错', not errs, str(errs[:2]))

    print('== 2. 点「添加考研板块」后出现 ==')
    p.locator('#board-switch [data-ky-add]').first.click()
    p.wait_for_timeout(800)
    ck('考研板块已开启', p.evaluate("kyOn()") is True)
    ck('顶栏出现考研按钮', p.locator('#board-switch [data-board="kaoyan"]').count() == 1)
    ck('自动进入考研板块', p.evaluate("currentBoard()") == 'kaoyan', p.evaluate("currentBoard()"))
    ck('考研首页可见', p.locator('#view-kyhome.on').count() == 1)
    ck('底部导航切成考研 2 项', p.locator('#tabbar .tabbar-item').count() == 2,
       p.locator('#tabbar .tabbar-item').count())

    print('== 3. 切回期末不受影响 ==')
    p.locator('#board-switch [data-board="final"]').first.click()
    p.wait_for_timeout(600)
    ck('可切回期末', p.evaluate("currentBoard()") == 'final')
    ck('期末导航恢复 8 项', p.locator('#tabbar .tabbar-item').count() == 8)

    print('== 4. 设置持久化 ==')
    p.reload(wait_until='networkidle')
    p.wait_for_timeout(900)
    ck('刷新后仍保留考研板块', p.evaluate("kyOn()") is True)
    ck('刷新后仍能切换', p.locator('#board-switch [data-board="kaoyan"]').count() == 1)

    print('== 5. 移除后回到纯期末 ==')
    p.evaluate("switchBoard('kaoyan')")
    p.wait_for_timeout(700)
    p.locator('#kyhome-box [data-ky-remove]').first.click()
    p.wait_for_timeout(800)
    ck('移除后关闭考研板块', p.evaluate("kyOn()") is False)
    ck('移除后回到期末', p.evaluate("currentBoard()") == 'final')
    ck('移除后顶栏恢复添加入口', p.locator('#board-switch [data-ky-add]').count() == 1)
    ck('移除后考研首页不再显示', p.locator('#view-kyhome.on').count() == 0)
    ck('全程无 JS 报错', not errs, str(errs[:2]))

    ctx.close()
    b.close()

print('\n==== 通过 %d / 失败 %d ====' % (ok, bad))
raise SystemExit(0 if bad == 0 else 1)
