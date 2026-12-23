<#
Build, test or open the project on Windows.
  powershell -ExecutionPolicy Bypass -File Scripts/ue.ps1 build|test|editor [-Filter Name]
The engine is found through UE_ROOT, then through the Epic Launcher registry key.
#>
param(
    [Parameter(Mandatory)][ValidateSet('build', 'test', 'editor')][string]$Action,
    [string]$Filter = 'PlantsCollectGame'
)
$ErrorActionPreference = 'Stop'

$root = Split-Path $PSScriptRoot -Parent
$project = Join-Path $root 'PlantsCollectGame.uproject'
$version = (Get-Content $project -Raw | ConvertFrom-Json).EngineAssociation

$engine = $env:UE_ROOT
if (-not $engine) {
    $key = "HKLM:\SOFTWARE\EpicGames\Unreal Engine\$version"
    $engine = (Get-ItemProperty $key -ErrorAction SilentlyContinue).InstalledDirectory
}
if (-not $engine -or -not (Test-Path $engine)) {
    Write-Host "Unreal Engine $version not found. Set UE_ROOT to the folder that contains Engine."
    exit 1
}

switch ($Action) {
    'build' {
        & (Join-Path $engine 'Engine/Build/BatchFiles/Build.bat') PlantsCollectGameEditor Win64 Development "-Project=$project" -WaitMutex
        exit $LASTEXITCODE
    }
    'test' {
        $report = Join-Path $root 'Saved/TestReport'
        if (Test-Path $report) { Remove-Item $report -Recurse -Force }
        # A raw argument string: Unreal needs the quotes after "=", which "&" would move.
        $arguments = "`"$project`" -ExecCmds=`"Automation RunTests $Filter;Quit`" -ReportExportPath=`"$report`" -unattended -nullrhi -nosplash -nopause -stdout"
        Start-Process (Join-Path $engine 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe') -ArgumentList $arguments -Wait -NoNewWindow
        $index = Join-Path $report 'index.json'
        if (-not (Test-Path $index)) {
            Write-Host "No test report: the editor failed, or no tests match '$Filter'."
            exit 1
        }
        $result = Get-Content $index -Raw | ConvertFrom-Json
        $passed = $result.succeeded + $result.succeededWithWarnings
        Write-Host "Passed: $passed, failed: $($result.failed)"
        if ($result.failed -gt 0 -or $passed -eq 0) { exit 1 }
        exit 0
    }
    'editor' {
        Start-Process (Join-Path $engine 'Engine/Binaries/Win64/UnrealEditor.exe') -ArgumentList "`"$project`""
    }
}
