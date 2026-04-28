---
name: local-dev-env
description: 本地开发环境记忆技能。告诉 AI 本机装了哪些开发工具、哪些版本、在哪。触发场景：(1) 运行构建/编译命令，(2) 用户问"环境"、"版本"、"装了什么"，(3) 涉及多版本管理工具（sdkman/nvm/pyenv/fvm 等）。
---

# local-dev-env

告诉 AI：本机有什么、在哪、怎么切。

## 环境快照

自动生成的 JSON，保存在本 skill 目录下 `env-profile.json`。

更新快照：
```bash
python3 scripts/scan.py > env-profile.json
```
（在 skill 根目录下执行）

## 手动补充

本 skill 目录下的 `config.json`（与 SKILL.md 同级），scan.py 不会覆盖。

用于补充 scan 无法自动检测的工具，分两类：

**构建工具**（maven、gradle 等）：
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

**服务器/运行时**（tomcat、jetty 等）：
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

也可以补 scan 漏检的语言版本（加到对应语言的列表里，会标记 `"source": "manual"`）。

---

## Java

```bash
# macOS 列出所有 JDK
/usr/libexec/java_home -V

# 查指定版本路径
/usr/libexec/java_home -v 17

# 切换
export JAVA_HOME=$(/usr/libexec/java_home -v 17)   # 通用
sdk use java 17.0.18-ms                              # sdkman
jenv local 17.0                                      # jenv（项目级）
```

## Node.js

```bash
source ~/.nvm/nvm.sh
nvm list                  # 已装版本
nvm use 22                # 切换

# 或 fnm
fnm list && fnm use 22
```

## Python

```bash
pyenv versions            # 已装版本
pyenv local 3.11.9        # 切换
conda activate myenv      # conda
```

## Flutter（FVM）

```bash
fvm list                  # 已装版本
fvm use 3.32.1            # 项目级切换
fvm use 3.29.2 --global   # 全局默认
fvm flutter run           # 通过 fvm 运行
```

## Go

```bash
goenv versions && goenv local 1.22.3   # goenv
# 或
export GOROOT=/usr/local/go && go version
```

## Rust

```bash
rustup show               # 当前工具链
rustup default stable     # 切换
```

---

## AI 行为规则

- 执行构建/运行命令前**读 env-profile.json**，确认本机有什么
- 版本不匹配时**告知用户并给出切换命令**
- **用版本管理工具切换**（sdkman/nvm/fvm/pyenv），不手动改 PATH
- macOS 上 Java **用 `/usr/libexec/java_home`**，不猜路径
- Flutter **用 `fvm flutter`**，不直接 `flutter`
- 不确定就先查：`java -version`、`node --version` 等
- `customTools` 的 `switchCmd` 中 `<version>` 替换为实际版本后执行