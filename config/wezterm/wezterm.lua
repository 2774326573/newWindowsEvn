-- WezTerm 美化配置（无边框 + Tokyo Night + 对齐 LazyVim/Neovim 操作习惯）
-- 部署目标：~/.wezterm.lua
local wezterm = require("wezterm")
local act = wezterm.action
local config = wezterm.config_builder and wezterm.config_builder() or {}

-- ==================== 1. Shell 与渲染基础 ====================
if wezterm.target_triple:find("windows") then
  config.default_prog = { "pwsh.exe", "-NoLogo" }
end

config.enable_kitty_graphics = true -- 支持 Neovim snacks.image / Yazi 图片预览
config.term = "xterm-256color"
config.front_end = "WebGpu"
config.max_fps = 120
config.animation_fps = 60
config.scrollback_lines = 10000
config.audible_bell = "Disabled"
config.check_for_updates = false

-- ==================== 2. 主题与字体（对齐 nvim tokyonight-night） ====================
config.color_scheme = "Tokyo Night"

config.font = wezterm.font_with_fallback({
  { family = "FiraCode Nerd Font", weight = "Regular" },
  "MesloLGS Nerd Font",
  "Cascadia Mono",
  "Microsoft YaHei UI",
})
config.font_size = 12.0
config.line_height = 1.15
-- 启用 FiraCode 连字
config.harfbuzz_features = { "calt=1", "clig=1", "liga=1" }

-- ==================== 3. 无边框与背景图 ====================
config.window_decorations = "RESIZE" -- 完全无边框/无标题栏，保留边缘拖拽缩放

-- 动态定位背景图（优先 ~/.config/wezterm/background.jpg）
local bg_image = wezterm.home_dir .. "/.config/wezterm/background.jpg"
local bg_file = io.open(bg_image, "r")
if bg_file then
  bg_file:close()
  config.window_background_opacity = 1.0
  config.background = {
    {
      source = { File = bg_image },
      width = "Cover",
      height = "Cover",
      horizontal_align = "Center",
      vertical_align = "Middle",
      hsb = { brightness = 0.28, saturation = 1.05, hue = 1.0 },
    },
    {
      source = { Color = "#16161e" },
      width = "100%",
      height = "100%",
      opacity = 0.58,
    },
  }
else
  config.window_background_opacity = 0.92
  config.win32_system_backdrop = "Acrylic" -- 无背景图时回退到毛玻璃
end

-- OneWu 动态背景。透明动画层与原图等比例居中，缺少动画时沿用静态原图。
local motion_path = wezterm.home_dir .. "/.config/wezterm/onewu-motion.png"
local motion_file = io.open(motion_path, "rb")
local still_background
if motion_file then
  motion_file:close()
  if config.background and config.background[2] then
    local base, shade = config.background[1], config.background[2]
    still_background = { base, shade }
    config.background = {
      base,
      {
        source = { File = motion_path },
        width = "Cover", height = "Cover",
        horizontal_align = "Center", vertical_align = "Middle",
        hsb = { brightness = 0.48, saturation = 1.05, hue = 1.0 },
        opacity = 0.92,
      },
      shade,
    }
  end
end

local toggle_onewu = wezterm.action_callback(function(win, pane)
  if not still_background then return end
  local overrides = win:get_config_overrides() or {}
  if overrides.background then
    overrides.background = nil
  else
    overrides.background = still_background
  end
  win:set_config_overrides(overrides)
end)

config.window_padding = {
  left = 10,
  right = 10,
  top = 8,
  bottom = 6,
}

-- 启动时自适应当前屏幕并居中，四周预留边距（单位：像素，可按需调 50~100）
local SCREEN_MARGIN = 60
wezterm.on("gui-startup", function(cmd)
  local _, _, window = wezterm.mux.spawn_window(cmd or {})
  pcall(function()
    local gui_win = window:gui_window()
    local screen = wezterm.gui.screens().active
    if not (gui_win and screen and screen.width and screen.height) then
      return
    end
    local width = math.max(800, screen.width - SCREEN_MARGIN * 2)
    local height = math.max(500, screen.height - SCREEN_MARGIN * 2)
    local x = (screen.x or 0) + SCREEN_MARGIN
    local y = (screen.y or 0) + SCREEN_MARGIN
    gui_win:set_position(x, y)
    gui_win:set_inner_size(width, height)
  end)
end)

