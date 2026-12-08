#!/usr/bin/env bash
# =============================================================================
# 码帮智·教育智能体平台 — Ubuntu 一键部署脚本
#
# 用法（在 Linux 服务器上，root 或有 sudo 权限的用户执行）：
#   sudo bash deploy.sh
#
# 可选环境变量覆盖默认配置：
#   APP_DIR             项目安装目录（默认 /opt/ai-assistant-platform）
#   PYTHON              python 解释器（默认 python3.11）
#   DEEPSEEK_API_KEY    DeepSeek Key（不设则交互式输入）
#   MYSQL_PASSWORD      MySQL 业务库密码（不设则交互式输入）
#   SKIP_KB=1           跳过知识库重建
#
# ⚠️ 前置：知识库源文件（gitignore，不会随 git 上传）需先放到服务器，
#    见本脚本下方「部署前必读」。
# =============================================================================
set -euo pipefail

# ---------------------------------------------------------------- 配置项 ----
APP_NAME="ai-assistant-platform"
APP_DIR="${APP_DIR:-/opt/ai-assistant-platform}"
PYTHON="${PYTHON:-python3.11}"
VENV_DIR="$APP_DIR/.venv"

PORT=8000
SERVICE_USER="${SERVICE_USER:-$SUDO_USER}"   # systemd 运行用户（默认当前 sudo 用户）
SERVICE_USER="${SERVICE_USER:-ubuntu}"

# 数据库
MYSQL_DB="ai_assistant"
MYSQL_USER="ai"
MYSQL_PASSWORD="${MYSQL_PASSWORD:-}"

# DeepSeek
DEEPSEEK_API_KEY="${DEEPSEEK_API_KEY:-}"
DEEPSEEK_BASE_URL="https://api.deepseek.com/v1"
DEEPSEEK_MODEL="deepseek-chat"

# DashScope（阿里在线向量，默认 embedding provider）
DASHSCOPE_API_KEY="${DASHSCOPE_API_KEY:-}"
DASHSCOPE_EMBEDDING_MODEL="text-embedding-v4"

# torch（CPU 版）
TORCH_VERSION="2.11.0"
TORCH_INDEX="https://download.pytorch.org/whl/cpu"

# ---------------------------------------------------------------- 工具函数 ----
GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
step() { echo -e "${GREEN}==>${NC} $*"; }
warn() { echo -e "${YELLOW}[!]${NC} $*"; }
die()  { echo -e "${RED}[x]${NC} $*" >&2; exit 1; }

