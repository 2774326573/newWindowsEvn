# Help functions follow the system UI language: Chinese for zh*, English otherwise.
function devhelp {
    if ((Get-UICulture).Name -match '^zh') {
        $lines = @(
            'PowerShell 7 + Neovim 工作流'
            '  Esc/i/h/j/k/l/w/b   Vi 风格命令编辑（PSReadLine）'
            '  Ctrl+R / Ctrl+T     搜历史 / 选路径（PSFzf）'
            '  v [file]            打开 Neovim'
            '  ff                  fzf 选文件并用 Neovim 打开'
            '  ftext [text]        搜文件内容并跳到匹配行'
            '  Esc :               空行输入 vf 搜文件 / grep / help'
            '  y                   Yazi 文件管理（退出时同步目录）'
            '  z <keyword>         跳到去过的目录'
            '  ll / catp           目录列表 / 语法高亮预览'
            '  gs / gd / gl        Git 状态 / 差异 / 简短日志'
            '  lg / croot          Lazygit / 跳到 Git 仓库根目录'
            '  build               自动检测 xmake 或已配置的 CMake'
            '  cmconfig / cmtest   配置 CMake / 跑 CTest'
            '  devhelp             显示这份快捷键速查'
            '  ghhelp [nvim|pdf]   GitHub 使用手册（Glow 渲染 / nvim / 打开导出版）'
        )
    } else {
        $lines = @(
            'PowerShell 7 + Neovim workflow'
            '  Esc/i/h/j/k/l/w/b   Vi-style command editing (PSReadLine)'
            '  Ctrl+R / Ctrl+T     Search history / select a path (PSFzf)'
            '  v [file]            Open Neovim'
            '  ff                  Pick a file with fzf and edit in Neovim'
            '  ftext [text]        Search file contents and jump to the matching line'
            '  Esc :               On an empty line, insert vf for files / grep / help'
            '  y                   Yazi with directory sync on exit'
            '  z <keyword>         Jump to a previously visited directory'
            '  ll / catp           Directory list / syntax-highlighted preview'
            '  gs / gd / gl        Git status / diff / short log'
            '  lg / croot          Lazygit / go to Git repository root'
            '  build               Auto-detect xmake or configured CMake'
            '  cmconfig / cmtest   Configure CMake / run CTest'
            '  devhelp             Show these shortcuts'
            '  ghhelp [nvim|pdf]   GitHub manual (Glow render / nvim / open export)'
        )
    }
    $lines | ForEach-Object { Write-Host $_ }
}

function ghmanual_path {
    if ($env:NEWWINDOWSEVN_DOCS -and (Test-Path -LiteralPath (Join-Path $env:NEWWINDOWSEVN_DOCS 'GITHUB_MANUAL.md'))) {
        return (Join-Path $env:NEWWINDOWSEVN_DOCS 'GITHUB_MANUAL.md')
    }
    $root = & git rev-parse --show-toplevel 2>$null
    if ($LASTEXITCODE -eq 0 -and $root) {
        $candidate = Join-Path ($root | Select-Object -First 1) 'docs/GITHUB_MANUAL.md'
        if (Test-Path -LiteralPath $candidate) { return $candidate }
    }
    foreach ($dir in @((Join-Path $HOME '.config/powershell7-dev-kit/docs'), (Join-Path $HOME '.config/yazi/docs'))) {
        $candidate = Join-Path $dir 'GITHUB_MANUAL.md'
        if (Test-Path -LiteralPath $candidate) { return $candidate }
    }
    return $null
}

# ghhelp            read the manual with Glow (markdown), falling back to Neovim
# ghhelp nvim       open it in Neovim; ghhelp pdf/docx/html  open the exported copy
function ghhelp {
    param([string]$Mode)
    $zh = (Get-UICulture).Name -match '^zh'
    $manual = ghmanual_path
    if (-not $manual) {
        if ($zh) {
            Write-Warning '未找到 GITHUB_MANUAL.md（未部署且不在仓库内）。在线版: https://docs.github.com'
        } else {
            Write-Warning 'GITHUB_MANUAL.md not found (not deployed and not inside the repo). Online: https://docs.github.com'
        }
        return
    }
    switch ($Mode) {
        { $_ -in 'nvim', 'vi', 'edit' } { & nvim $manual; return }
        { $_ -in 'pdf', 'docx', 'html' } {
            $export = Join-Path (Split-Path -Parent $manual) ('export/GITHUB_MANUAL.' + $Mode)
            if (Test-Path -LiteralPath $export) {
                Start-Process $export
            } elseif ($zh) {
                Write-Warning ('尚未生成 ' + $Mode + ' 版本：在仓库内运行 scripts/Build-Manuals.ps1')
            } else {
                Write-Warning ($Mode + ' export not generated yet: run scripts/Build-Manuals.ps1 in the repo')
            }
            return
        }
    }
    if (Get-Command glow -ErrorAction SilentlyContinue) {
        # Glow streams UTF-8; align the console so Chinese renders on GBK code pages too.
        $previousEncoding = [Console]::OutputEncoding
        try {
            [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
            if (-not [Console]::IsOutputRedirected -and ($env:PAGER -or (Get-Command less -CommandType Application -ErrorAction SilentlyContinue))) {
                & glow -p $manual 2>$null
                if ($LASTEXITCODE -eq 0) { return }
            }
            & glow $manual
        } finally {
            [Console]::OutputEncoding = $previousEncoding
        }
    } elseif (Get-Command nvim -ErrorAction SilentlyContinue) {
        & nvim $manual
    } else {
        Get-Content -LiteralPath $manual
    }
}
