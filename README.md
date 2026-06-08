# claude-notify

Claude Code 任务完成邮件通知脚本。纯 Python 标准库实现，零依赖。

Email notification script for [Claude Code](https://docs.anthropic.com/en/docs/claude-code). Zero dependencies — Python standard library only.

---

## ✨ 功能 / Features

- **Hook 模式** — 作为 Claude Code 的 `Notification` / `Stop` Hook 自动触发，任务完成时发送邮件
- **包裹模式** — 包裹任意命令，命令执行结束后发送邮件通知（含退出码）
- **用户 Prompt 提取** — 自动从对话记录中读取最后一条用户 prompt，写入邮件正文
- **SMTP TLS / SSL** — 支持 STARTTLS（端口 587）和 SMTP_SSL（端口 465）
- **纯标准库** — 无需 pip install，开箱即用

## 📦 安装 / Install

```bash
# 克隆仓库
git clone https://github.com/<your-username>/claude-notify.git
cd claude-notify

# 添加执行权限
chmod +x claude-notify.py
```

## ⚙️ 配置 / Configuration

创建 `~/.claude/notify-config.json`：

```json
{
  "channels": {
    "email": {
      "enabled": true,
      "smtp_host": "smtp.gmail.com",
      "smtp_port": 587,
      "username": "your-email@gmail.com",
      "password": "your-app-password",
      "from_addr": "your-email@gmail.com",
      "to_addr": "recipient@example.com"
    }
  }
}
```

> **Gmail 用户注意**：请使用 [应用专用密码](https://support.google.com/accounts/answer/185833)，而非账户密码。

## 🚀 使用 / Usage

### Hook 模式（推荐）

在 `~/.claude/settings.json` 中配置 Hook：

```json
{
  "hooks": {
    "Notification": [
      {
        "type": "command",
        "command": "python3 /path/to/claude-notify.py"
      }
    ],
    "Stop": [
      {
        "type": "command",
        "command": "python3 /path/to/claude-notify.py"
      }
    ]
  }
}
```

当 Claude Code 触发 `Notification` 或 `Stop` 事件时，脚本自动通过 stdin 接收 JSON 数据并发送邮件。

### 包裹模式

```bash
python3 claude-notify.py <your-command> [args...]
```

示例：

```bash
# 执行长时间构建，完成后邮件通知
python3 claude-notify.py npm run build

# 执行部署脚本
python3 claude-notify.py ./deploy.sh production
```

### 直接运行

```bash
python3 claude-notify.py
# 输出用法提示
```

## 📧 邮件示例 / Email Example

```
Subject: [my-project]: ✅ 任务完成!

========================================
📑 你的任务
========================================
重构登录模块，添加 OAuth2 支持

Claude Code 通知

========================================
会话信息
========================================
会话ID: abc123
工作目录: /home/user/project
权限模式: default
事件类型: Notification

========================================
通知内容
========================================
类型: notification
标题: Task Complete
消息: 所有文件已修改，测试通过
```

## 🔧 工作原理 / How It Works

```
┌─────────────────────┐
│   Claude Code Hook   │──stdin JSON──▶  claude-notify.py  ──SMTP──▶  📧
│  (Notification/Stop) │
└─────────────────────┘

┌─────────────────────┐
│   包裹模式           │──exec cmd──▶  等待完成  ──SMTP──▶  📧
│   claude-notify.py   │              (含退出码)
│   <command>          │
└─────────────────────┘
```

1. **Hook 模式**：Claude Code 通过 stdin 传入 JSON，脚本解析后发送邮件
2. **包裹模式**：脚本执行给定命令，等待完成后发送包含退出码的邮件
3. 两种模式都会从 `~/.claude/notify-config.json` 读取 SMTP 配置

## 📁 项目结构 / Project Structure

```
claude-notify/
├── claude-notify.py    # 主脚本
├── .gitignore
└── README.md
```

## 🔐 安全说明 / Security

- SMTP 密码存储在本地 `~/.claude/notify-config.json`，请确保文件权限安全
- 建议使用应用专用密码而非真实密码
- `notify-config.json` 已加入 `.gitignore`，不会被提交到仓库

## 📄 License

MIT
