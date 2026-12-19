# Sourced by Bash/Zsh only; no network or background jobs at startup.
export PATH="$HOME/.local/bin:$PATH"
export EDITOR=nvim
v() { nvim "$@"; }
lg() { lazygit "$@"; }
gs() { git status --short --branch "$@"; }
gd() { git diff "$@"; }
gl() { git log --oneline --decorate -n 12 "$@"; }
catp() { if command -v bat >/dev/null 2>&1; then bat "$@"; else batcat "$@"; fi; }
y() {
    local tmp next result
    tmp="$(mktemp)" || return
    yazi "$@" --cwd-file="$tmp"; result=$?
    next="$(cat "$tmp")"
    rm -f -- "$tmp"
    if [ -n "$next" ] && [ -d "$next" ]; then cd -- "$next" || return; fi
    return "$result"
}
ff() { local chosen; chosen="$(rg --files --hidden -g '!**/.git/**' | fzf)" && [ -n "$chosen" ] && nvim -- "$chosen"; }
if command -v zoxide >/dev/null 2>&1; then
    if [ -n "${ZSH_VERSION:-}" ]; then eval "$(zoxide init zsh)"; else eval "$(zoxide init bash)"; fi
fi
# Help text follows the shell locale: Chinese for zh*, English otherwise.
devkit_zh() { case "${LC_ALL:-${LANG:-}}" in zh*) return 0 ;; *) return 1 ;; esac; }
devhelp() {
    if devkit_zh; then
        cat <<'EOF'
Bash/Zsh + Neovim 工作流
  y                   Yazi 文件管理（悬停预览，O 默认程序 / o 选程序打开）
  v [file]            Neovim 编辑
  ff                  fzf 搜文件并用 Neovim 打开
  z <关键字>           跳到去过的目录（zoxide）
  gs / gd / gl        Git 状态 / 差异 / 简短日志
  catp                语法高亮文本预览
  ghhelp [nvim|pdf]   GitHub 使用手册（Glow 渲染 / nvim / 打开导出版）
  devhelp             显示这份快捷键速查
EOF
    else
        cat <<'EOF'
Bash/Zsh + Neovim workflow
  y                   Yazi file manager (hover to preview, O default app / o pick opener)
  v [file]            Neovim editing
  ff                  fzf file search, open in Neovim
  z <keyword>         Jump to a visited directory (zoxide)
  gs / gd / gl        Git status / diff / short log
  catp                Syntax-highlighted text preview
  ghhelp [nvim|pdf]   GitHub manual (Glow render / nvim / open export)
  devhelp             Show these shortcuts
EOF
    fi
}
# Locate the GitHub manual: env override → git root above → deployed copy.
ghmanual_path() {
    local dir
    if [ -n "${NEWWINDOWSEVN_DOCS:-}" ] && [ -f "${NEWWINDOWSEVN_DOCS%/}/GITHUB_MANUAL.md" ]; then
        printf '%s\n' "${NEWWINDOWSEVN_DOCS%/}/GITHUB_MANUAL.md"
        return 0
    fi
    dir="$(git rev-parse --show-toplevel 2>/dev/null)"
    if [ -n "$dir" ] && [ -f "$dir/docs/GITHUB_MANUAL.md" ]; then
        printf '%s\n' "$dir/docs/GITHUB_MANUAL.md"
        return 0
    fi
    for dir in "$HOME/.config/powershell7-dev-kit/docs" "$HOME/.config/yazi/docs"; do
        if [ -f "$dir/GITHUB_MANUAL.md" ]; then
            printf '%s\n' "$dir/GITHUB_MANUAL.md"
            return 0
        fi
    done
    return 1
}

# ghhelp            read the manual with Glow (markdown), falling back to the pager
# ghhelp nvim       open it in Neovim; ghhelp pdf/docx/html  open the exported copy
ghhelp() {
    local manual opener
    manual="$(ghmanual_path)" || {
        echo '未找到 GITHUB_MANUAL.md（未部署且不在仓库内）。在线版: https://docs.github.com' >&2
        return 1
    }
    case "${1:-}" in
        nvim|vi|edit) nvim -- "$manual"; return ;;
        pdf|docx|html)
            opener="$(ghmanual_export "$(dirname "$manual")/export/GITHUB_MANUAL.$1" "$1")" || return 1
            if command -v xdg-open >/dev/null 2>&1; then
                xdg-open "$opener" >/dev/null 2>&1 &
            elif [ "$(uname)" = "Darwin" ]; then
                open "$opener" >/dev/null 2>&1 &
            else
                explorer.exe "$(cygpath -w "$opener")" >/dev/null 2>&1 || true
            fi
            return ;;
        help|-h) devhelp; return ;;
    esac
    if command -v glow >/dev/null 2>&1; then
        glow -p "$manual"
    elif command -v nvim >/dev/null 2>&1; then
        nvim -- "$manual"
    elif command -v less >/dev/null 2>&1; then
        less "$manual"
    else
        cat "$manual"
    fi
}
# Exported formats live next to the manual (docs/export) or beside it after deploy.
ghmanual_export() {
    local file="$1" kind="$2"
    if [ -f "$file" ]; then
        printf '%s\n' "$file"
        return 0
    fi
    if devkit_zh; then
        echo "尚未生成 $kind 版本：在仓库内运行 scripts/Build-Manuals.ps1" >&2
    else
        echo "$kind export not generated yet: run scripts/Build-Manuals.ps1 in the repo" >&2
    fi
    return 1
}
