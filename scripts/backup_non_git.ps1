param(
    [string]$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
    [string]$BackupRoot = "C:\dropbox\AddDATA\sub"
)

$ErrorActionPreference = "Stop"
$utf8 = New-Object System.Text.UTF8Encoding $false
[Console]::OutputEncoding = $utf8
$OutputEncoding = $utf8
$env:LC_ALL = "C.UTF-8"

$project = Get-Item -LiteralPath $ProjectRoot
$dest = Join-Path $BackupRoot $project.Name

New-Item -ItemType Directory -Force -Path $dest | Out-Null

$previousErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$gitCheck = & git -C $project.FullName rev-parse --is-inside-work-tree 2>$null
$ErrorActionPreference = $previousErrorActionPreference
$isGitRepo = $LASTEXITCODE -eq 0 -and $gitCheck -eq "true"

if ($isGitRepo) {
    $files = @()
    $files += git -C $project.FullName -c core.quotePath=false ls-files --others --exclude-standard
    $files += git -C $project.FullName -c core.quotePath=false ls-files --others -i --exclude-standard --directory
    $files = $files | Where-Object { $_ } | Sort-Object -Unique

    foreach ($file in $files) {
        $source = Join-Path $project.FullName $file
        if (Test-Path -LiteralPath $source -PathType Leaf) {
            $target = Join-Path $dest $file
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
            Copy-Item -LiteralPath $source -Destination $target -Force
        } elseif (Test-Path -LiteralPath $source -PathType Container) {
            $target = Join-Path $dest $file
            New-Item -ItemType Directory -Force -Path $target | Out-Null
            robocopy $source $target /E /XD ".git" "__pycache__" /R:2 /W:2 /NFL /NDL /NP
            if ($LASTEXITCODE -gt 7) {
                throw "Robocopy failed with exit code $LASTEXITCODE while backing up $source"
            }
        }
    }

    "Backed up $($files.Count) non-git path(s) to $dest"
} else {
    robocopy $project.FullName $dest /E /XD ".git" "__pycache__" /R:2 /W:2 /NFL /NDL /NP
    if ($LASTEXITCODE -le 7) {
        "Project is not a Git repository. Backed up project contents to $dest"
        exit 0
    }

    throw "Robocopy failed with exit code $LASTEXITCODE"
}
