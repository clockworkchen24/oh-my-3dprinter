$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:UV_LINK_MODE = "copy"

Write-Host "=== 1/4 Initializing submodules ==="
git -C $Root submodule update --init --recursive

Write-Host "=== 2/4 Linking curated skills into .agents/skills & .claude/skills ==="
python -c @"
import os, shutil, subprocess

base = r"$Root"
target_roots = [
    os.path.join(base, ".agents", "skills"),
    os.path.join(base, ".claude", "skills"),
]

# 精选核心 22 个建模 / 修模 / 质检 / 3D 打印 Skills（过滤影视风格与游戏引擎杂项噪音）
el_curated = [
    "blender-core",
    "blender-asset-qa",
    "blender-scene-setup",
    "blender-hardsurface-modeling",
    "blender-sculpting",
    "blender-retopology-uv",
    "blender-geometry-nodes",
    "blender-facial-shapekeys",
    "blender-hair-grooming",
    "blender-clothing",
    "blender-character-rigging",
    "blender-pbr-materials",
    "blender-texturing",
    "blender-texture-baking",
    "blender-lighting-lookdev",
    "blender-rendering",
    "blender-export-pipelines",
    "blender-pipeline-automation",
    "blender-workflow-recipes",
]

entries = [
    ("gpt-tripo-blender-sop", os.path.join(base, "workflows", "gpt-tripo-blender-sop")),
    ("bambu-studio-ai", os.path.join(base, "skills", "bambu-studio-ai")),
    ("blender-kiln", os.path.join(base, "skills", "blender-kiln", "plugin")),
]

el_dir = os.path.join(base, "skills", "el4cteo-blender-skills", "skills")
for name in el_curated:
    src = os.path.join(el_dir, name)
    if os.path.isdir(src) and os.path.exists(os.path.join(src, "SKILL.md")):
        entries.append((name, src))

for root in target_roots:
    if os.path.exists(root):
        for item in os.listdir(root):
            p = os.path.join(root, item)
            # 安全移除 Windows 目录联接（Junction），绝不递归删除源目录内容
            subprocess.run(["cmd", "/c", "rmdir", p], check=True)
    os.makedirs(root, exist_ok=True)
    for name, src in entries:
        dst = os.path.join(root, name)
        subprocess.run(["cmd", "/c", "mklink", "/J", dst, src], check=True, stdout=subprocess.DEVNULL)

print(f"Linked {len(entries)} curated skills into .agents/skills/ and .claude/skills/")
"@

Write-Host "=== 3/4 Installing Skill & MCP Python environments ==="
Push-Location "$Root\skills\bambu-studio-ai"
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
Pop-Location

Push-Location "$Root\mcp\mcp-for-blender"
uv sync
Pop-Location

Write-Host "=== 4/4 Installing & building bambu-printer-mcp ==="
Push-Location "$Root\mcp\bambu-printer-mcp"
npm install
npm run build
Pop-Location

if (-not (Test-Path "$Root\.env")) {
    Copy-Item "$Root\.env.example" "$Root\.env"
    Write-Host "Created .env from .env.example — fill in your Bambu Lab LAN credentials in .env."
} else {
    Write-Host "Done! Local .env already exists."
}