config.inactive_pane_hsb = {
  saturation = 0.85,
  brightness = 0.72,
}

-- 光标：对齐终端常用样式
config.default_cursor_style = "BlinkingBar"
config.cursor_blink_rate = 550

-- ==================== 4. 极简标签栏与状态栏 ====================
config.use_fancy_tab_bar = false
config.tab_bar_at_bottom = true
config.hide_tab_bar_if_only_one_tab = false -- 常驻显示标签栏与 + 新建标签按钮
config.show_new_tab_button_in_tab_bar = true
config.tab_max_width = 28

config.colors = {
  tab_bar = {
    background = "#16161e",
    active_tab = {
      bg_color = "#7aa2f7",
      fg_color = "#16161e",
      intensity = "Bold",
    },
    inactive_tab = {
      bg_color = "#1f2335",
      fg_color = "#a9b1d6",
    },
    inactive_tab_hover = {
      bg_color = "#292e42",
      fg_color = "#c0caf5",
    },
    new_tab = {
      bg_color = "#16161e",
      fg_color = "#7aa2f7",
    },
    new_tab_hover = {
      bg_color = "#292e42",
      fg_color = "#c0caf5",
    },
  },
}

-- 快捷键中文速查弹窗（仿照 Neovim :LeaderKeys / <leader>kk，支持 Nerd Font 图标与模糊搜索，回车可执行）
local function build_help_choices()
  return {
    { id = "split_h", label = "  分屏  │ Alt+\\ / Alt+| / Alt+v / LEADER+v    左右分屏（垂直分割）" },
    { id = "split_v", label = "  分屏  │ Alt+- / Alt+s / LEADER+- / LEADER+s 上下分屏（水平分割）" },
    { id = "nav_l", label = "󰁍  窗格  │ Alt+h / Ctrl+h*                     切换到左侧窗格" },
    { id = "nav_d", label = "󰁅  窗格  │ Alt+j / Ctrl+j*                     切换到下方窗格" },
    { id = "nav_u", label = "󰁝  窗格  │ Alt+k / Ctrl+k*                     切换到上方窗格" },
    { id = "nav_r", label = "󰁔  窗格  │ Alt+l / Ctrl+l*                     切换到右侧窗格" },
    { id = "resize", label = "󰩨  窗格  │ Alt+Shift+h/j/k/l                   调整当前窗格大小" },
    { id = "zoom", label = "󰊓  窗格  │ Alt+z / LEADER+z                    最大化 / 还原当前窗格" },
    { id = "close_pane", label = "󰅖  窗格  │ Alt+d / Alt+x / LEADER+d            关闭当前窗格" },
    { id = "new_tab", label = "󰓩  标签  │ Alt+c / Alt+t / Ctrl+Shift+T        新建标签页（也可点底部 +）" },
    { id = "close_tab", label = "󰅚  标签  │ Alt+q / Ctrl+Shift+W                关闭当前标签页" },
    { id = "next_tab", label = "󰒭  标签  │ Alt+n / Ctrl+Tab                    下一个标签页" },
    { id = "prev_tab", label = "󰒮  标签  │ Alt+p / Ctrl+Shift+Tab              上一个标签页" },
    { id = "tab_num", label = "󰎤  标签  │ Alt+1..9 / LEADER+1..9              跳转到第 1~9 个标签页" },
    { id = "copy_mode", label = "󰆏  复制  │ Alt+[ / Ctrl+Shift+X                进入 Vim 复制模式 (v 选 y 复制)" },
    { id = "copy", label = "󰅌  复制  │ Ctrl+Shift+C / Ctrl+Shift+V         复制 / 粘贴剪贴板" },
    { id = "fullscreen", label = "󰊓  窗口  │ Alt+Enter                           切换全屏" },
    { id = "drag", label = "󰆾  窗口  │ Alt+鼠标左键拖动                    移动无边框窗口" },
    { id = "onewu", label = "󰸉  背景  │ Alt+b / LEADER+b                    切换 OneWu 动态 / 静态背景" },
    { id = "reload", label = "󰑓  配置  │ Alt+r / LEADER+r                    重载 WezTerm 配置" },
    { id = "palette", label = "󰘳  命令  │ Ctrl+Shift+P                        打开 WezTerm 命令面板" },
    -- newWindowsEvn (PowerShell DevKit) 常用命令（回车直接发送到当前终端执行）
    { id = "cmd_y", label = "󰉋  文件  │ Alt+y / LEADER+y       (y)          Yazi 文件管理（退出同步目录）" },
    { id = "cmd_ff", label = "󰈞  搜索  │ Alt+f / LEADER+f       (ff)         fzf 选文件并用 Neovim 打开" },
    { id = "cmd_ftext", label = "󰱽  搜索  │ (ftext)                             搜文件内容并跳到匹配行" },
    { id = "cmd_lg", label = "󰊢  Git   │ Alt+g / LEADER+g       (lg)         打开 Lazygit" },
    { id = "cmd_gs", label = "󰊢  Git   │ (gs)                                Git 状态（--short --branch）" },
    { id = "cmd_gd", label = "󰊢  Git   │ (gd)                                Git 差异" },
    { id = "cmd_gl", label = "󰊢  Git   │ (gl)                                Git 简短日志" },
    { id = "cmd_croot", label = "󰉋  Git   │ (croot)                             跳到 Git 仓库根目录" },
    { id = "cmd_build", label = "󰒋  构建  │ (build)                             自动检测 xmake / CMake 构建" },
    { id = "cmd_cmconfig", label = "󰒋  构建  │ (cmconfig)                          配置 CMake" },
    { id = "cmd_cmtest", label = "󰒋  构建  │ (cmtest)                            运行 CTest" },
    { id = "cmd_devhelp", label = "󰋖  帮助  │ (devhelp)                           显示 PowerShell DevKit 速查" },
    { id = "cmd_githelp", label = "󰋖  帮助  │ (githelp)                           Git 交互练习 / githelp quick" },
    { id = "cmd_ghhelp", label = "󰋖  帮助  │ (ghhelp)                            GitHub 使用手册（Glow 渲染）" },
  }
