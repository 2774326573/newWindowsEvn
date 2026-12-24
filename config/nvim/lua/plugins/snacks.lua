-- 图片预览双方案配置：
-- 1. 方案 A（WezTerm / Ghostty / Kitty）：启用 snacks.image 仅悬浮预览（inline = false, float = true）
-- 2. 方案 B（Windows Terminal 等不支持 Kitty 协议的终端）：
--    - CursorHold 光标停留在图片链接上时，自动弹出轻量悬浮提示（文件名/是否存在/打开快捷键）
--    - 提供 :OpenImageExternal 与 <leader>mI 用系统默认看图器打开
--    - 已有 <leader>mi（htmlview.open_image）继续保留

local IMAGE_EXTS = {
  png = true,
  jpg = true,
  jpeg = true,
  gif = true,
  bmp = true,
  webp = true,
  svg = true,
  tiff = true,
  tif = true,
  ico = true,
  heic = true,
  avif = true,
}

local function extract_image_ref(line, col)
  if not line or line == "" then
    return nil
  end
  -- col 为 0-indexed，Lua pattern 位置为 1-indexed
  local pos = (col or 0) + 1

  -- 1. Markdown 图片: ![alt](path "optional title") 或 ![alt](<path>)
  local start_idx = 1
  while true do
    local s, e, raw = line:find("!%[.-%]%((.-)%)", start_idx)
    if not s then
      break
    end
    if pos >= s and pos <= e then
      local target = raw:match("^<([^>]+)>") or raw:match('^([^%s"]+)') or raw
      target = vim.trim(target)
      if target ~= "" then
        return target
      end
    end
    start_idx = e + 1
  end

  -- 2. HTML <img src="...">
  start_idx = 1
  while true do
    local s, e, src = line:find('<img[^>]-src%s*=%s*["\']([^"\']+)["\']', start_idx)
    if not s then
      break
    end
    if pos >= s and pos <= e then
      return vim.trim(src)
    end
    start_idx = e + 1
  end

  -- 3. 行内普通路径（兜底，仅当看起来是图片扩展名）
  local cfile = vim.fn.expand("<cfile>")
  if cfile and cfile ~= "" then
    local ext = cfile:match("%.([%a%d]+)%??.*$")
    if ext and IMAGE_EXTS[ext:lower()] then
      return cfile
    end
  end

  return nil
end

local function resolve_image_target(bufnr, ref)
  if not ref or ref == "" then
    return nil, false
  end
  if ref:match("^https?://") or ref:match("^data:") then
    return ref, true
  end
  local clean = ref:gsub("[?#].*$", "")
  clean = clean:gsub("^file:///", ""):gsub("^file://", "")
  local bufname = vim.api.nvim_buf_get_name(bufnr)
  local base_dir = (bufname ~= "" and vim.fs.dirname(bufname)) or vim.fn.getcwd()
  local is_abs = clean:match("^%a:[/\\]") or clean:match("^/")
  local resolved = is_abs and vim.fs.normalize(clean) or vim.fs.normalize(base_dir .. "/" .. clean)
  local exists = vim.fn.filereadable(resolved) == 1
  return resolved, exists
end

local function open_image_external()
  local bufnr = vim.api.nvim_get_current_buf()
  local cursor = vim.api.nvim_win_get_cursor(0)
  local line = vim.api.nvim_get_current_line()
  local ref = extract_image_ref(line, cursor[2])
  if not ref then
    vim.notify("光标下未检测到图片链接（支持 Markdown ![alt](path) 与 HTML <img>）", vim.log.levels.WARN)
    return
  end
  local target, exists = resolve_image_target(bufnr, ref)
  if not target then
    return
  end
  if not exists then
    vim.notify("图片文件不存在：" .. target, vim.log.levels.ERROR)
    return
  end
  if vim.ui and vim.ui.open then
    local ok, err = pcall(vim.ui.open, target)
    if not ok then
      vim.notify("打开图片失败：" .. tostring(err), vim.log.levels.ERROR)
    end
  elseif vim.fn.has("win32") == 1 then
    vim.fn.jobstart({ "cmd.exe", "/c", "start", "", target }, { detach = true })
  else
    vim.notify("当前 Neovim 版本不支持 vim.ui.open", vim.log.levels.ERROR)
  end
