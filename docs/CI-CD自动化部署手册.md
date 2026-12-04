# 码帮智 · 教育智能体平台 — CI/CD 自动化部署手册

> 记录日期：2026-12-03
> 覆盖范围：用 GitHub Actions 实现 CI（自动测试）+ CD（自动部署到服务器），以及完整过程中遇到的坑、解决方案与避坑提示。
> 配套阅读：《生产环境部署手册.md》（手动部署步骤、两机拓扑、nginx/systemd 细节）。

---

## 一、整体流程（一张图看懂）

```
本地电脑 push ──▶ GitHub (master)
                     │
                     ▼
              GitHub Actions 触发 workflow
                     │
                     ├──▶ CI「测试」job  ── 在美国免费机器跑（装 torch、跑 pytest）
                     │         │
                     │         └── 通过 ──▶ CD「部署」job
                     │                        │
                     │                        ▼
                     │              B 服务器上的 self-hosted runner 执行
                     │              （git fetch + pip install + alembic + 重启服务 + 健康检查）
                     │                        │
                     ▼                        ▼
                 绿色 ✓                   绿色 ✓（日志里出现「部署成功」）
```

三个参与方：

| 角色 | 作用 |
|---|---|
| **本地电脑** | 写代码、push、生成 SSH 密钥 |
| **GitHub** | 存代码、触发 workflow、展示 CI/CD 结果（绿/红 + 日志） |
| **B 服务器** | 后端跑在这；装了 self-hosted runner 后，CD 任务在这里执行 |

---

## 二、核心结论（先记住，避免走弯路）

**国内服务器 + GitHub Actions 部署，一开始就直接用 self-hosted runner，不要走「GitHub 美国机器 SSH 连国内服务器」这条路。**

原因：GitHub Actions 的公共 runner 在**美国**，连中国大陆服务器 22 端口会被 **GFW 阻断**，表现为 `dial tcp ***:22: i/o timeout`（网络超时），跟 SSH 密钥、密码、安全组都无关，改什么都没用。

self-hosted runner 的思路是把「执行机」放到**你自己的服务器上**，任务在服务器本地跑，用**出站**连接（服务器 → GitHub 拉任务）替代**入站**连接（美国 → 服务器），恰好绕开被墙的那条链路。详见「坑 1」。

---

## 三、CI（测试）配置详解

文件：`.github/workflows/ci-cd.yml` 里的 `test` job。

```yaml
jobs:
  test:
    name: 测试 (CI)
    runs-on: ubuntu-latest        # 继续用美国免费机器，测试不碰服务器
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'   # 项目要求 >=3.11
          cache: 'pip'

      - name: 安装 torch（CPU 版）
        run: pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cpu

      - name: 安装依赖
        run: pip install -r requirements-dev.txt

      - name: 运行测试（跳过真实 RAG 集成测试）
        run: |
          pytest -q \
            --ignore=tests/contexts/sales_assistant/test_knowledge_base_integration.py \
            --ignore=tests/contexts/teaching_assistant/test_teaching_knowledge_base_integration.py
        env:
          LLM_PROVIDER: fake        # 测试里 LLM 走 fake，不调真实 API
```

关键点：

1. **先单独装 torch（CPU 版）**，再装 `requirements-dev.txt`。若让 pip 直接解析 CUDA 版 torch，会拉下几个 GB 的 CUDA 大包、又慢又容易超时。
2. **跳过 2 个真实 RAG 集成测试**：它们要加载 BGE-M3 模型 + 建 Milvus 库，CI 机器上不装这些重依赖，故跳过；其余全部测试在 CI 跑。
3. `LLM_PROVIDER: fake`：测试不调真实 DeepSeek，不需要 key。

---

## 四、CD（部署）配置详解

### 4.1 触发条件（`if`）

```yaml
deploy:
  name: 部署 (CD)
  needs: test            # CI 通过才部署
  if: github.ref == 'refs/heads/master' && (github.event_name == 'push' || github.event_name == 'workflow_dispatch')
  runs-on: self-hosted   # ★ 关键：跑在服务器自己的 runner 上
```

