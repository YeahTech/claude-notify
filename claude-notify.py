#!/usr/bin/env python3
"""Claude Code 邮件通知脚本 — Hook 模式 + 包裹模式，仅标准库。"""

import email.message
import json
import os
import smtplib
import ssl
import subprocess
import sys

CONFIG_PATH = os.path.expanduser("~/.claude/notify-config.json")
SEP = "=" * 40
TIMEOUT = 10
MAX_PROMPT = 500


def load_smtp_config():
    """加载 ~/.claude/notify-config.json，返回 email 配置或 None。"""
    if not os.path.isfile(CONFIG_PATH):
        return None
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        print(f"[claude-notify] 配置文件 JSON 格式错误: {e}", file=sys.stderr)
        return None
    ec = config.get("channels", {}).get("email")
    if not isinstance(ec, dict) or not ec.get("enabled"):
        return None
    for key in ("smtp_host", "smtp_port", "username", "password", "from_addr", "to_addr"):
        if key not in ec:
            print(f"[claude-notify] 邮箱配置缺少必要字段: {key}", file=sys.stderr)
            return None
    if isinstance(ec["smtp_port"], str):
        try:
            ec["smtp_port"] = int(ec["smtp_port"])
        except ValueError:
            print(f"[claude-notify] smtp_port 值无效: {ec['smtp_port']}", file=sys.stderr)
            return None
    return ec


def get_last_user_prompt(transcript_path):
    """从 JSONL 对话记录末尾反向读取，返回最后一条用户 prompt。"""
    if not transcript_path or not os.path.isfile(transcript_path):
        return ""
    try:
        with open(transcript_path, "rb") as f:
            f.seek(0, os.SEEK_END)
            pos = f.tell()
            leftover = b""
            while pos > 0:
                step = min(4096, pos)
                pos -= step
                f.seek(pos)
                data = f.read(step) + leftover
                *lines, leftover = data.split(b"\n")
                for line in reversed(lines):
                    if not line.strip():
                        continue
                    try:
                        rec = json.loads(line.decode("utf-8"))
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        continue
                    if rec.get("type") == "user":
                        msg = rec.get("message", {})
                        if isinstance(msg, dict) and msg.get("role") == "user":
                            content = msg.get("content")
                            if isinstance(content, str):
                                return content
            # 最后处理 leftover（文件第一行）
            if leftover.strip():
                try:
                    rec = json.loads(leftover.decode("utf-8"))
                except (json.JSONDecodeError, UnicodeDecodeError):
                    return ""
                if rec.get("type") == "user":
                    msg = rec.get("message", {})
                    if isinstance(msg, dict) and msg.get("role") == "user":
                        content = msg.get("content")
                        if isinstance(content, str):
                            return content
    except OSError:
        pass
    return ""


def build_email_body(info):
    """构建邮件主题和正文。"""
    folder = os.path.basename(info.get("cwd") or "")
    subject = f"[{folder}]: ✅ 任务完成!"

    prompt = info.get("user_prompt") or ""
    parts = []
    if prompt.strip():
        if len(prompt) > MAX_PROMPT:
            prompt = prompt[:MAX_PROMPT] + "..."
        parts.extend([SEP, "📑 你的任务", SEP, prompt, ""])

    parts.extend([
        "Claude Code 通知", "",
        SEP, "会话信息", SEP,
        f"会话ID: {info.get('session_id') or ''}",
        f"工作目录: {info.get('cwd') or ''}",
        f"权限模式: {info.get('permission_mode') or ''}",
        f"事件类型: {info.get('hook_event_name') or ''}",
        "",
        SEP, "通知内容", SEP,
        f"类型: {info.get('notification_type') or ''}",
        f"标题: {info.get('title') or ''}",
        f"消息: {info.get('message') or ''}",
    ])
    return subject, "\n".join(parts)