end

local function snacks_image_supported()
  local ok, snacks = pcall(require, "snacks")
  if not ok or not snacks.image or not snacks.image.terminal then
    return false
  end
  local env = snacks.image.terminal.env()
  return env and env.supported == true
end

local hover_win = nil
local hover_buf = nil

local function close_hover()
  if hover_win and vim.api.nvim_win_is_valid(hover_win) then
    pcall(vim.api.nvim_win_close, hover_win, true)
  end
  hover_win = nil
  hover_buf = nil
end

local function show_image_hint()
  -- 如果当前终端支持 Kitty 协议（如 WezTerm），交给 snacks.image 原生浮窗处理
  if snacks_image_supported() then
    return
  end
  local bufnr = vim.api.nvim_get_current_buf()
  local cursor = vim.api.nvim_win_get_cursor(0)
  local line = vim.api.nvim_get_current_line()
  local ref = extract_image_ref(line, cursor[2])
  if not ref then
    close_hover()
    return
  end
  local target, exists = resolve_image_target(bufnr, ref)
  if not target then
    return
  end

  local status = ref:match("^https?://") and "网络图片" or (exists and "本地存在" or "文件未找到")
  local lines = {
    " 图片链接 (" .. status .. ")",
    " " .. target,
    " 预览：<leader>mi (htmlview) | <leader>mI (系统看图器)",
    " 提示：Windows Terminal 不支持 Kitty 协议；用 WezTerm 可直接浮窗出图",
  }

  close_hover()
  hover_buf = vim.api.nvim_create_buf(false, true)
  vim.api.nvim_buf_set_lines(hover_buf, 0, -1, false, lines)
  vim.bo[hover_buf].bufhidden = "wipe"
  vim.bo[hover_buf].modifiable = false

  local width = 0
  for _, l in ipairs(lines) do
    width = math.max(width, vim.fn.strdisplaywidth(l))
  end
  hover_win = vim.api.nvim_open_win(hover_buf, false, {
    relative = "cursor",
    row = 1,
    col = 0,
    width = math.min(width + 1, math.max(40, vim.o.columns - 4)),
    height = #lines,
    style = "minimal",
    border = "rounded",
    focusable = false,
    noautocmd = true,
  })
  vim.wo[hover_win].winblend = 5
end

vim.api.nvim_create_user_command("OpenImageExternal", open_image_external, {
  desc = "用系统默认看图器打开光标下的图片链接",
})

vim.keymap.set("n", "<leader>mI", open_image_external, {
  silent = true,
  desc = "系统看图器打开光标下图片",
})

local hint_group = vim.api.nvim_create_augroup("MarkdownImageHoverHint", { clear = true })
vim.api.nvim_create_autocmd("CursorHold", {
  group = hint_group,
  pattern = { "*.md", "*.markdown", "*.html", "*.htm" },
  callback = show_image_hint,
})
vim.api.nvim_create_autocmd({ "CursorMoved", "CursorMovedI", "InsertEnter", "BufLeave" }, {
  group = hint_group,
  pattern = { "*.md", "*.markdown", "*.html", "*.htm" },
  callback = close_hover,
})

return {
  {
    "folke/snacks.nvim",
    opts = {
      image = {
        enabled = true,
        doc = {
          enabled = true,
          inline = false, -- 不在正文里撑开行高
          float = true, -- 光标停在图片链接上自动浮窗显示
          max_width = 80,
          max_height = 40,
        },
      },
    },
  },
}
