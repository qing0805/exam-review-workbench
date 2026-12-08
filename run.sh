#!/usr/bin/env bash
# 一键启动：加载 .env -> 检查依赖 -> 缺产物则构建 -> 启动 Flask
set -euo pipefail
cd "$(dirname "$0")"

if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi

PORT="${PORT:-3000}"

if ! python3 -c "import flask, requests, bs4" >/dev/null 2>&1; then
  echo ">> 首次运行，安装依赖..."
  python3 -m pip install -q -r requirements.txt
fi

if [ ! -f dist/index.html ]; then
  echo ">> 缺少构建产物，先执行 build.py..."
  python3 build.py
fi

echo ">> 清的期末复习工作台启动中: http://localhost:${PORT}/?sharecode=${SHARECODE:-5MCIOOJZOB}"
exec python3 app.py