def send_email(config, info):
    """通过 SMTP 发送邮件，所有异常内部捕获。"""
    try:
        subject, body = build_email_body(info)
        msg = email.message.EmailMessage()
        msg["Subject"] = subject
        msg["From"] = config["from_addr"]
        msg["To"] = config["to_addr"]
        msg.set_content(body, subtype="plain", charset="utf-8")

        host, port = config["smtp_host"], config["smtp_port"]
        if port == 465:
            ctx = ssl.create_default_context()
            server = smtplib.SMTP_SSL(host, port, timeout=TIMEOUT, context=ctx)
        else:
            server = smtplib.SMTP(host, port, timeout=TIMEOUT)
            server.starttls()

        server.login(config["username"], config["password"])
        server.send_message(msg)
        server.quit()
        print(f"[claude-notify] 邮件已发送到 {config['to_addr']}")
    except smtplib.SMTPAuthenticationError:
        print("[claude-notify] 邮件发送失败: SMTP 认证失败，请检查用户名和密码", file=sys.stderr)
    except (smtplib.SMTPException, OSError, ssl.SSLError) as e:
        print(f"[claude-notify] 邮件发送失败: {e}", file=sys.stderr)


def parse_hook_input():
    """检测 stdin 是否为 Hook 调用，返回解析后的 dict 或 None。"""
    if sys.stdin.isatty():
        return None
    raw = sys.stdin.read()
    if not raw or not raw.strip():
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    if "notification_type" in data:
        data.setdefault("hook_event_name", "Notification")
        return data
    if data.get("hook_event_name") == "Stop":
        return data
    return None


def run_wrapped_command(args):
    """执行包裹的命令，返回 exit_code。"""
    if not args:
        print("[claude-notify] 未提供要执行的命令", file=sys.stderr)
        return 1
    print(f"[claude-notify] 执行: {' '.join(args)}")
    try:
        return subprocess.run(args).returncode
    except FileNotFoundError:
        print(f"[claude-notify] 命令未找到: {args[0]}", file=sys.stderr)
        return 127
    except PermissionError:
        print(f"[claude-notify] 权限不足: {args[0]}", file=sys.stderr)
        return 126
    except KeyboardInterrupt:
        print("[claude-notify] 命令被中断", file=sys.stderr)
        return 130


def _get(info, key):
    """安全获取 info 字段，返回空字符串如果不存在。"""
    return info.get(key) or ""


def main():
    """入口：Hook 模式 > 包裹模式 > 用法提示。"""
    # Hook 模式
    hook = parse_hook_input()
    if hook is not None:
        cfg = load_smtp_config()
        if cfg is None:
            sys.exit(0)
        prompt = get_last_user_prompt(_get(hook, "transcript_path"))
        send_email(cfg, {
            "notification_type": _get(hook, "notification_type"),
            "title": _get(hook, "title"),
            "message": _get(hook, "message"),
            "session_id": _get(hook, "session_id"),
            "transcript_path": _get(hook, "transcript_path"),
            "cwd": _get(hook, "cwd"),
            "permission_mode": _get(hook, "permission_mode"),
            "hook_event_name": _get(hook, "hook_event_name"),
            "user_prompt": prompt,
        })
        sys.exit(0)

    # 包裹模式
    if len(sys.argv) > 1:
        rc = run_wrapped_command(sys.argv[1:])
        cfg = load_smtp_config()
        if cfg is not None:
            status = "成功" if rc == 0 else "失败"
            send_email(cfg, {
                "notification_type": "命令执行完成",
                "title": sys.argv[1],
                "message": f"退出码: {rc} ({status})",
                "session_id": "wrapper",
                "transcript_path": "",
                "cwd": os.getcwd(),
                "permission_mode": "default",
                "hook_event_name": "命令执行",
                "user_prompt": " ".join(sys.argv[1:]),
            })
        sys.exit(rc)

    # 用法
    print(
        "[claude-notify] 用法:\n"
        "  Hook 模式: echo '...' | claude-notify.py\n"
        "  包装模式: claude-notify.py <command>",
        file=sys.stderr,
    )
    sys.exit(1)


if __name__ == "__main__":
    main()