end

local function send_cmd(cmd)
  return act.SendString(cmd .. "\r")
end

local help_actions = {
  split_h = act.SplitHorizontal({ domain = "CurrentPaneDomain" }),
  split_v = act.SplitVertical({ domain = "CurrentPaneDomain" }),
  nav_l = act.ActivatePaneDirection("Left"),
  nav_d = act.ActivatePaneDirection("Down"),
  nav_u = act.ActivatePaneDirection("Up"),
  nav_r = act.ActivatePaneDirection("Right"),
  zoom = act.TogglePaneZoomState,
  close_pane = act.CloseCurrentPane({ confirm = true }),
  new_tab = act.SpawnTab("CurrentPaneDomain"),
  close_tab = act.CloseCurrentTab({ confirm = true }),
  next_tab = act.ActivateTabRelative(1),
  prev_tab = act.ActivateTabRelative(-1),
  copy_mode = act.ActivateCopyMode,
  fullscreen = act.ToggleFullScreen,
  onewu = toggle_onewu,
  reload = act.ReloadConfiguration,
  palette = act.ActivateCommandPalette,
  -- newWindowsEvn 命令
  cmd_y = send_cmd("y"),
  cmd_ff = send_cmd("ff"),
  cmd_ftext = send_cmd("ftext"),
  cmd_lg = send_cmd("lg"),
  cmd_gs = send_cmd("gs"),
  cmd_gd = send_cmd("gd"),
  cmd_gl = send_cmd("gl"),
  cmd_croot = send_cmd("croot"),
  cmd_build = send_cmd("build"),
  cmd_cmconfig = send_cmd("cmconfig"),
  cmd_cmtest = send_cmd("cmtest"),
  cmd_devhelp = send_cmd("devhelp"),
  cmd_githelp = send_cmd("githelp"),
  cmd_ghhelp = send_cmd("ghhelp"),
}

