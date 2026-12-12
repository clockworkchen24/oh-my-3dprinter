# oh-my-3dprinter（拓竹打印机 + Blender AI 建模工作区）

本仓库集成了 **拓竹（Bambu Lab）3D 打印** 与 **Blender 5.3 AI 建模** 精简高效工具链，沉淀了 **GPT → Tripo → Blender → 打印** 标准闭环 SOP。

## 目录结构

- `AGENTS.md` / `CLAUDE.md`：**Agent 顶层路由与防翻车规范**（任何 AI 客户端进入本仓库的首读入口）
- `workflows/gpt-tripo-blender-sop/`：自研核心工作流 SOP Skill（涵盖多视图约束、Tripo 生模、网格修复、锁五官减面、UV 亚像素修补与打印适配门禁）
- `.claude/skills/` & `.agents/skills/`：通过目录联接暴露的 **22 个精选高频 Skills**（Claude Code / Codex / Cursor 打开即用，已剔除百余个无关影视/恐怖/复古风格噪音）
- `.mcp.json`：统一 MCP 服务配置（零敏感信息，自动按需读取本地 `.env`）
- `.env.example`：本地凭证配置模板（复制为 `.env` 填写打印机局域网信息与生成 API Key，已被 Git 忽略）
- `mcp/`：2 个核心 MCP 服务源仓库
  - `mcp/mcp-for-blender`（`ahujasid/mcp-for-blender`，实时操控 Blender 5.3 + Tripo 生成）
  - `mcp/bambu-printer-mcp`（`DMontgomery40/bambu-printer-mcp`，拓竹局域网控机、本地切片、STL 处理与无头 CAD）
- `skills/`：上游 Skill 子模块库
  - `skills/bambu-studio-ai`（MakerWorld/Printables 搜模、AI 生模脚本、可打印性检查、Bambu Studio 联动）
  - `skills/el4cteo-blender-skills`（Blender 5.3 核心建模、雕刻、拓扑、UV、烘焙与 QA 技能库）
  - `skills/blender-kiln`（Blender 资产生产与审阅方法论 Skill）
  - `skills/arjun988-blender-skills`（扩展美术风格备查库，按需查阅，不默认常驻）
- `projects/`：手办/有机模型项目归档（二进制大文件 `.blend/.glb/.stl/.3mf` 已由 `.gitignore` 隔离，仅保留文档与对比图）
- `designs/`：参数化结构件设计脚本与文档

## 首次使用 / 环境同步

1. **一键初始化环境与挂载 Skills**（如已装好依赖，只需重跑链接步骤或直接运行）：
   ```powershell
   .\setup.ps1
   ```

2. **启用 Blender 插件（用于 `mcp-for-blender`）**
   - 在 Blender 中打开 `Edit -> Preferences -> Add-ons -> Install...`，选择 `mcp/mcp-for-blender/addon.py` 并勾选启用，在右侧 `N` 面板启动监听；
   - 或执行：`mcp\mcp-for-blender\.venv\Scripts\mcp-for-blender.exe install-addon`。

3. **填写本地 `.env` 凭证（不入 Git）**
   - 复制 `.env.example` 为 `.env`（运行 `setup.ps1` 会自动生成）；
   - 在拓竹打印机屏幕上开启 **局域网仅限模式（LAN Only Mode）**，将 `PRINTER_HOST`、`BAMBU_SERIAL`、`BAMBU_TOKEN`、`BAMBU_MODEL`（如 `p1s`、`a1`、`x1c`、`h2d`）填入 `.env`。
