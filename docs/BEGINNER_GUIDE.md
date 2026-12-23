# NewWindowsEvn 引导式使用教程

这个项目把终端、Neovim、Yazi、搜索、Git 与构建工具串成一个工作环境。无需改动已有 Neovim 配置。先阅读 [README 安装与检查](../README.md)，从仓库根目录安装或更新；Windows 使用 `install.ps1` / install.bat，Linux/macOS 使用 install.sh。安装会检查依赖并备份被替换的配置，不默认更新所有软件。

打开新终端后：

```text
devhelp                  快捷键速查
devhelp learn            进入完整引导
devhelp learn check      只读检查工具是否在 PATH
devhelp learn 6          从指定课开始（例如 Neovim）
githelp course           Git 15 章讲义
githelp lab              Git 20 关离线训练
ghhelp                   GitHub 平台手册
```

## 课程结构

| 课 | 模块 | 练习 | 验收 |
|--:|--|--|--|
| 1 | 安装与工具 | 检查核心命令和可选依赖 | 自动 PATH 检查 |
| 2 | 终端 | 目录、历史、Vi 编辑 | 自检 |
| 3 | 文件 | 创建并读取独立文件 | 自动内容检测 |
| 4 | Yazi | 浏览、预览、打开、退出目录同步 | 自检 |
| 5 | 预览 | 文本、CSV、图像、PDF/Office 能力 | 自检 |
| 6 | Neovim | 编辑、保存、退出 | 自动检测指定内容 |
| 7 | 搜索 | rg / ftext | 实际 rg 检测 |
| 8 | 选择导航 | ff、fzf、zoxide | 自检 |
| 9 | Git | GitHelp 的完整教程、真实第一关 | 检查实际通关记录 |
| 10 | CMake | C++17 演示、配置、构建、CTest | 实际运行已有测试 |
| 11 | Xmake | 无第三方依赖项目 | 实际运行演示程序 |
| 12 | Qt 工具链 | MSVC / MinGW / Qt / SDK 读清单 | 自检 |
| 13 | 维护 | 配置备份、离线部署、恢复 | 自检 |

每课显示当前步骤，在另一终端操作；回车下一步，p 回看，a 展开本课。自动验收课按 v 执行明确的本地检查；自检课仅在你确认后记录 self-checked，不伪造通过。按 s 跳过不会记录完成；b 返回目录；q 退出。回车默认从首个未完成课开始。退出会清理临时练习目录，先关闭在目录中的外部编辑器、文件浏览器和终端；不会修改真实仓库或编译器配置。

Linux/macOS 本身没有 Windows PowerShell 专用快捷键、工具链或 Windows 离线恢复功能，教程会注明差异。图形/图像预览、Qt GUI、实际工位 SDK 不能由命令行自动测试代替。LFS、真实服务器、授权及硬件部署见 [Git 完整课程](GIT_COURSE.md)、[工具链](TOOLCHAIN.md)、[故障排查](TROUBLESHOOTING.md)。

## 常见练习不通过

- 命令找不到：重新打开终端，执行 devhelp learn check，对照安装说明，不随意关闭安全设置。
- 编辑不通过：确认正在操作教程显示的临时目录，保存目标文件，再按 v。
- 图像或 Office 预览错误：检查 Yazi 后端/终端图像支持与系统关联；不是所有终端都支持所有格式。
- CMake/Xmake 报无编译器：按项目要求配置 MSVC 或 MinGW，确认 C++ 编译器与 Qt ABI 相同。
- Git 测试：离线训练不访问真实远端。真实 GitHub 操作另行授权，避免误提交敏感内容。
