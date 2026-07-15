# HelloAgents v9 - Codex 宿主适配安装脚本（PowerShell 入口）
# 说明：此脚本只是调用同目录的 Python 安装器，便于你一条命令完成安装。

param(
  [string]$CodexHome = "",
  [Alias("RoleModel")]
  [string]$SubAgentModel = "gpt-5.3-codex",
  [Alias("RoleReasoningEffort")]
  [string]$SubAgentReasoningEffort = "",
  [string[]]$RoleModel = @(),
  [string[]]$RoleReasoningEffort = @(),
  [switch]$NoMultiAgent,
  [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = Join-Path $scriptDir "install_helloagents_v9.py"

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
if ($RoleModel -and $RoleModel.Count -gt 0) {
  foreach ($item in $RoleModel) {
    if ($item -and $item.Trim().Length -gt 0) {
      $argsList += @("--role-model", $item)
    }
  }
}
if ($RoleReasoningEffort -and $RoleReasoningEffort.Count -gt 0) {
  foreach ($item in $RoleReasoningEffort) {
    if ($item -and $item.Trim().Length -gt 0) {
      $argsList += @("--role-reasoning-effort", $item)
    }
  }
}
if ($NoMultiAgent) {
  $argsList += "--no-multi-agent"
}
if ($DryRun) {
  $argsList += "--dry-run"
}

$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
python -X utf8 -B $py @argsList
