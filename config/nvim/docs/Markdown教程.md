# Markdown 教程与速查

本手册涵盖常用 **Markdown / GFM** 语法、当前 Neovim 环境下的预览与图片查看方式，以及 Windows 常见排坑。

> 快捷打开：`:MarkdownTutorial` 或 `<leader>ddm`（浮窗，`q`/`Esc` 关闭）；`:MarkdownTutorialTab` 或 `<leader>ddM`（新标签页对照阅读）。

---

## 1. 标题与分隔线

```markdown
# 一级标题
## 二级标题
### 三级标题
#### 四级标题

---
```

---

## 2. 文本样式

| 效果 | 语法 | 渲染 |
| :--- | :--- | :--- |
| 粗体 | `**重点**` | **重点** |
| 斜体 | `*强调*` | *强调* |
| 粗斜体 | `***非常重点***` | ***非常重点*** |
| 删除线 | `~~废弃~~` | ~~废弃~~ |
| 行内代码 | `` `nvim` `` | `nvim` |
| 高亮（部分渲染器） | `==标记==` | ==标记== |

---

## 3. 列表与任务清单

### 无序 / 有序列表

```markdown
- 项目 A
  - 子项目 A1
- 项目 B

1. 第一步
2. 第二步
```

### 任务清单（GFM）

```markdown
- [x] 已完成
- [ ] 待完成
```

- [x] 已完成
- [ ] 待完成

---

## 4. 引用与 Alert 提示块

```markdown
> 普通引用文字
```

GitHub 风格提示块（Alert）：

```markdown
> [!NOTE]
> 背景说明或补充信息。

> [!TIP]
> 推荐做法或效率技巧。

> [!IMPORTANT]
> 必须关注的关键信息。

> [!WARNING]
> 可能导致问题的注意事项。

> [!CAUTION]
> 高风险操作警告。
```

---

## 5. 代码块

使用三个反引号并指定语言名获得高亮：

````markdown
```lua
vim.keymap.set("n", "<leader>ddm", "<cmd>MarkdownTutorial<cr>", { desc = "Markdown 教程" })
```
````

---

## 6. 表格与对齐

```markdown
| 左对齐 | 居中 | 右对齐 |
| :--- | :---: | ---: |
| 文本 | 文本 | 123 |
| 更长的文本 | 中间 | 456 |
```

---

## 7. 链接与图片

```markdown
[链接文本](https://example.com)
[带标题链接](https://example.com "悬停标题")

![图片说明](images/demo.png)
![网络图片](https://example.com/pic.png)

<!-- HTML 写法（可控制宽度） -->
<img src="images/demo.png" width="400" alt="说明" />
```

---

## 8. 脚注与折叠块

```markdown
这里有一处引用[^1]。

[^1]: 脚注内容。

<details>
<summary>点击展开详细内容</summary>

隐藏的正文内容。

</details>
```

---

## 9. 数学公式与 Mermaid 图表

### LaTeX 公式

- 行内：`$E = mc^2$`
- 块级：

```markdown
$$
\int_0^\infty e^{-x^2}\,dx = \frac{\sqrt{\pi}}{2}
$$
```

### Mermaid 流程图

````markdown
```mermaid
flowchart LR
  A[编写 Markdown] --> B{终端类型}
  B -->|WezTerm| C[snacks.image 浮窗出图]
  B -->|Windows Terminal| D[悬浮提示 + 外部看图器]
```
````

---

## 10. 当前 Neovim 环境的实用操作

### 快捷命令与键位

| 命令 / 键位 | 作用 |
| :--- | :--- |
| `:MarkdownTutorial` / `<leader>ddm` | 浮窗打开本教程 |
| `:MarkdownTutorialTab` / `<leader>ddM` | 新标签页打开本教程 |
| `<leader>mi` | `htmlview.nvim` 打开光标下图片（本地/网络） |
| `:OpenImageExternal` / `<leader>mI` | 系统默认看图器打开光标下图片 |
| `:MarkdownPreviewToggle` | 浏览器实时预览（`markdown-preview.nvim`） |

### 图片悬浮预览（双方案）

本配置（`lua/plugins/snacks.lua`）已同时开启两套机制：

1. **WezTerm / Ghostty / Kitty（支持 Kitty 协议）**
   - `snacks.image` 自动以浮窗渲染光标下的图片（`inline = false, float = true`），不撑开正文行高。
   - 本机已安装 `magick.exe`（ImageMagick），支持 JPG / WebP / SVG / GIF 等格式转码。
2. **Windows Terminal（暂不支持 Kitty 协议）**
   - 光标停在图片链接上时（`CursorHold`），自动弹出轻量**悬浮提示**，显示图片路径、文件是否存在以及打开快捷键。
   - 按 `<leader>mi` 或 `<leader>mI` 即可打开查看图片。

---

## 11. 常见排坑

1. **相对路径找不到图片**：Markdown 图片路径默认相对于**当前 `.md` 文件所在目录**解析，而不是 Neovim 的工作目录。
2. **Windows 路径斜杠**：优先使用正斜杠 `/`（如 `images/a.png`），避免反斜杠被转义或跨平台失效。
3. **带空格的路径**：使用尖括号包裹，如 `![截图](<images/my pic.png>)`。
4. **Windows Terminal 里不直接出图**：这是终端协议限制（`snacks.image` 仅支持 Kitty Graphics Protocol），如需终端内直接浮窗出图，请使用 **WezTerm** 打开 Neovim。
5. **浏览器预览与渲染**：`render-markdown.nvim` 负责编辑区内美化渲染；需要完整 HTML/公式/Mermaid 预览时用 `:MarkdownPreviewToggle`。