local show_help = wezterm.action_callback(function(win, pane)
  win:perform_action(
    act.InputSelector({
      title = "WezTerm 快捷键速查（LEADER = Ctrl+Space，等效 Alt | 回车执行，Esc 关闭）",
      choices = build_help_choices(),
      fuzzy = true,
      fuzzy_description = "搜索快捷键或功能 > ",
      action = wezterm.action_callback(function(inner_win, inner_pane, id, _)
        if id and help_actions[id] then
          inner_win:perform_action(help_actions[id], inner_pane)
        end
      end),
    }),
    pane
  )
end)

-- ==================== 系统资源监控（异步零阻塞，每 4 秒更新） ====================
local sysstat = {
  cpu = nil,
  mem = nil,
  cpu_hist = {},
  mem_hist = {},
  max_points = 16, -- 8 个盲文字符宽，每个字符 2 个点（2x4 点阵真折线）
  last_fetch = 0,
  last_push = 0,
  file = (os.getenv("TEMP") or os.getenv("TMP") or "/tmp") .. "/wezterm_sysstat.txt",
}

-- Unicode Braille (2x4 点阵) 连续折线图，类似 btop 曲线
local BRAILLE_BITS = {
  { 0x01, 0x02, 0x04, 0x40 }, -- 左列：从上到下 row 0..3
  { 0x08, 0x10, 0x20, 0x80 }, -- 右列：从上到下 row 0..3
}

local function pct_to_row(pct)
  -- 0% -> 3 (底), 100% -> 0 (顶)
  local clamped = math.max(0, math.min(100, pct or 0))
  return math.floor((100 - clamped) / 100 * 3 + 0.5)
end

local function to_braille_line(hist)
  local n = #hist
  if n == 0 then
    return ""
  end
  -- 补齐到偶数个点，便于每 2 点合成 1 个盲文字符
  local pts = {}
  if n % 2 == 1 then
    table.insert(pts, hist[1])
  end
  for _, v in ipairs(hist) do
    table.insert(pts, v)
  end

  local out = {}
  for i = 1, #pts, 2 do
    local code = 0x2800
    local r1 = pct_to_row(pts[i])
    local r2 = pct_to_row(pts[i + 1])

    -- 左列打点，并向下一列做垂直连线插值
    code = code | BRAILLE_BITS[1][r1 + 1]
    if i > 1 then
      local prev = pct_to_row(pts[i - 1])
      local lo, hi = math.min(prev, r1), math.max(prev, r1)
      for r = lo, hi do
        code = code | BRAILLE_BITS[1][r + 1]
      end
    end

    -- 右列打点，并与左列做垂直连线插值
    local lo, hi = math.min(r1, r2), math.max(r1, r2)
    for r = lo, hi do
      code = code | BRAILLE_BITS[2][r + 1]
    end
    table.insert(out, utf8.char(code))
  end
  return table.concat(out)
end

local function push_hist(hist, value, max_points)
  table.insert(hist, value)
  while #hist > max_points do
    table.remove(hist, 1)
  end
end

local SYSSTAT_PY = [[
import ctypes, os, tempfile, time
class FILETIME(ctypes.Structure):
    _fields_ = [("lo", ctypes.c_uint32), ("hi", ctypes.c_uint32)]
class MEMSTAT(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_uint32), ("dwMemoryLoad", ctypes.c_uint32),
        ("ullTotalPhys", ctypes.c_uint64), ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64), ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64), ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
    ]
def ft(t): return (t.hi << 32) | t.lo
def times():
    i, k, u = FILETIME(), FILETIME(), FILETIME()
    ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
    return ft(i), ft(k), ft(u)