# ---------------------------------------------------------------- 部署前必读 ----
cat <<'EOF'
部署前必读：以下知识库源文件在 .gitignore 里，git clone 不会带上，需先从开发机上传：

  contexts/sales_assistant/data/faq.md
  contexts/teaching_assistant/data/docs/*.md   （整个 docs 目录）

上传示例（在开发机执行，把 <server> 换成你的服务器地址）：
  scp contexts/sales_assistant/data/faq.md <server>:/opt/ai-assistant-platform/contexts/sales_assistant/data/
  scp -r contexts/teaching_assistant/data/docs <server>:/opt/ai-assistant-platform/contexts/teaching_assistant/data/

（可选）用 SKIP_KB=1 跳过知识库重建，仅部署服务本体。
EOF
echo

# ---------------------------------------------------------------- 0. 前置检查 ----
step "检查运行身份"
[ "$(id -u)" -eq 0 ] || die "请用 root 执行：sudo bash deploy.sh"

step "检查 python"
command -v "$PYTHON" >/dev/null 2>&1 || die "未找到 $PYTHON，请先安装（如 sudo apt install python3.11 python3.11-venv）"

step "检查 MySQL"
command -v mysql >/dev/null 2>&1 || die "未找到 mysql 客户端，请先安装 MySQL 8（sudo apt install mysql-server）"

step "检查项目目录"
if [ ! -d "$APP_DIR" ]; then
  die "项目目录 $APP_DIR 不存在。请先拉代码：\n  sudo git clone <仓库地址> $APP_DIR"
fi
cd "$APP_DIR"

# ---------------------------------------------------------------- 1. 系统依赖 ----
step "安装系统依赖（python venv / 编译工具）"
apt-get update -y
apt-get install -y "$PYTHON" "$PYTHON-venv" "$PYTHON-dev" build-essential

# ---------------------------------------------------------------- 2. Python 环境 ----
step "创建虚拟环境并安装依赖"
"$PYTHON" -m venv "$VENV_DIR"
PIP="$VENV_DIR/bin/pip"
"$PIP" install -U pip

# torch 单独装（CPU 版，避免默认拉 CUDA 大包）
step "安装 torch（CPU 版）"
"$PIP" install "torch==$TORCH_VERSION" --index-url "$TORCH_INDEX"

step "安装项目依赖"
[ -f requirements.txt ] || die "缺少 requirements.txt"
"$PIP" install -r requirements.txt

# ---------------------------------------------------------------- 3. 配置 .env ----
step "生成 .env"
if [ -z "$DEEPSEEK_API_KEY" ]; then
  read -rsp "请输入 DeepSeek API Key（输入不回显）：" DEEPSEEK_API_KEY; echo
fi
[ -n "$DEEPSEEK_API_KEY" ] || die "DeepSeek API Key 不能为空"

if [ -z "$DASHSCOPE_API_KEY" ]; then
  read -rsp "请输入阿里 DashScope API Key（输入不回显）：" DASHSCOPE_API_KEY; echo
fi
[ -n "$DASHSCOPE_API_KEY" ] || die "DashScope API Key 不能为空"

if [ -z "$MYSQL_PASSWORD" ]; then
  read -rsp "请输入 MySQL 业务库密码（输入不回显）：" MYSQL_PASSWORD; echo
fi
[ -n "$MYSQL_PASSWORD" ] || die "MySQL 密码不能为空"

cat > .env <<EOF
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=$DEEPSEEK_API_KEY
DEEPSEEK_BASE_URL=$DEEPSEEK_BASE_URL
DEEPSEEK_MODEL=$DEEPSEEK_MODEL
EMBEDDING_PROVIDER=dashscope
DASHSCOPE_API_KEY=$DASHSCOPE_API_KEY
DASHSCOPE_EMBEDDING_MODEL=$DASHSCOPE_EMBEDDING_MODEL
DATABASE_URL=mysql+pymysql://$MYSQL_USER:$MYSQL_PASSWORD@127.0.0.1:3306/$MYSQL_DB?charset=utf8mb4
EOF
chmod 600 .env
warn ".env 已生成（含明文密钥，权限 600，勿提交到 git）"

# ---------------------------------------------------------------- 4. MySQL 建库 ----
step "创建 MySQL 数据库与用户"
mysql -uroot <<SQL
CREATE DATABASE IF NOT EXISTS \`$MYSQL_DB\` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS '$MYSQL_USER'@'localhost' IDENTIFIED BY '$MYSQL_PASSWORD';
ALTER USER '$MYSQL_USER'@'localhost' IDENTIFIED BY '$MYSQL_PASSWORD';
GRANT ALL PRIVILEGES ON \`$MYSQL_DB\`.* TO '$MYSQL_USER'@'localhost';
FLUSH PRIVILEGES;
SQL

# ---------------------------------------------------------------- 5. 数据库迁移 ----
step "执行数据库迁移（alembic upgrade head）"
"$VENV_DIR/bin/alembic" upgrade head

# ---------------------------------------------------------------- 6. 知识库重建 ----
if [ "${SKIP_KB:-0}" = "1" ]; then
  warn "SKIP_KB=1，跳过知识库重建"
else
  step "重建知识库（首次会从 hf-mirror 下载 BGE-M3 模型，约 2GB，耐心等待）"
  # 首次放开离线限制，允许下载模型；后续启动仍保持离线（模型已入缓存）
  export HF_HUB_OFFLINE=0
  export TRANSFORMERS_OFFLINE=0
  export HF_ENDPOINT="https://hf-mirror.com"

  if [ ! -f contexts/sales_assistant/data/faq.md ]; then
    warn "缺少 contexts/sales_assistant/data/faq.md，跳过销售 FAQ 知识库"
  else
    "$VENV_DIR/bin/python" -m contexts.sales_assistant.infrastructure.build_knowledge_base
  fi

  if [ ! -d contexts/teaching_assistant/data/docs ]; then
    warn "缺少 contexts/teaching_assistant/data/docs，跳过助教课程知识库"
  else
    "$VENV_DIR/bin/python" -m contexts.teaching_assistant.infrastructure.build_chunks
    "$VENV_DIR/bin/python" -m contexts.teaching_assistant.infrastructure.build_knowledge_base
  fi
fi

# ---------------------------------------------------------------- 7. systemd 服务 ----
step "注册 systemd 服务"
cat > /etc/systemd/system/$APP_NAME.service <<EOF
[Unit]
Description=AI Assistant Platform
After=network.target mysql.service

[Service]
User=$SERVICE_USER
Group=$SERVICE_USER
WorkingDirectory=$APP_DIR
Environment=PATH=$VENV_DIR/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
Environment=HF_HUB_OFFLINE=1
Environment=TRANSFORMERS_OFFLINE=1
ExecStart=$VENV_DIR/bin/uvicorn api.main:app --host 0.0.0.0 --port $PORT
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now "$APP_NAME"

# ---------------------------------------------------------------- 8. 验证 ----
step "验证服务"
sleep 3
if curl -sf "http://127.0.0.1:$PORT/health" >/dev/null; then
  step "部署完成 ✅  服务运行中：http://127.0.0.1:$PORT/health"
else
  warn "健康检查未通过，请查看日志：journalctl -u $APP_NAME -n 50 -f"
fi

echo
echo "常用命令："
echo "  查看日志   journalctl -u $APP_NAME -f"
echo "  重启服务   systemctl restart $APP_NAME"
echo "  查看状态   systemctl status $APP_NAME"
echo "  Swagger    http://<服务器IP>:$PORT/docs"
