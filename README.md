# local-dev-env

> 让 AI 记住你的本地开发环境 — 装了什么、哪个版本、在哪、怎么切。

适用于任何 AI 编码工具（Claude Code、OpenCode、Cursor、OpenClaw 等），安装后 AI 自动感知本机开发环境，不再问"你装了 Java 吗"。

## 工作原理

1. **`scripts/scan.py`** 自动探测本机所有语言/工具版本 → 生成 `env-profile.json`
2. **`config.json`** 手动补充 scan 无法检测的工具（Maven、Tomcat 等）
3. AI 读取 `env-profile.json`，知道你有什么、怎么切换版本

## 支持探测

| 语言/工具 | 版本管理器 | 备注 |
|-----------|-----------|------|
| Java (JDK) | sdkman, jenv | macOS 用 `/usr/libexec/java_home` |
| Node.js | nvm, fnm | 含 Homebrew 安装 |
| Python | pyenv, conda | Anaconda/Miniconda/Miniforge 全路径搜索 |
| Flutter | fvm | 通过 `fvm api list` JSON 接口 |
| Go | goenv | 含 Homebrew 安装 |
| Rust | rustup | |
| Maven / Gradle | — | PATH 检测 |
| Git / Docker / Homebrew | — | 通用工具 |

## 快速开始

```bash
# 1. 克隆 / 下载到任意目录
git clone https://github.com/你的用户名/local-dev-env.git

# 2. 生成环境快照
cd local-dev-env
python3 scripts/scan.py > env-profile.json

# 3.（可选）手动补充工具
cp config.example.json config.json
# 编辑 config.json，填入你的 Maven、Tomcat 等

# 4. 重新生成（合并自动+手动）
python3 scripts/scan.py > env-profile.json
```

## 在 AI 工具中使用

### Claude Code / OpenCode

将本项目放到 AI 能访问的目录，在 `CLAUDE.md` 或项目指令中添加：

```markdown
Read local-dev-env/SKILL.md and env-profile.json before running build or version-related commands.
```

### OpenClaw / QClaw

作为 skill 安装，AI 自动读取 SKILL.md。

### 通用方式

只要 AI 能读到 `SKILL.md` + `env-profile.json`，就能工作。

## config.json 说明

`config.json` 不会 被 `scan.py` 覆盖，用于补充自动扫描遗漏的内容。

**构建工具示例：**
```json
{
  "customTools": {
    "maven": {
      "category": "build",
      "versions": [
        { "version": "3.9.6", "path": "/opt/apache-maven-3.9.6" }
      ],
      "switchCmd": "export PATH=/opt/apache-maven-<version>/bin:$PATH"
    }
  }
}
```

**服务器/运行时示例：**
```json
{
  "customTools": {
    "tomcat": {
      "category": "server",
      "versions": [
        { "version": "9.0.109", "path": "/opt/apache-tomcat-9.0.109" }
      ],
      "startCmd": "$CATALINA_HOME/bin/startup.sh",
      "stopCmd": "$CATALINA_HOME/bin/shutdown.sh"
    }
  }
}
```

## 文件结构

```
local-dev-env/
├── SKILL.md              # AI 行为指令（核心）
├── config.example.json   # 手动配置模板
├── config.json           # 你的手动配置（不提交）
├── env-profile.json      # 环境快照（自动生成，不提交）
├── scripts/
│   └── scan.py           # 探测脚本
├── LICENSE
└── .gitignore
```

## License

MIT