i1, k1, u1 = times()
time.sleep(0.2)
i2, k2, u2 = times()
total = (k2 - k1) + (u2 - u1)
idle = i2 - i1
cpu = max(0, min(100, round((1.0 - (idle / total)) * 100))) if total > 0 else 0
m = MEMSTAT(); m.dwLength = ctypes.sizeof(MEMSTAT)
ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
mem = m.dwMemoryLoad
out = os.path.join(tempfile.gettempdir(), "wezterm_sysstat.txt")
with open(out, "w", encoding="utf-8") as f:
    f.write(f"{cpu} {mem}")
]]

local function read_sysstat()
  local now = os.time()
  if wezterm.target_triple:find("windows") and (now - sysstat.last_fetch >= 4) then
    sysstat.last_fetch = now
    pcall(function()
      wezterm.background_child_process({ "pythonw.exe", "-c", SYSSTAT_PY })
    end)
  end
  local f = io.open(sysstat.file, "r")
  if f then
    local line = f:read("*l")
    f:close()
    if line then
      local c, m = line:match("(%d+)%s+(%d+)")
      if c and m then
        sysstat.cpu = tonumber(c)
        sysstat.mem = tonumber(m)
        if now - sysstat.last_push >= 4 then
          sysstat.last_push = now
          push_hist(sysstat.cpu_hist, sysstat.cpu, sysstat.max_points)
          push_hist(sysstat.mem_hist, sysstat.mem, sysstat.max_points)
        end
      end
    end
  end
  return sysstat.cpu, sysstat.mem, sysstat.cpu_hist, sysstat.mem_hist
end

local function usage_color(pct)
  if pct >= 85 then
    return "#f7768e" -- 红：高负载
  elseif pct >= 60 then
    return "#e0af68" -- 黄：中负载
  end
  return "#9ece6a" -- 绿：正常
end

