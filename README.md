# 围棋打谱本 · AI师父指导版

一个基于 PyQt6 的本地围棋程序，每次落子后自动调用 AI 给出下一步建议，适合围棋初学者边下边学。

![界面截图](fig/weiqi.png)

---

## 功能

- 标准 19 路棋盘，支持落子、提子、禁入点判断
- 每次落子后 AI 自动分析局面，给出落点建议和理由
- AI 在后台线程运行，不阻塞界面
- 支持悔棋、停一手（Pass）、重新开始
- 支持一键开关 AI，节省 API 用量
- 可通过 `学习内容.txt` 告诉 AI 你的学习阶段和薄弱点，获得个性化建议

---

## 环境要求

- Python 3.9+
- PyQt6
- openai（兼容大多数国内外 API 服务商）

安装依赖：

```bash
pip install PyQt6 openai
```

---

## 快速开始

### 1. 克隆仓库

```bash
git clone https://github.com/你的用户名/围棋.git
cd 围棋
```

### 2. 配置 API

打开 `config.py`，填入你的 API Key、接口地址和模型名称：

```python
API_KEY = "sk-xxxxxxxxxxxxxxxx"   # 你的 API Key

BASE_URL = "https://api.deepseek.com"  # 替换为你的服务商地址

MODEL = "deepseek-chat"               # 替换为你的模型名称
```

**常见服务商配置参考：**

| 服务商 | BASE_URL | MODEL |
|---|---|---|
| OpenAI | `https://api.openai.com/v1` | `gpt-4o` |
| DeepSeek | `https://api.deepseek.com` | `deepseek-chat` |
| 通义千问 | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-plus` |
| Kimi | `https://api.moonshot.cn/v1` | `moonshot-v1-8k` |

### 3. （可选）填写学习档案

编辑 `学习内容.txt`，填写你当前的学习阶段和薄弱点，AI 会据此调整建议的侧重方向。文件不存在或留空时程序照常运行，AI 以通用模式工作。

```
## 我的围棋学习档案

学习阶段：初学者

已学内容：
- 围棋基本规则（气、提子、禁入点）

薄弱点：
- 布局不知道从哪里开始下

目标：
- 学会基本布局思路
```

### 4. 启动程序

```bash
python main.py
```

---

## 使用说明

| 操作 | 方式 |
|---|---|
| 落子 | 鼠标点击棋盘交叉点 |
| 悔棋 | 点击「悔棋」按钮 |
| 停一手 | 点击「停一手 (Pass)」按钮 |
| 开关 AI | 点击右侧「已开启 / 已关闭」切换按钮 |
| 重新开始 | 点击「重新开始」按钮 |

落子后 AI 开始在后台分析，状态栏会显示「师父思考中…」，建议就绪后自动更新到右侧文本框。

---

## 文件结构

```
围棋/
├── main.py          # 主程序，棋盘绘制与界面逻辑
├── ai_tutor.py      # AI师父模块，负责局面描述和 API 调用
├── config.py        # API 配置（修改这里切换服务商）
├── 学习内容.txt      # 个人学习档案（可选）
└── fig/
    └── weiqi.png    # 界面截图
```

---

## 注意事项

- `config.py` 中包含你的 API Key，**上传前请确保已加入 `.gitignore`** 或将 Key 替换为占位符，避免泄露
- 每次落子都会调用一次 API，注意 Token 用量
- AI 建议仅供参考，落点合法性由程序校验，若 AI 给出已被占据的位置会自动附加警告提示
