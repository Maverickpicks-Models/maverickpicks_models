# MaverickPicks NHL - tonight's goalies (Tue Dec 8, 2026), from goaliepost 5:24 PM ET.
# "!" = confirmed (green check). No "!" = projected / likely (yellow arrow or P).
# Save this file in the repo's scripts folder and run it from PowerShell:
#   .\scripts\update_goalies_2026-12-08.ps1           # print the card only (dry run)
#   .\scripts\update_goalies_2026-12-08.ps1 -Save     # save recommendations + render graphics
param([switch]$Save, [double]$Spent = 0)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
. "$PSScriptRoot\find_python.ps1"
$py = Get-MpmPython
$env:PYTHONPATH = "$repo\src"

$goalies = @(
    "VGK=Hill!",       "MTL=Fowler!",      # 7:00  VGK @ MTL
    "ANA=Dostal",      "OTT=Ullmark!",     # 7:00  ANA @ OTT   (Dostal likely, not confirmed)
    "BOS=Swayman!",    "FLA=Markstrom!",   # 7:00  BOS @ FLA
    "NYR=Garand!",     "CAR=Kochetkov!",   # 7:00  NYR @ CAR   (NYR on 2nd night of back-to-back)
    "PHI=Woll!",       "WPG=Daws!",        # 7:00  PHI @ WPG
    "CHI=Knight!",     "PIT=Murashov!",    # 7:30  CHI @ PIT
    "COL=Wedgewood!",  "STL=Hofer!",       # 8:00  COL @ STL   (COL on 2nd night of back-to-back)
    "NSH=Saros!",      "CGY=Cooley!",      # 8:00  NSH @ CGY
    "EDM=Levi!",       "MIN=Wallstedt!",   # 8:00  EDM @ MIN
    "SEA=Kokko!",      "SJS=Askarov!"      # 10:00 SEA @ SJS
)

# Back-to-backs are also found automatically from yesterday's games; listed here to be safe.
$b2b = "NYR,COL"

$argsList = @("-m", "mpm.nhl_slate", "--b2b", $b2b, "--spent", $Spent)
foreach ($g in $goalies) { $argsList += @("--goalie", $g) }
if (-not $Save) { $argsList += "--dry-run" }

Write-Host "Python: $py"
Write-Host ("Goalies: " + ($goalies -join "  "))
Write-Host ("Mode: " + ($(if ($Save) { "SAVE + graphics" } else { "dry run (print only)" })))
& $py @argsList
if ($LASTEXITCODE -ne 0) { throw "mpm.nhl_slate failed (exit $LASTEXITCODE)" }