-- 状态栏右侧：显示配置与模式状态（NORMAL/LEADER/COPY、ZOOM、CPU/内存、Kitty 协议、目录、时间、帮助提示）
wezterm.on("update-right-status", function(window, pane)
  local key_table = window:active_key_table()
  local is_leader = window:leader_is_active()

  -- 1. 按下 LEADER 时切换成高亮实时提示条（类似 which-key）
  if is_leader then
    window:set_right_status(wezterm.format({
      { Attribute = { Intensity = "Bold" } },
      { Foreground = { Color = "#16161e" } },
      { Background = { Color = "#7aa2f7" } },
      { Text = " LEADER " },
      { Attribute = { Intensity = "Normal" } },
      { Foreground = { Color = "#c0caf5" } },
      { Background = { Color = "#292e42" } },
      { Text = " c/t 新标签 │ -/s 上下 │ v/\\ 左右 │ hjkl 切屏 │ z 放大 │ x/d 关屏 │ [ 复制 │ ? 全部 " },
    }))
    return
  end

  local cells = {}
  local function push(text, fg, bg, bold)
    if bold then
      table.insert(cells, { Attribute = { Intensity = "Bold" } })
    end
    table.insert(cells, { Foreground = { Color = fg } })
    table.insert(cells, { Background = { Color = bg } })
    table.insert(cells, { Text = text })
    if bold then
      table.insert(cells, { Attribute = { Intensity = "Normal" } })
    end
  end

  -- 2. 当前模式指示（COPY MODE / SEARCH / 其他 key_table）
  if key_table then
    local label = key_table:upper():gsub("_", " ")
    local mode_bg = key_table == "copy_mode" and "#e0af68" or "#bb9af7"
    push(" " .. label .. " ", "#16161e", mode_bg, true)
    push(" ", "#c0caf5", "#16161e", false)
  end

  -- 3. 当前窗格是否处于放大 (ZOOM) 状态
  local tab = pane:tab()
  if tab then
    for _, info in ipairs(tab:panes_with_info()) do
      if info.is_active and info.is_zoomed then
        push(" 󰊓 ZOOM ", "#16161e", "#9ece6a", true)
        push(" ", "#c0caf5", "#16161e", false)
        break
      end
    end
  end

  -- 4. CPU / 内存使用率折线图 + 百分比（Braille 2x4 点阵连线，每 4 秒异步采样）
  local cpu, mem, cpu_hist, mem_hist = read_sysstat()
  if cpu and mem then
    local cpu_graph = to_braille_line(cpu_hist)
    local mem_graph = to_braille_line(mem_hist)
    push(string.format("  %s %d%% ", cpu_graph, cpu), usage_color(cpu), "#1f2335", false)
    push("│", "#3b4261", "#1f2335", false)
    push(string.format("  %s %d%% ", mem_graph, mem), usage_color(mem), "#1f2335", false)
    push(" ", "#c0caf5", "#16161e", false)
  end

  -- 5. 配置状态徽章（Kitty 图形协议 / 背景亮度或透明度）
  local overrides = window:get_config_overrides() or {}
  local kitty_on = overrides.enable_kitty_graphics
  if kitty_on == nil then
    kitty_on = config.enable_kitty_graphics
  end
  local bg_badge
  if config.background and config.background[1] and config.background[1].hsb then
    local bri = math.floor((config.background[1].hsb.brightness or 1.0) * 100 + 0.5)
    bg_badge = string.format("󰹐 %d%%", bri)
  else
    local opacity = overrides.window_background_opacity or config.window_background_opacity or 1.0
    bg_badge = string.format("󰂵 %d%%", math.floor(opacity * 100 + 0.5))
  end
  push(
    string.format(" 󰋩 %s │ %s ", kitty_on and "Kitty" or "Off", bg_badge),
    "#7dcfff",
    "#1f2335",
    false
  )

  -- 5. 当前工作目录
  local cwd_uri = pane:get_current_working_dir()
  if cwd_uri then
    local cwd = cwd_uri.file_path or tostring(cwd_uri)
    cwd = cwd:gsub("[/\\]+$", "")
    local folder = cwd:match("([^/\\]+)$") or cwd
    push("│  " .. folder .. " ", "#a9b1d6", "#16161e", false)
  end

  -- 6. 时间与帮助提示
  push("│ 󰥔 " .. wezterm.strftime("%H:%M") .. " ", "#7aa2f7", "#16161e", false)
  push("│ 󰌌 Alt+? ", "#565f89", "#16161e", false)

  window:set_right_status(wezterm.format(cells))
end)

-- ==================== 5. 键位（对齐 LazyVim / Neovim 习惯） ====================
-- 使用 Ctrl+Space 作为 WezTerm Leader，避免占用终端空格和 Neovim 的 Space Leader
config.leader = { key = "Space", mods = "CTRL", timeout_milliseconds = 1200 }

local function is_nvim(pane)
  local name = pane:get_foreground_process_name() or ""
  return name:lower():find("nvim") ~= nil
end

-- 智能分屏跳转：前台是 nvim 时透传 Ctrl+h/j/k/l 给 nvim 切窗口；否则切换 WezTerm 窗格
local function split_nav(key, direction)
  return {
    key = key,
    mods = "CTRL",
    action = wezterm.action_callback(function(win, pane)
      if is_nvim(pane) then
        win:perform_action({ SendKey = { key = key, mods = "CTRL" } }, pane)
      else
        win:perform_action({ ActivatePaneDirection = direction }, pane)
      end
    end),
  }
end

