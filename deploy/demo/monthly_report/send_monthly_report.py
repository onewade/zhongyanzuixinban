#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate monthly visit report and email the Word attachment via SMTP.

Archived copy of /root/monthly_report/send_monthly_report.py on demo server (180.76.235.116).
Credentials are stored separately in /root/monthly_report/.env (chmod 600, not committed to Git).
"""

import argparse
import json
import smtplib
import traceback
from datetime import datetime
from email.header import Header
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from pathlib import Path

import monthly_visit_report as report

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"


def load_env(path: Path) -> dict:
    cfg = {}
    if not path.is_file():
        raise FileNotFoundError("Missing env file: {}".format(path))
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        cfg[k.strip()] = v.strip().strip('"').strip("'")
    return cfg


def send_email(cfg: dict, subject: str, body: str, attachment_path: Path = None):
    host = cfg["SMTP_HOST"]
    port = int(cfg.get("SMTP_PORT", "465"))
    user = cfg["SMTP_USER"]
    password = cfg["SMTP_PASS"]
    mail_to = [x.strip() for x in cfg["MAIL_TO"].split(",") if x.strip()]

    msg = MIMEMultipart()
    msg["From"] = formataddr((str(Header("中烟网站月报任务", "utf-8")), user))
    msg["To"] = ", ".join(mail_to)
    msg["Subject"] = Header(subject, "utf-8")
    msg.attach(MIMEText(body, "plain", "utf-8"))

    if attachment_path is not None and attachment_path.is_file():
        data = attachment_path.read_bytes()
        part = MIMEApplication(data, _subtype="vnd.openxmlformats-officedocument.wordprocessingml.document")
        part.add_header("Content-Disposition", "attachment", filename=("utf-8", "", attachment_path.name))
        msg.attach(part)

    with smtplib.SMTP_SSL(host, port, timeout=30) as smtp:
        smtp.login(user, password)
        smtp.sendmail(user, mail_to, msg.as_string())


def build_body(summary: dict, title_month: str) -> str:
    total = summary.get("total_visits", 0)
    unique_ips = summary.get("unique_ips", 0)
    cats = summary.get("categories", {})
    labels = [("Mainland", "中国内地"), ("HK", "中国香港"), ("Overseas", "海外/其他")]
    cat_lines = []
    for key, name in labels:
        info = cats.get(key, {"visits": 0, "unique_ips": 0})
        pct = (info["visits"] / total * 100.0) if total else 0.0
        cat_lines.append("  - {}：{} 次（独立 IP {} 个，占比 {:.1f}%）".format(name, info["visits"], info["unique_ips"], pct))

    return "\n".join([
        "您好，中烟国际集团网站 {} 访问统计报告已自动生成，完整 Word 报告请查收附件。".format(title_month),
        "",
        "【核心数据摘要】",
        "统计周期：{}".format(summary.get("period_display", title_month)),
        "总访问次数：{} 次".format(total),
        "独立 IP 数：{} 个".format(unique_ips),
        "地域分布：",
        "\n".join(cat_lines),
        "生成时间：{}".format(summary.get("generated_at", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))),
        "",
        "—— 本邮件由演示服务器每月 1 日 09:00 定时任务自动发送 ——",
    ])


def main():
    parser = argparse.ArgumentParser(description="Generate and email monthly website visit report.")
    parser.add_argument("--month", help="Month to generate, format YYYYMM. Default: previous month.")
    parser.add_argument("--resend-existing", help="Only send already generated report for YYYYMM (for test/resend).")
    parser.add_argument("--subject-prefix", default="", help="Optional subject prefix, e.g. [测试验证] ")
    args = parser.parse_args()

    cfg = load_env(ENV_FILE)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if args.resend_existing:
        ym = args.resend_existing
        if len(ym) != 6 or not ym.isdigit():
            raise SystemExit("--resend-existing must be YYYYMM")
        year, month = int(ym[:4]), int(ym[4:])
        title_month = "{}年{}月".format(year, month)
        summary_path = BASE_DIR / "stats_{}_summary.json".format(ym)
        report_path = BASE_DIR / "中烟国际集团网站{}年{}月访问统计报告.docx".format(year, month)
        if not summary_path.is_file() or not report_path.is_file():
            raise FileNotFoundError("Existing report/summary not found for {}".format(ym))
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        subject = "{}中烟国际集团网站{}访问统计报告".format(args.subject_prefix, title_month)
        body = build_body(summary, title_month)
        send_email(cfg, subject, body, report_path)
        print("[{}] Email sent (existing): {} -> {}".format(now_str, report_path.name, cfg["MAIL_TO"]))
        return

    if args.month:
        if len(args.month) != 6 or not args.month.isdigit():
            raise SystemExit("--month must be YYYYMM")
        year, month = int(args.month[:4]), int(args.month[4:])
    else:
        year, month = report.previous_month()

    title_month = "{}年{}月".format(year, month)
    try:
        summary = report.generate_report(year, month)
        report_path = BASE_DIR / summary["files"]["word"]
        subject = "{}中烟国际集团网站{}访问统计报告".format(args.subject_prefix, title_month)
        body = build_body(summary, title_month)
        send_email(cfg, subject, body, report_path)
        print("[{}] Report generated and emailed: {} -> {}".format(now_str, report_path.name, cfg["MAIL_TO"]))
    except Exception:
        err_trace = traceback.format_exc()
        print("[{}] ERROR:\n{}".format(now_str, err_trace))
        try:
            send_email(
                cfg,
                "[告警] 中烟国际集团网站{}访问统计报告生成失败".format(title_month),
                "定时任务执行时间：{}\n\n错误信息：\n{}".format(now_str, err_trace),
                None,
            )
        except Exception:
            print("[{}] Failed to send alert email:\n{}".format(now_str, traceback.format_exc()))
        raise


if __name__ == "__main__":
    main()