- **只有**「直接 push 到 master」或「手动 workflow_dispatch」才部署。
- **pull_request 不部署**（故意为之：防止 PR 还没合并就误部署到生产）。详见「坑 2」。

### 4.2 部署脚本（最终版，直接在本机执行）

self-hosted runner 跑在 B 服务器上，所以部署**不再需要 SSH**，直接在服务器本地执行命令：

```yaml
    steps:
      - name: 部署到本机
        run: |
          set -e
          cd /opt/ai-assistant-platform
          git fetch origin master
          git reset --hard origin/master
          .venv/bin/pip install -q -r requirements.txt
          .venv/bin/alembic upgrade head
          systemctl restart mbz-rag

          # 等待服务就绪（后端加载模型需要时间，最多等 60 秒）
          for i in $(seq 1 30); do
            if curl -sf http://127.0.0.1:8000/health; then
              echo "部署成功 ✅"
              exit 0
            fi
            sleep 2
          done

          echo "健康检查超时（服务未就绪）"
          systemctl --no-pager --lines=30 status mbz-rag
          exit 1
```

脚本逐条说明：

| 命令 | 作用 |
|---|---|
| `git fetch origin master` + `git reset --hard origin/master` | 拉最新代码并强制覆盖本地（比 `git pull` 稳，见「坑 4」） |
| `.venv/bin/pip install -q -r requirements.txt` | 更新依赖，`-q` 静音（都装好时不刷屏，只装新包/报错才输出，见「坑 14」） |
| `.venv/bin/alembic upgrade head` | 执行数据库迁移（**必须** `.venv/bin/alembic`，见「坑 5」；密码含 `%` 需转义，见「坑 12」；幂等，已最新则 no-op） |
| `systemctl restart mbz-rag` | 重启后端服务 |
| `for ... curl /health` 重试循环 | 每 2 秒试一次健康检查，最多 60 秒；后端加载模型需要几十秒，不能用固定 `sleep 3`（见「坑 13」） |

> **为什么保留 `pip install` 和 `alembic upgrade head` 这两步**：它们都是「幂等 + 静默」的——依赖已装好就 no-op，迁移已最新就 no-op。但**不能删**，否则以后 `requirements.txt` 加新依赖、或新增迁移文件时，部署就不会自动装/自动迁移了。

### 4.3 第一版（SSH 直连，已废弃）

> 记录在案，供理解演进过程。**此版在国内服务器上不可用**，会超时。

```yaml
  deploy:
    runs-on: ubuntu-latest          # 美国机器
    steps:
      - uses: appleboy/ssh-action@v1.2.0
        with:
          host: ${{ secrets.SSH_HOST }}
          username: ${{ secrets.SSH_USER }}
          key: ${{ secrets.SSH_KEY }}
          script: |
            cd /opt/ai-assistant-platform
            ...
```

问题：`appleboy/ssh-action` 从美国 runner SSH 连大陆服务器 22 端口 → `dial tcp ***:22: i/o timeout`（GFW 阻断）。

---

## 五、完整配置步骤（从零到跑通）

### 5.1 装 self-hosted runner（核心步骤）

1. GitHub 仓库 → **Settings → Actions → Runners** → **New self-hosted runner** → 选 **Linux + x64**。
2. 页面给两段命令，**在服务器上按顺序执行**（注意 root 用户必须带 `RUNNER_ALLOW_RUNASROOT=1`，见「坑 10」）：

```bash
# ① Download：建目录 + 下载 + 解压（版本号以页面为准）
mkdir -p actions-runner && cd actions-runner
curl -o actions-runner-linux-x64-2.XXX.0.tar.gz -L https://github.com/actions/runner/releases/download/v2.XXX.0/actions-runner-linux-x64-2.XXX.0.tar.gz
tar xzf ./actions-runner-linux-x64-2.XXX.0.tar.gz

# ② Configure：注册到仓库（token 以页面为准，有效期短，尽快用）
RUNNER_ALLOW_RUNASROOT="1" ./config.sh --url https://github.com/<用户名>/<仓库> --token <页面给的token>
```