local leader_bindings = {
  -- 分屏：对齐 LazyVim <leader>- / <leader>|（同时兼容 s / v）
  { key = "-", action = act.SplitVertical({ domain = "CurrentPaneDomain" }) },
  { key = "s", action = act.SplitVertical({ domain = "CurrentPaneDomain" }) },
  { key = "|", shift = true, action = act.SplitHorizontal({ domain = "CurrentPaneDomain" }) },
  { key = "\\", action = act.SplitHorizontal({ domain = "CurrentPaneDomain" }) },
  { key = "v", action = act.SplitHorizontal({ domain = "CurrentPaneDomain" }) },

  -- 窗格操作
  { key = "h", action = act.ActivatePaneDirection("Left") },
  { key = "j", action = act.ActivatePaneDirection("Down") },
  { key = "k", action = act.ActivatePaneDirection("Up") },
  { key = "l", action = act.ActivatePaneDirection("Right") },
  { key = "H", shift = true, action = act.AdjustPaneSize({ "Left", 4 }) },
  { key = "J", shift = true, action = act.AdjustPaneSize({ "Down", 3 }) },
  { key = "K", shift = true, action = act.AdjustPaneSize({ "Up", 3 }) },
  { key = "L", shift = true, action = act.AdjustPaneSize({ "Right", 4 }) },
  { key = "z", action = act.TogglePaneZoomState },
  { key = "d", action = act.CloseCurrentPane({ confirm = true }) },
  { key = "x", action = act.CloseCurrentPane({ confirm = true }) },

  -- 标签页操作
  { key = "c", action = act.SpawnTab("CurrentPaneDomain") },
  { key = "t", action = act.SpawnTab("CurrentPaneDomain") },
  { key = "q", action = act.CloseCurrentTab({ confirm = true }) },
  { key = "n", action = act.ActivateTabRelative(1) },
  { key = "p", action = act.ActivateTabRelative(-1) },

  -- Vim 风格复制模式 & newWindowsEvn 常用直达 & 帮助速查弹窗 & 重载配置
  { key = "[", action = act.ActivateCopyMode },
  { key = "y", action = send_cmd("y") },
  { key = "f", action = send_cmd("ff") },
  { key = "g", action = send_cmd("lg") },
  { key = "?", shift = true, action = show_help },
  { key = "/", action = show_help },
  { key = "b", action = toggle_onewu },
  { key = "r", action = act.ReloadConfiguration },
}

for i = 1, 9 do
  table.insert(leader_bindings, { key = tostring(i), action = act.ActivateTab(i - 1) })
end

config.keys = {
  -- 智能 Ctrl+h/j/k/l 窗格导航（与 LazyVim 一致）
  split_nav("h", "Left"),
  split_nav("j", "Down"),
  split_nav("k", "Up"),
  split_nav("l", "Right"),

  -- 快捷键帮助弹窗（仿照 Neovim :LeaderKeys / <leader>kk）
  { key = "F1", mods = "ALT", action = show_help },
  { key = "?", mods = "CTRL|SHIFT", action = show_help },

  -- 常用标签与系统快捷键
  { key = "T", mods = "CTRL|SHIFT", action = act.SpawnTab("CurrentPaneDomain") },
  { key = "W", mods = "CTRL|SHIFT", action = act.CloseCurrentTab({ confirm = true }) },
  { key = "Tab", mods = "CTRL", action = act.ActivateTabRelative(1) },
  { key = "Tab", mods = "CTRL|SHIFT", action = act.ActivateTabRelative(-1) },
  { key = "X", mods = "CTRL|SHIFT", action = act.ActivateCopyMode },
  { key = "Enter", mods = "ALT", action = act.ToggleFullScreen },
  { key = "C", mods = "CTRL|SHIFT", action = act.CopyTo("Clipboard") },
  { key = "V", mods = "CTRL|SHIFT", action = act.PasteFrom("Clipboard") },
}

-- LEADER (Ctrl+Space) 与 ALT 完全等效
for _, bind in ipairs(leader_bindings) do
  local leader_mods = bind.shift and "LEADER|SHIFT" or "LEADER"
  local alt_mods = bind.shift and "ALT|SHIFT" or "ALT"
  table.insert(config.keys, { key = bind.key, mods = leader_mods, action = bind.action })
  table.insert(config.keys, { key = bind.key, mods = alt_mods, action = bind.action })
end

-- 无标题栏时支持 Alt + 鼠标左键拖动整个窗口
config.mouse_bindings = {
  {
    event = { Drag = { streak = 1, button = "Left" } },
    mods = "ALT",
    action = act.StartWindowDrag,
  },
}

return config
