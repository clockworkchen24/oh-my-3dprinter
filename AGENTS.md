# oh-my-3dprinter Agent 工作流与路由指南

本仓库是 **拓竹（Bambu Lab）3D 打印 + Blender 5.3 AI 建模** 一体化工作区。处理任何建模、修模、找模或打印任务前，先按本文档选择正确的工具链。

---

## 1. 任务选型路由（什么需求走哪条路）

| 任务类型 | 标准路径 | 首选 Skill / MCP |
| :--- | :--- | :--- |
| **手办 / 公仔 / 角色 / 有机摆件** | **GPT（正侧背多视图）→ Tripo（Multiview 生 3D）→ Blender（修网格/微调/切底）→ 切片打印** | `gpt-tripo-blender-sop` + `blender` MCP + `bambu-printer` MCP |
| **尺寸精确的结构件 / 卡扣 / 支架 / 齿轮** | **参数化 CAD 代码建模 → 公差校验 → 切片打印**（严禁用 Tripo 生成机械配合件） | `bambu-printer`（`cad_run` / `fdm_fit` / `fdm_flexures`）或 `designs/` 下 Python CAD 脚本 |
| **现成模型搜索与下载**（MakerWorld / Printables） | 在线搜模 → 下载 `.3mf` / `.stl` → 检查打印参数 | `bambu-studio-ai`（`scripts/search.py`） |
| **已有 AI 网格修复 / 减面 / 形态键 / 材质校色** | 源网格审计 → 焊接去非流形 → 分区锁定减面 → 多机位棚拍验收 | `gpt-tripo-blender-sop` + `blender-core` + `blender-asset-qa` |
| **拓竹打印机控机 / 切片 / 看摄像头 / AMS 耗材** | 读取状态与耗材 → 切片审查 → 用户确认后开打 | `bambu-printer` MCP（或只读预览模式走 `bambu-studio-ai`） |

---

## 2. 防翻车硬规则（必读）

1. **禁止用 Blender Python 硬雕大面积有机造型**：
   - 若模型缺背面参考导致后脑勺/背部畸形，或需要重做发型、五官、衣褶，**必须退回 2D 阶段补齐正/侧/背参考图走 Tripo Multiview**（或单独生成局部部件后布尔融合），严禁用代码数学公式硬捏发片。
2. **源文件不可变原则**：
   - `00_raw/` 或用户提供的原始 `.glb` / `.blend` / 参考图一律只读；每次修改另存新文件并保持原件 SHA-256 不变。
3. **Blender 5.3 脚本安全规范**：
   - 严禁按英文/中文显示名称硬编码查找 Shader 节点（受语言环境影响），统一按 `node.type`（如 `'BSDF_PRINCIPLED'`）查找；
   - 每次几何操作后必须用 `look` 或后台渲染做多角度（正/侧/斜后/背）视觉复核，并用 `blender-asset-qa` 检查开放边与非流形边。
4. **物理打印安全红线**：
   - 发送打印指令前，必须先检查打印机空闲状态、AMS 耗材槽匹配及首层附着面积，**必须经用户明确确认后才能触发打印**；
   - 首层落床情况必须结合摄像头画面核实，不能只看固件层数计数器。

---

## 3. MCP 与精选 Skills 清单

### 已启用 MCP 服务（定义于 `.mcp.json`）
- **`blender`**（`mcp/mcp-for-blender`）：连接本地运行中的 Blender 5.3，支持 `execute_blender_code`、`look`、资产库检索与 `generate_3d`（Tripo 等）。
  > 注：若宿主全局已挂载同名功能的 `blender-mcp`，任选其一调用即可，无需混用。
- **`bambu-printer`**（`mcp/bambu-printer-mcp`）：局域网连接拓竹打印机、STL 摆正/切底/缩放、本地切片、3MF 检查、内置无头 CAD（`cad_run`）与 FDM 设计规范。本地凭证统一放在根目录 `.env`（从 `.env.example` 复制，不入 Git）。

### 已挂载精选 Skills（同步挂载于 `.claude/skills/` 与 `.agents/skills/`，共 22 个）
- **核心工作流与打印**：
  - `gpt-tripo-blender-sop`：GPT → Tripo → Blender → 打印全流程 SOP 与质检门禁
  - `bambu-studio-ai`：MakerWorld/Printables 搜模、AI 生模脚本、可打印性分析、多色转换与 Bambu Studio 联动
  - `blender-kiln`：3D 资产工程化生产、清理、优化与 Kiln Studio 批注审阅
- **Blender 5.3 核心建模与质检（来自 `el4cteo-blender-skills`）**：
  - 入口与质检：`blender-core`、`blender-asset-qa`、`blender-scene-setup`、`blender-pipeline-automation`、`blender-workflow-recipes`
  - 几何与拓扑：`blender-hardsurface-modeling`、`blender-sculpting`、`blender-retopology-uv`、`blender-geometry-nodes`
  - 角色局部：`blender-facial-shapekeys`、`blender-hair-grooming`、`blender-clothing`、`blender-character-rigging`
  - 材质与渲染导出：`blender-pbr-materials`、`blender-texturing`、`blender-texture-baking`、`blender-lighting-lookdev`、`blender-rendering`、`blender-export-pipelines`
  > 如需罕见的影视特效或特定游戏美术风格指南，可按需直接查阅 `skills/arjun988-blender-skills/.claude/skills/`，无需默认常驻。

---

## 4. 目录职责约定

- `workflows/`：本仓库沉淀的自研核心工作流 SOP Skill（Git 跟踪）。
- `projects/<项目名>/`：手办/有机模型实战目录（二进制大文件 `.blend/.glb/.stl/.3mf` 已被 `.gitignore` 隔离，保留 `README.md` / `修复记录.md` 与关键对比图 `.png`）。
- `designs/<设计名>/`：参数化功能件设计源码与工程说明（Python CAD 脚本 + 设计文档）。
- `mcp/` & `skills/`：外部上游子模块仓库，通过 `./setup.ps1` 一键初始化并挂载。
