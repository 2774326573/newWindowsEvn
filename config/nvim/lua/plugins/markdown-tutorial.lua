-- Markdown 教程与速查快捷入口（浮窗/标签页打开 docs/Markdown教程.md）
local M = {}

local function tutorial_path()
  return vim.fs.normalize(vim.fn.stdpath("config") .. "/docs/Markdown教程.md")
end

local function open_float()
  local path = tutorial_path()
  if vim.fn.filereadable(path) ~= 1 then
    vim.notify("未找到教程文件：" .. path, vim.log.levels.ERROR)
    return
  end

  local lines = vim.fn.readfile(path)
  local buf = vim.api.nvim_create_buf(false, true)
  vim.api.nvim_buf_set_lines(buf, 0, -1, false, lines)
  vim.bo[buf].filetype = "markdown"
  vim.bo[buf].bufhidden = "wipe"
  vim.bo[buf].modifiable = false
  vim.bo[buf].readonly = true

  local width = math.min(110, math.floor(vim.o.columns * 0.86))
  local height = math.min(42, math.floor(vim.o.lines * 0.84))
  local row = math.floor((vim.o.lines - height) / 2) - 1
  local col = math.floor((vim.o.columns - width) / 2)

  local win = vim.api.nvim_open_win(buf, true, {
    relative = "editor",
    row = math.max(1, row),
    col = math.max(1, col),
    width = math.max(50, width),
    height = math.max(15, height),
    style = "minimal",
    border = "rounded",
    title = " Markdown 教程与速查（q / Esc 关闭）",
    title_pos = "center",
  })

  vim.wo[win].wrap = true
  vim.wo[win].linebreak = true
  vim.wo[win].cursorline = true
  vim.wo[win].conceallevel = 2

  local close = function()
    if vim.api.nvim_win_is_valid(win) then
      vim.api.nvim_win_close(win, true)
    end
  end
  vim.keymap.set("n", "q", close, { buffer = buf, silent = true, nowait = true, desc = "关闭 Markdown 教程" })
  vim.keymap.set("n", "<Esc>", close, { buffer = buf, silent = true, nowait = true, desc = "关闭 Markdown 教程" })
end

local function open_tab()
  local path = tutorial_path()
  if vim.fn.filereadable(path) ~= 1 then
    vim.notify("未找到教程文件：" .. path, vim.log.levels.ERROR)
    return
  end
  vim.cmd("tabedit " .. vim.fn.fnameescape(path))
end

vim.api.nvim_create_user_command("MarkdownTutorial", open_float, {
  desc = "浮窗打开 Markdown 教程与速查手册",
})

vim.api.nvim_create_user_command("MarkdownTutorialTab", open_tab, {
  desc = "在新标签页打开 Markdown 教程与速查手册",
})

vim.keymap.set("n", "<leader>ddm", "<cmd>MarkdownTutorial<cr>", {
  silent = true,
  desc = "Markdown 教程与速查（浮窗）",
})
vim.keymap.set("n", "<leader>ddM", "<cmd>MarkdownTutorialTab<cr>", {
  silent = true,
  desc = "Markdown 教程与速查（标签页）",
})

return {}
