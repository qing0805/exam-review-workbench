# 清的期末复习工作台

一个面向考研 + 期末备考的单页复习工作台：分科复习、自动组卷、在线判分、错题本、按题型复考、番茄钟、跨设备云同步，支持 PWA 安装到桌面、微信内直接用。

- 前端：原生 JavaScript 单页 + Service Worker（离线可用），无打包器、无 CDN 依赖
- 后端：Python 3.11 + Flask，仅 4 个 API（静态托管、文档解析、AI 拍照判分、进度同步）
- 数据：浏览器 localStorage 为主，服务端按「恢复码」保存备份，多设备合并

## 功能一览

| 模块 | 说明 |
|---|---|
| 复习资料 | 每科三个标签：复习大纲 / 原题查看 / 模拟题；原题按「题干→选项→标签→答案解析」展示 |
| 智能组卷 | 按等级分科出卷，客观题选项乱序（正确答案字母跟随变化）；卷号只在交卷后 +1，换一批/切范围/刷新都不增加 |
| 判分 | 客观题自动判分，主观题自评或拍照 AI 判分（OpenAI 兼容视觉模型） |
| 错题本 | 按科目 + 知识点聚合，记录错次、连对次数、第几套卷错过 |
| 通刷客观题 | 每科选择/判断题逐题过一遍，一屏一题、选完立即判分看解析；进度按科保存，不强制、不污染套卷成绩 |
| 错题巩固 | 通刷做错的题自动进错题池，单独逐题再练；连对 2 次才攻克移出、中途答错归零；首页有「巩固错题」快捷入口 |
| 刷题范围 | 每科可选「通刷客观题 / 整体刷 / 只刷主观题（选择+判断）/ 只刷开放题（其余题型）」；首页有快捷入口 |
| 学习路线 | 主观题每道练满 2 遍且累计正确率 ≥80% 才解锁开放题；未达标锁定，删记录自动回退；单刷时按得分率评级 |
| 按题型复考 | 选择/判断只做原题 + 选项乱序；开放题原题做满 3 遍后解锁变式 |
| 记录回看 | 每套卷点开即看全部作答，支持「全部 / 仅看对 / 仅看错」；可删除记录（删除墓碑跨设备同步） |
| 每日任务 | 每科可选「按题数 / 套数·手动调整 / 套数·固定」；手动模式今日页可 ＋/− 调整当天目标 |
| 每日冲刺计划 | 按各科考试剩余天数自动分摊今日任务（通刷/巩固/主观题/套卷），**做完自动划掉**（无需手动勾选）；多场考试倒计时列表 |
| 模拟考场 | 可选科目 + 时长（30/60/90 分钟，也支持自定义 5~180 分钟）全真计时，题目就是普通整套卷；交卷前锁解析、到点自动交卷；考后成绩单含各题型得分/用时/正确率/错题清单，**支持单条删除 / 清空全部**；成绩单从冲刺页「模拟考成绩单」入口查看 |
| 学习报告 | 按周汇总做题数/正确率/专注时长/攻克错题/薄弱知识点/下周建议，可复制文字版 |
| 成就徽章 | 12 枚徽章（首次通关/连对10题/连续7天/单科90%等）达成自动解锁；首页连续打卡 |
| 统计 | 分科正确率、等级、熟练度、番茄时长 + 看板升级：正确率趋势折线 / 题型掌握雷达 / 番茄钟热力图；删除记录统计同步回退 |
| 云同步 | b64 + gzip 编码，服务端记录并集合并；恢复码别名让裸链接自动共用进度 |

## 目录结构

```
qing-final-review/
├── app.py                 # Flask 后端（静态托管 + 4 个 API）
├── build.py               # 构建：src/ -> dist/
├── requirements.txt       # 运行依赖
├── requirements-dev.txt   # 测试依赖（Playwright）
├── run.sh                 # 一键启动
├── Makefile               # install / build / run / test
├── .env.example           # 环境变量样例
├── .gitignore
├── README.md
├── src/                   # 源码（改这里）
│   ├── site.js            # 前端全部逻辑（含 __BANK__ 等占位符）
│   ├── data_tier.json     # 分科题库与知识点
│   ├── templates/
│   │   └── 期末复习总站.html   # 复习资料基础内容 / 样式模板
│   └── static/            # PWA 资源：sw.js / manifest / 图标 / 单词库
├── dist/                  # 构建产物（可直接部署，已随仓库提供）
│   ├── index.html
│   └── static/
├── tests/                 # 回归测试（Playwright，独立恢复码隔离）
└── data/                  # 运行期同步数据（不入库）
```

