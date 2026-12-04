# oh-my-3dprinter（拓竹打印机 + Blender AI 建模工作区）

本仓库已集成拓竹（Bambu Lab）3D 打印与 Blender 建模相关的全部高星 MCP 与 Agent Skills，并已完成本地依赖安装与构建。

## 目录结构

- `.agents/skills/`：已通过目录联接暴露的 **125 个 Agent Skills**（Codex / Claude Code / Cursor 打开本仓库即可自动识别）
- `.mcp.json`：统一 MCP 服务配置文件（可直接被 Claude Code / Cursor / 兼容客户端加载，也可复制到 Codex `config.toml`）
- `skills/`：4 个 Skill 源仓库
  - `skills/bambu-studio-ai`（`heyixuan2/bambu-studio-ai`，已建 `.venv` 并安装依赖）
  - `skills/arjun988-blender-skills`（`arjun988/blender-skills`，95 个 Blender 专项 Skills）
  - `skills/el4cteo-blender-skills`（`EL4CTEO/blender-skills`，28 个 Blender 5.3 Skills）
  - `skills/blender-kiln`（`elithril/blender-kiln`，Blender 3D 打印建模插件与 Skill）
- `mcp/`：3 个 MCP 服务源仓库（均已安装依赖/构建完成）
  - `mcp/mcp-for-blender`（`ahujasid/mcp-for-blender`，已建 `.venv`）
  - `mcp/bambu-printer-mcp`（`DMontgomery40/bambu-printer-mcp`，已完成 `npm install && npm run build`）
  - `mcp/Kiln`（`codeofaxel/Kiln`，已在 `mcp/Kiln/kiln/.venv` 安装 `kiln3d`）

## 首次使用前只需完成以下 3 步

1. **Blender 插件（用于 `mcp-for-blender`）**
   - 在 Blender 中打开 `Edit -> Preferences -> Add-ons -> Install...`，选择 `mcp/mcp-for-blender/addon.py` 并勾选启用，在右侧 N 面板启动监听。
   - 如需 CLI 自动安装：`mcp\mcp-for-blender\.venv\Scripts\mcp-for-blender.exe` 对应的 `uvx mcp-for-blender install-addon`。

2. **填写拓竹打印机局域网信息（用于 `bambu-printer-mcp`）**
   - 在打印机屏幕上开启 **局域网仅限模式（LAN Only Mode）**，记下 IP、序列号（SN）和访问码（Access Code）。
   - 修改 `.mcp.json` 中 `bambu-printer.env` 的 `PRINTER_HOST`、`BAMBU_SERIAL`、`BAMBU_TOKEN`、`BAMBU_MODEL`（如 `p1s`、`a1`、`x1c`、`h2d`），或复制 `mcp/bambu-printer-mcp/.env.example` 为 `.env` 填写。

3. **初始化 Kiln（可选，用于全流程版本控制与打印）**
   - 接受协议：`mcp\Kiln\kiln\.venv\Scripts\kiln3d.exe accept-terms`
   - 绑定拓竹打印机：
     ```powershell
     mcp\Kiln\kiln\.venv\Scripts\kiln3d.exe auth --name bambu --host 192.168.1.100 --type bambu --access-code YOUR_LAN_CODE --serial YOUR_SERIAL --printer-model P1S
     ```
