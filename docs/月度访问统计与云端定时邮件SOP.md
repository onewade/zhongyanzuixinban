# 中烟国际集团网站 — 月度访问统计与云端定时邮件 SOP

> **用途**：让任意接手的 AI 助手或运维人员清楚了解“中烟月度运营访问报告”的云端自动生成与邮件发送架构、常用手动补跑/重发命令、排障及凭据更换方式。
>
> **安全红线**：SMTP 授权码仅存于演示服务器 `/root/monthly_report/.env`（权限 `600`），**严禁写入任何 Git 提交或公开文档**。

---

## 一、云端自动运行架构（24h 在线，不依赖本地电脑开机）

月度报告已部署在 **演示服务器（`180.76.235.116`，root）** 上，通过 Linux `cron` 定时运行，无需本机开机、不受本地 AI 客户端沙箱（如 Codex `WinError 10013`）限制，也不会改动生产服务器环境。

| 项目 | 配置 |
|---|---|
| 运行主机 | 演示服务器 `180.76.235.116`（时区 `CST+0800` 北京时间） |
| 定时配置 | `/etc/cron.d/monthly-visit-report` |
| 触发时间 | **每月 1 日 09:00（北京时间）** 自动统计上一个自然月 |
| 工作目录 | `/root/monthly_report/` |
| 核心统计脚本 | `/root/monthly_report/monthly_visit_report.py` + `stats_visit.py`（通过 `/root/.ssh/id_ed25519_zhongyan_prod` 连接生产服务器 `103.107.88.249` 读取 `/var/log/nginx/access.log*`） |
| 自动发件入口 | `/root/monthly_report/send_monthly_report.py`（调用 `monthly_visit_report.generate_report` 后通过 QQ SMTP SSL 465 发送邮件与 `.docx` 附件） |
| SMTP 凭据文件 | `/root/monthly_report/.env`（`chmod 600`，仅 root 可读，**不入 Git**） |
| 收件邮箱 | `393806980@qq.com` |
| 运行日志 | `/root/monthly_report/cron.log` |
| 异常告警 | 若生成或读取失败，自动发送标题含 `[告警]` 的邮件并附带完整异常栈 |

> 脱敏后的参考脚本与 `.env.example` 归档于仓库 `deploy/demo/monthly_report/` 目录。

---

## 二、常见操作命令（给 AI 与运维直接复用）

以下操作均在演示服务器 `root@180.76.235.116` 的 `/root/monthly_report` 目录执行（建议显式带上 UTF-8 环境变量以兼容服务器 Python 3.6.8 中文文件名）：

### 1. 检查定时任务状态与历史日志
```bash
systemctl is-active crond
cat /etc/cron.d/monthly-visit-report
tail -n 50 /root/monthly_report/cron.log
ls -lt /root/monthly_report/*.docx
```

### 2. 手动补跑指定月份报告并自动发邮件
```bash
cd /root/monthly_report
LANG=en_US.utf8 LC_ALL=en_US.utf8 PYTHONIOENCODING=utf-8 \
  /usr/bin/python3 send_monthly_report.py --month 202612
```

### 3. 重发已生成的某月报告（测试发件或补发，不重拉日志）
```bash
cd /root/monthly_report
LANG=en_US.utf8 LC_ALL=en_US.utf8 PYTHONIOENCODING=utf-8 \
  /usr/bin/python3 send_monthly_report.py --resend-existing 202611 --subject-prefix "[补发] "
```

### 4. 更换收件人或更新 SMTP 授权码
无需改代码，直接编辑 `/root/monthly_report/.env`（保持 `chmod 600`）：
```env
SMTP_HOST=smtp.qq.com
SMTP_PORT=465
SMTP_USER=393806980@qq.com
SMTP_PASS=<16位QQ邮箱SMTP授权码>
MAIL_TO=393806980@qq.com
```
修改后用上面的 `--resend-existing` 命令发送一封测试邮件验证即可。如需多人收件，`MAIL_TO` 用英文逗号分隔。

---

## 三、本机临时拉取月中数据（截至今天）

如果用户在**月中**需要临时导出“本月 1 日至今”的访问统计报告放到本机桌面（而非等待每月 1 日自动月报）：
- 本机脚本位置：`zhongyan/tobacco-local-notes/资料/部署/monthly_via_demo.py`
- 运行方式（通过演示服务器跳板读取生产日志）：
  ```powershell
  $env:PYTHONUTF8 = "1"
  python monthly_via_demo.py --to-date
  ```
- 生成后将输出的 `中烟国际集团网站YYYY年M月访问统计报告（截至MM月DD日HH时MM分SS秒）.docx` 复制到桌面即可。

---

## 四、排障要点

1. **`crond` 未运行或未触发**：检查 `systemctl status crond`，确认 `/etc/cron.d/monthly-visit-report` 权限为 `644`、属主为 `root`、换行符为 LF 且末尾有换行。
2. **中文附件名乱码或 `UnicodeEncodeError`**：确认 cron 文件中保留了 `LANG=en_US.utf8`、`LC_ALL=en_US.utf8`、`PYTHONIOENCODING=utf-8`。
3. **SMTP 认证失败（535）**：QQ 邮箱修改密码或过期会导致旧授权码失效，在 QQ 邮箱网页版 → 设置 → 账号 → POP3/SMTP 服务重新生成 16 位授权码更新 `.env` 即可。
4. **本地 AI 客户端（如 Codex 桌面端）报 `WinError 10013`**：这是 Codex 后台定时任务强制 Windows 断网沙箱所致，切勿依赖本地 Codex 定时任务跑 SSH 拉日志，统一以本 SOP 的**演示服务器云端 cron** 为准。