## 快速开始

需要 Python 3.11+。

```bash
cd qing-final-review
./run.sh                       # 自动装依赖、缺产物则构建、启动服务
```

浏览器打开：<http://localhost:3000/?sharecode=5MCIOOJZOB>

> `?sharecode=5MCIOOJZOB` 必须保留：页面靠它识别链接完整性，服务端通过别名映射到真实进度文件。

等价的手工步骤：

```bash
python3 -m pip install -r requirements.txt
python3 build.py               # 生成 dist/index.html + dist/static/
PORT=3000 python3 app.py
```

`make install` / `make build` / `make run` 也可完成同样的事。

## 改代码后怎么发版

1. 改 `src/site.js`（或 `src/data_tier.json`、`src/static/`）
2. 重新构建并顺手把 SW 缓存版本 +1（否则老设备会一直用缓存）：

```bash
SW_CACHE=qing-fx-v34 python3 build.py
```

3. 重启服务（或把 `dist/` 整个目录部署到静态托管）；手机上关掉页面重新打开即可加载新版。

自定义分享码：

```bash
SHARECODE=YOURCODE python3 build.py
```

构建脚本会把页面内脚本、SW 注册、帮助文案、`sw.js` 的 `SC`、`manifest.json` 的链接统一替换。

## 配置

可用环境变量，也可复制 `.env.example` 为 `.env`（`run.sh` 会自动加载）。

| 变量 | 默认值 | 说明 |
|---|---|---|
| `PORT` | `3000` | 服务端口 |
| `HOST` | `0.0.0.0` | 监听地址 |
| `SITE_DIR` | `./dist` | 站点根目录，也可指向任意静态目录 |
| `DATA_DIR` | `./data` | 同步备份存放目录 |
| `SHARECODE` | `5MCIOOJZOB` | 构建时注入的分享码 |
| `SW_CACHE` | 沿用 `sw.js` 现值 | 构建时改写 SW 缓存名（当前 `qing-fx-v34`） |
| `SYNC_ALIAS_JSON` | `{}` | 恢复码别名，如 `{"SC5MCIOOJZOB":"QQ0TGEHPO"}` |

AI 拍照判分的接口地址 / Key / 模型名在页面「AI 阅卷设置」里填写，不落服务端配置。

## 测试

```bash
python3 -m pip install -r requirements-dev.txt
playwright install chromium          # 首次需要
make test                            # 冒烟测试（默认连 localhost:3000）
```

回归脚本在 `tests/`，用 `BASE_URL` 指定目标：

```bash
BASE_URL=http://localhost:3001 python3 tests/test_sets_mode.py
```

所有测试使用 `&u=TESTxxx` 独立恢复码，不会碰到真实进度数据。

## 数据与同步机制

- 浏览器 `localStorage` 保存全部进度；`/api/sync` 按恢复码在服务端 `data/sync_<码>.json` 备份
- 上传时服务端把两端做题记录按「科目 + 轮次 + 时间」取并集，谁做的都不丢
- 删除记录写入墓碑 `fx_del_log`，服务端剔除并保存并集，双端一致后才算真正删掉
- 刷题范围门禁（主观题遍数 + 正确率）、闯关进度、熟练度等统计从做题记录**实时重算**，删除记录后首页与统计页同步回退
- `data/*.json` 含个人进度，已在 `.gitignore` 中排除，不要提交

## 部署

- **单机**：`./run.sh` 直接跑，或 `gunicorn -b 0.0.0.0:3000 app:app`
- **静态托管**：把 `dist/` 放到任意静态服务器；但 `/api/*` 仍需 Flask 后端，可用反向代理转发
- **PWA**：`dist/static/manifest.json` + `sw.js` 已就绪，需通过 HTTP(S) 访问才能安装

## 说明

本项目为个人备考工具，题库与复习资料随项目提供；`src/templates/期末复习总站.html` 是构建时提取复习资料内容与基础样式的原始模板。
