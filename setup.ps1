$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:UV_LINK_MODE = "copy"

Write-Host "=== 1/4 Initializing submodules ==="
git -C $Root submodule update --init --recursive

Write-Host "=== 2/4 Linking .agents/skills junctions ==="
python -c @"
import os, subprocess
base = r"$Root"
agents_skills = os.path.join(base, ".agents", "skills")
os.makedirs(agents_skills, exist_ok=True)
entries = [
    ("bambu-studio-ai", os.path.join(base, "skills", "bambu-studio-ai")),
    ("blender-kiln", os.path.join(base, "skills", "blender-kiln")),
    ("kiln", os.path.join(base, "mcp", "Kiln")),
]
el_dir = os.path.join(base, "skills", "el4cteo-blender-skills", "skills")
for d in sorted(os.listdir(el_dir)):
    full = os.path.join(el_dir, d)
    if os.path.isdir(full) and os.path.exists(os.path.join(full, "SKILL.md")):
        entries.append((d, full))
ar_dir = os.path.join(base, "skills", "arjun988-blender-skills", ".claude", "skills")
existing = {n for n, _ in entries}
for d in sorted(os.listdir(ar_dir)):
    full = os.path.join(ar_dir, d)
    if os.path.isdir(full) and os.path.exists(os.path.join(full, "SKILL.md")):
        name = ("arjun-" + d) if d in existing else d
        existing.add(name)
        entries.append((name, full))
for name, src in entries:
    dst = os.path.join(agents_skills, name)
    if not os.path.exists(dst):
        subprocess.run(["cmd", "/c", "mklink", "/J", dst, src], check=True, stdout=subprocess.DEVNULL)
print(f"Linked {len(entries)} skills into .agents/skills/")
"@

Write-Host "=== 3/4 Installing Skill & MCP Python environments ==="
Push-Location "$Root\skills\bambu-studio-ai"
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
Pop-Location

Push-Location "$Root\mcp\mcp-for-blender"
uv sync
Pop-Location

Push-Location "$Root\mcp\Kiln\kiln"
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -e .
Pop-Location

Write-Host "=== 4/4 Installing & building bambu-printer-mcp ==="
Push-Location "$Root\mcp\bambu-printer-mcp"
npm install
npm run build
Pop-Location

Write-Host "Done! Edit .mcp.json with your Bambu Lab LAN credentials to get started."