3. configure 时会问几个问题，**全部回车用默认**（runner name 用默认主机名，labels 保留默认 `self-hosted,Linux,X64`）。
4. 装成常驻服务（否则关掉终端就停了）：

```bash
RUNNER_ALLOW_RUNASROOT="1" ./svc.sh install
```

5. **给 systemd 服务写环境变量**（关键，否则 start 会报 root 错）——`export` 只在当前 shell 有效，systemd 启动的新进程读不到，必须写进服务文件（服务名以 install 输出为准）：

```bash
# 服务名形如 actions.runner.<owner>-<repo>.<hostname>.service
mkdir -p /etc/systemd/system/actions.runner.<owner>-<repo>.<hostname>.service.d
echo '[Service]' > /etc/systemd/system/actions.runner.<owner>-<repo>.<hostname>.service.d/override.conf
echo 'Environment=RUNNER_ALLOW_RUNASROOT=1' >> /etc/systemd/system/actions.runner.<owner>-<repo>.<hostname>.service.d/override.conf
systemctl daemon-reload
```

6. 启动 + 验证：

```bash
./svc.sh start
./svc.sh status       # 显示 active (running)
journalctl -u actions.runner.<owner>-<repo>.<hostname>.service -n 20 --no-pager
# 看到 √ Connected to GitHub + Listening for Jobs 即成功
```

同时 GitHub 的 Runners 页面这台 runner 会变绿（**Idle**）。

> ⚠️ **runner 用 root 跑**：本项目部署脚本需要 `systemctl restart mbz-rag`（root 权限），所以用 root 跑 runner。root 跑需要**三处**都带 `RUNNER_ALLOW_RUNASROOT=1`：`config.sh`、`svc.sh install`、systemd 服务（override.conf）。若改用普通用户跑 runner，则要额外配 sudoers（更规范但更复杂，见「坑 10」）。

### 5.2 改 workflow

把 `.github/workflows/ci-cd.yml` 里 `deploy` 的 `runs-on: ubuntu-latest` 改成 `runs-on: self-hosted`，并按 4.2 换成「直接 run 本地命令」的脚本。CI（`test`）的 `runs-on: ubuntu-latest` **保持不动**。

### 5.3 触发与验证

- **触发**：push 到 master（自动），或 Actions 页手动 **Run workflow**（选 master 分支）。
- **看结果**：GitHub Actions 页 → CI/CD workflow → 两个 job 依次跑。CI 绿 → CD 绿（日志出现「部署成功 ✅」）即完成。
- **服务器复核**：

```bash
systemctl status mbz-rag --no-pager    # Active: active (running)
curl -s http://127.0.0.1:8000/health   # 返回正常 JSON
```

---

## 六、遇到的坑（按时间顺序，含解决 + 避坑）

### 坑 1（核心）：GitHub 美国 runner 连大陆服务器 22 端口超时（GFW 阻断）

- **症状**：CD 日志报 `dial tcp ***:22: i/o timeout`，30 秒后 `exit code 1`。
- **关键判断**：`i/o timeout`（**网络超时**）≠ `Permission denied`（认证失败）。超时 = 连接根本没建立，跟密钥/用户名/密码**完全无关**。
- **排查**：先看阿里云安全组 22 端口入方向规则，源是 `0.0.0.0/0`（全网开放）——安全组没问题，那就是 **GFW 阻断**（GitHub 机器在美国，连大陆服务器 SSH 被墙/丢包）。
- **解决**：改用 **self-hosted runner**（见第二章、5.1）。runner 部署在服务器上，任务本地执行，方向从「美国入站」变成「服务器出站」，绕开 GFW。
- **避坑提示**：国内服务器 + GitHub Actions，**一开始就直接上 self-hosted runner**，别浪费时间试 SSH 直连。

### 坑 2：PR 触发时 CD 不跑（deploy 被 skip）

