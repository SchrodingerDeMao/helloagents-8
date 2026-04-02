# HelloAgents_v8 - Codex 宿主适配安装脚本（PowerShell 入口）
# 说明：此脚本只是调用同目录的 Python 安装器，便于你一条命令完成安装。
# 安装器会同步最新执行任务口径：`write_packet`=正式交接包类型，`execution-packets/*.md`=执行任务真相源，`write-packets.md`=索引说明。

param(
  [string]$CodexHome = "",
  [string]$SubAgentModel = "gpt-5.3-codex",
  [string]$SubAgentReasoningEffort = "",
  [string[]]$RoleReasoningEffort = @(),
  [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = Join-Path $scriptDir "install_helloagents_v8.py"

if (!(Test-Path $py)) {
  Write-Error "未找到安装器：$py"
  exit 2
}

$argsList = @()
if ($CodexHome -and $CodexHome.Trim().Length -gt 0) {
  $argsList += @("--codex-home", $CodexHome)
}
if ($SubAgentModel -and $SubAgentModel.Trim().Length -gt 0) {
  $argsList += @("--sub-agent-model", $SubAgentModel)
}
if ($SubAgentReasoningEffort -and $SubAgentReasoningEffort.Trim().Length -gt 0) {
  $argsList += @("--sub-agent-reasoning-effort", $SubAgentReasoningEffort)
}
if ($RoleReasoningEffort -and $RoleReasoningEffort.Count -gt 0) {
  foreach ($item in $RoleReasoningEffort) {
    if ($item -and $item.Trim().Length -gt 0) {
      $argsList += @("--role-reasoning-effort", $item)
    }
  }
}
if ($DryRun) {
  $argsList += "--dry-run"
}

python -B $py @argsList