- **症状**：CI 绿色了，但看不到 CD job（或显示灰色 Skipped）。
- **原因**：`deploy` 有 `if: github.ref == 'refs/heads/master' && (push || workflow_dispatch)`，PR 事件不满足条件，被跳过（**这是设计如此**）。
- **解决**：直接 push 到 master，或 Actions 页手动 **Run workflow**（选 master）。
- **避坑提示**：验证 CD 时用「手动 Run workflow」最省事，不用等 push。

### 坑 3：Windows PowerShell 生成 SSH 密钥的连环坑

> 这些坑只出现在「SSH 直连方案」里。最终 self-hosted runner 方案**不需要生成密钥**，但记录备查。

- **症状 1**：`ssh-keygen ... -N ""` 报 `option requires an argument -- N`。
  - **原因**：PowerShell 会把空字符串 `""` 剥离，`-N ""` 变成 `-N`（缺参数）。
  - **解决**：去掉 `-N ""`，回车后连按两次 Enter（空口令）。
- **症状 2**：`Saving key '~/.ssh/xxx' failed: No such file or directory`。
  - **原因**：`.ssh` 目录不存在。
  - **解决**：先 `New-Item -ItemType Directory -Force -Path $env:USERPROFILE\.ssh`，再用完整路径生成。
- **症状 3**：`ssh-copy-id` 提示 CommandNotFound。
  - **原因**：Windows 没有这个命令。
  - **解决**：用 `Get-Content $env:USERPROFILE\.ssh\xxx.pub | Set-Clipboard` 复制公钥，再登录服务器手动 `echo '公钥' >> ~/.ssh/authorized_keys`（FinalShell 右键粘贴）。

### 坑 4：服务器 `git pull` 报「本地改动会被覆盖」

- **症状**：`git pull` 失败：`local changes to requirements.txt would be overwritten`。
- **原因**：服务器上工作区有本地改动，与远端冲突。
- **解决**：部署脚本改用 `git fetch origin master && git reset --hard origin/master`（先拉取、再强制覆盖本地），幂等、稳定。
- **避坑提示**：CD 里**永远用 fetch + reset --hard**，不要用 `git pull`，避免交互式合并和冲突卡住自动化。

### 坑 5：`alembic` 命令不能用 `python -m alembic`

- **原因**：项目根目录有同名 `alembic/` 目录，会**遮蔽** alembic 包，`python -m alembic` 找不到模块。
- **解决**：用虚拟环境里的可执行文件 `.venv/bin/alembic upgrade head`。
- **避坑提示**：迁移命令统一写 `.venv/bin/alembic`，别用 `python -m alembic`。

### 坑 6：systemd 模块名写错（`app.main:app` vs `api.main:app`）

- **症状**：`ModuleNotFoundError: No module named 'app'`，服务起不来。
- **原因**：项目入口在 `api/main.py`，不是 `app/main.py`。
- **解决**：`ExecStart` 里用 `api.main:app`。
- **避坑提示**：本项目所有部署/启动命令，入口都是 `api.main:app`。

### 坑 7：CI 里 torch 装成 CUDA 版导致又慢又超时

- **症状**：CI 装依赖阶段耗时长、或磁盘/超时失败。
- **原因**：直接 `pip install torch` 会解析 CUDA 大包（几个 GB）。
- **解决**：先 `pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cpu`（CPU 版），再装其余依赖。
- **避坑提示**：CI 装 torch **必须指定 CPU 源**。

### 坑 8：服务器下载 runner 包慢/失败

- **症状**：`curl ... github.com/actions/runner/releases/...` 卡住不动。
- **原因**：大陆服务器连 GitHub release 慢。
- **解决**：用加速代理重下：`curl -o ... -L https://ghproxy.net/https://github.com/actions/runner/releases/download/v2.XXX.0/actions-runner-linux-x64-2.XXX.0.tar.gz`。
- **避坑提示**：下载时看进度条百分比是否在涨；卡住超 1-2 分钟就 Ctrl+C 换镜像。

### 坑 9：configure 的 token 过期

- **原因**：GitHub 给的 `--token` 是**临时**的，有效期短。
- **避坑提示**：从页面复制 token 后**尽快执行** configure；过期就回 Runners 页面重新生成。

### 坑 10：config.sh / run.sh 禁止 root（`Must not run with sudo`）

- **症状**：`./config.sh` 报 `Must not run with sudo`；`./run.sh` 报 `Must not run interactively with sudo`。
- **原因**：runner 脚本硬编码检查 `id -u` = 0（root）就拒绝，条件是 `[ $user_id -eq 0 -a -z "$RUNNER_ALLOW_RUNASROOT" ]`——官方留了后门变量 `RUNNER_ALLOW_RUNASROOT`。
- **关键判断**：`env -i` 清空所有环境变量后**依然报错**，说明是硬性禁止 root，不是 `SUDO_USER` 残留。别去 `unset SUDO_USER` 白折腾。
- **解决**：设 `RUNNER_ALLOW_RUNASROOT="1"`。root 跑 runner 要**三处**都带：① `RUNNER_ALLOW_RUNASROOT="1" ./config.sh ...`；② `RUNNER_ALLOW_RUNASROOT="1" ./svc.sh install`；③ systemd 服务写 `Environment=RUNNER_ALLOW_RUNASROOT=1`（因为 systemd 启动的新进程读不到 shell 的 `export`）。
- **避坑提示**：先 `grep -n "Must not run" config.sh` 看检查代码，确认是 `RUNNER_ALLOW_RUNASROOT` 控制后，直接加变量即可，不用改脚本。

### 坑 11：FinalShell 粘贴 heredoc / 长命令被拆行

- **症状 1**：heredoc（`cat > file <<'EOF'`）回车后不结束，一直卡在 `>` 提示符。
  - **原因**：复制代码块时带了前导空格，`EOF` 前面有空格就不被识别为结束标记。
  - **解决**：改用 `echo '...' > file` 逐行写，避免 heredoc。
- **症状 2**：长命令（`mkdir ... && echo ... && systemctl ...`）粘贴后报 `syntax error near unexpected token` 或 `Permission denied`。
  - **原因**：长命令被 FinalShell 折行拆断，bash 当成多条独立命令。
  - **解决**：把命令拆成短的、逐条执行；用变量（如 `SVC=xxx.service`）缩短路径。
- **避坑提示**：给服务器的命令尽量短、避免 heredoc、一条一条单独复制粘贴；长路径用变量代替。

### 坑 12：alembic 数据库密码含 `%` 导致插值报错

- **症状**：CD 里 `.venv/bin/alembic upgrade head` 报 `ValueError: invalid interpolation syntax in '...' at position 24`。
- **原因**：`DATABASE_URL` 密码含 `%`（或含 `@`/`#` 被 URL 编码成 `%xx`）。alembic 用 `configparser` 存 URL，`%` 被当插值语法（`%(name)s`），孤立 `%` 就报错。FastAPI 应用本身连数据库**不受影响**（SQLAlchemy 直接解析 URL），只有 alembic 这步炸。
- **解决**：`alembic/env.py` 里把 `%` 转义成 `%%`：
  ```python
  config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))
  ```
  configparser 读取时会把 `%%` 自动还原成 `%`，URL 正确。
- **避坑提示**：数据库密码含 `@` 时，在 URL 里必须写成 `%40`（否则 `user:pass@host` 的 `@` 被当成分隔符）；含 `%` 时 env.py 要转义。

### 坑 13：`sleep 3` 太短，后端加载模型未就绪，健康检查失败

- **症状**：CD 里服务已 `active (running)`，但 `curl /health` 失败，触发 `systemctl status` 打印 + exit 1。
- **原因**：后端启动要加载 Milvus + BGE-M3 + torch（几十秒），`sleep 3` 时服务还在初始化，`/health` 没就绪。
- **判断**：看 `systemctl status` 里 `Memory` 才 100~200MB（模型没加载完）、`Tasks` 少、`3s ago`，都是「还没 ready」的信号。
- **解决**：健康检查改成**重试循环**（每 2 秒试一次，最多 60 秒），不用固定 `sleep 3` 后单次 curl。
- **避坑提示**：重依赖（模型）服务部署后，健康检查一律用重试，别用固定 sleep。

### 坑 14：`pip install` 刷屏

- **症状**：CD 日志刷一屏 `Requirement already satisfied: ...`。
- **原因**：`pip install -r requirements.txt` 默认逐条打印检查结果。
- **解决**：加 `-q` 静音：`pip install -q -r requirements.txt`（都装好时几乎静默，只装新包/报错才输出）。
- **避坑提示**：可以加 `-q`，但**别删掉 pip install 这步**——以后 `requirements.txt` 加新依赖时靠它自动装。

### 坑 15：部署后 CPU 持续高负载（待排查）

- **现象**：CI/CD 部署成功后，服务器 CPU 持续 90%+，与之前（10% 以内）不同。
- **排查命令**：
  ```bash
  top -bn1 | head -20              # 看哪个进程占 CPU
  ps aux --sort=-%cpu | head -10   # 按 CPU 排序找元凶
  ```
- **可能方向**（未定论，需用上面的命令确认）：
  1. 后端服务加载/推理模型（BGE-M3 embedding、Milvus 检索）导致的 CPU 密集——观察是否加载完回落。
  2. self-hosted runner 进程异常（.NET 空转）。
  3. 其他进程。
- **避坑提示**：部署完别只看「服务起来了」，还要 `top` 扫一眼 CPU/内存是否正常，异常高就定位到具体进程再处理。

---

## 七、self-hosted runner 资源占用（实测）

| 状态 | CPU | 内存 | 网络 |
|---|---|---|---|
| 空闲（99% 时间） | <1% | 实测约 53MB | 每 ~50 秒一个空请求 |
| 有任务（push 后几十秒） | 跑部署命令本身 | 任务占用 | 正常 |

- **实测**：runner 常驻内存 **53.3MB**（`systemctl status` 里 `Memory` 字段），比预估的 100~300MB 还省。
- 测试（CI）用美国免费机器跑，**不占服务器资源**；服务器上的 runner 只负责 CD 的轻量部署命令（git fetch / pip install / 重启服务），不装 torch、不跑测试。
- **注意**：**后端服务**（`mbz-rag`）加载模型时内存会涨到 GB 级、CPU 短期升高——这是后端本身的开销，与 runner 无关（相关排查见「坑 15」）。

---

## 八、常用运维命令（runner）

```bash
./svc.sh status          # 看 runner 状态（在 actions-runner 目录下）
./svc.sh restart         # 重启 runner
./svc.sh stop            # 停止 runner
./svc.sh uninstall       # 卸载 systemd 服务

journalctl -u actions.runner.* -f   # 看 runner 日志（root 跑时服务名类似）
```

GitHub 侧：Settings → Actions → Runners 页面可查看/下线 runner。

---

## 九、最终状态（2026-12-03 已跑通）

- **CI（测试）✅**：push / PR 触发，美国免费机器跑 pytest（跳过 2 个 RAG 集成测试）。
- **CD（部署）✅**：CI 通过后，服务器 runner 本地执行 `git fetch → pip install -q → alembic upgrade → 重启 mbz-rag → 健康检查重试`，最终输出「部署成功 ✅」。
- **复核**：`systemctl status mbz-rag` 显示 `active (running)`；`curl http://127.0.0.1:8000/health` 返回 200。

首次跑通的日志特征（供日后比对）：

```text
INFO  [alembic.runtime.migration] Context impl MySQLImpl.
INFO  [alembic.runtime.migration] Will assume non-transactional DDL.
...（服务重启）
INFO:  Application startup complete.
INFO:  127.0.0.1:xxxxx - "GET /health HTTP/1.1" 200 OK
部署成功 ✅
```
