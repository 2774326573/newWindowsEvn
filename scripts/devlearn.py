"""Guided first-run course for newWindowsEvn. No installation or network access."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import struct
import zlib
import zipfile
import sys
import tempfile

WINDOWS = os.name == "nt"
CORE = ("git", "nvim", "yazi", "rg", "fzf")
OPTIONAL = ("pwsh", "zoxide", "lazygit", "cmake", "ctest", "xmake", "glow", "pdftoppm", "soffice")
LESSONS = [
    ("check", "安装与命令检查", "入门", "auto"),
    ("terminal", "终端输入、目录和历史", "入门", "manual"),
    ("files", "创建文件与目录", "入门", "auto"),
    ("yazi", "Yazi 浏览、预览、打开与退出", "文件", "manual"),
    ("preview", "图像、PDF、Office 预览", "文件", "manual"),
    ("nvim", "Neovim 编辑、保存与退出", "编辑", "auto"),
    ("search", "ripgrep 搜索文件内容", "编辑", "auto"),
    ("fuzzy", "fzf、zoxide 和快捷入口", "编辑", "manual"),
    ("git", "GitHelp 完整课程与离线实战", "版本控制", "auto"),
    ("cmake", "CMake / CTest 本地 C++ 项目", "构建", "auto"),
    ("xmake", "Xmake 本地 C++ 项目", "构建", "auto"),
    ("qt", "MSVC / MinGW / Qt / SDK 工具链", "构建", "manual"),
    ("offline", "备份、离线迁移与维护", "管理", "manual"),
]
CPP = '#include <iostream>\nint main(){std::cout << "DEVLEARN_OK\\n";return 0;}\n'
CMAKE = '''cmake_minimum_required(VERSION 3.18)
project(devlearn LANGUAGES CXX)
enable_testing()
add_executable(devlearn_demo main.cpp)
set_property(TARGET devlearn_demo PROPERTY CXX_STANDARD 17)
add_test(NAME hello COMMAND devlearn_demo)
set_tests_properties(hello PROPERTIES PASS_REGULAR_EXPRESSION "DEVLEARN_OK")
'''
XMAKE = '''set_project("devlearn")
set_languages("cxx17")
target("devlearn_demo")
    set_kind("binary")
    add_files("main.cpp")
'''


def config_root():
    base = Path.home() / ".config" if WINDOWS else Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config")))
    return base / "powershell7-dev-kit"


def progress_path():
    return Path(os.environ.get("DEVLEARN_PROGRESS", str(config_root() / "devlearn-progress.json")))


def progress_load():
    try:
        data = json.loads(progress_path().read_text(encoding="utf8"))
    except (OSError, ValueError):
        return {}
    ids = {lesson[0] for lesson in LESSONS}
    return {k:v for k,v in data.items() if k in ids and v in ("verified","self-checked")} if isinstance(data,dict) else {}


def progress_save(data):
    path=progress_path()
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf8",dir=path.parent,delete=False) as file:
        json.dump(data,file,ensure_ascii=False,indent=2)
        name=file.name
    try:
        os.replace(name,path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def inventory():
    return {tool:shutil.which(tool) for tool in CORE+OPTIONAL}


def print_checks():
    found=inventory()
    print("本地命令检查（不安装、无网络请求）")
    print("Python:",sys.version.split()[0])
    for tool in CORE+OPTIONAL:
        print("[{}] {}{}".format("OK" if found[tool] else ("缺少" if tool in CORE else "可选未安装"),tool,": "+found[tool] if found[tool] else ""))
    return all(found[t] for t in CORE)


def sample_documents(directory):
    """Generate local disposable, non-sensitive preview fixtures."""
    def chunk(kind,data):
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)
    png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",64,64,8,2,0,0,0))
    pixels=b"".join(b"\x00"+bytes((row*4,120,255-row*4))*64 for row in range(64))
    (directory/"preview.png").write_bytes(png+chunk(b"IDAT",zlib.compress(pixels))+chunk(b"IEND",b""))
    stream=b"BT /F1 24 Tf 36 100 Td (DevLearn PDF preview) Tj ET"
    objects=[b"<< /Type /Catalog /Pages 2 0 R >>",b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
             b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 200] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
             b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
             b"<< /Length "+str(len(stream)).encode()+b" >>\nstream\n"+stream+b"\nendstream"]
    data=b"%PDF-1.4\n";offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(data));data+=f"{i} 0 obj\n".encode()+obj+b"\nendobj\n"
    pos=len(data);data+=f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode()
    for offset in offsets[1:]:data+=f"{offset:010d} 00000 n \n".encode()
    data+=f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{pos}\n%%EOF\n".encode()
    (directory/"preview.pdf").write_bytes(data)
    mime="application/vnd.oasis.opendocument.text"
    with zipfile.ZipFile(directory/"preview.odt","w") as archive:
        archive.writestr("mimetype",mime,compress_type=zipfile.ZIP_STORED)
        archive.writestr("content.xml",'<?xml version="1.0"?><office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" office:version="1.2"><office:body><office:text><text:p>DevLearn Office preview</text:p></office:text></office:body></office:document-content>')
        archive.writestr("META-INF/manifest.xml",'<?xml version="1.0"?><manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2"><manifest:file-entry manifest:full-path="/" manifest:media-type="'+mime+'"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/></manifest:manifest>')


def make_workspace(root):
    root=Path(root)
    (root/"files").mkdir()
    (root/"files"/"README.md").write_text("# DevLearn\n\nSearch keyword: DEVLEARN_MARKER\n",encoding="utf8")
    (root/"files"/"parts.csv").write_text("product,quantity\nDemo,3\n",encoding="utf8")
    (root/"files"/"notes.txt").write_text("edit this file\n",encoding="utf8")
    sample_documents(root/"files")
    for folder,source,filename in (("cmake",CMAKE,"CMakeLists.txt"),("xmake",XMAKE,"xmake.lua")):
        directory=root/folder
        directory.mkdir()
        (directory/"main.cpp").write_text(CPP,encoding="utf8")
        (directory/filename).write_text(source,encoding="utf8")
    return root


def quote_path(path):
    if WINDOWS:
        return "'" + str(path).replace("'","''") + "'"
    import shlex
    return shlex.quote(str(path))


def lesson_text(id_,root):
    files=quote_path(root/"files")
    cd="Set-Location -LiteralPath " if WINDOWS else "cd -- "
    data={
        "check":("运行安装检查，确认 Git、Neovim、Yazi、rg、fzf 均可找到。",["核对 [OK]，如缺少核心工具，用原安装入口修复。","Windows: .\\install.ps1 -Check；Linux/macOS: sh install.sh --check"],"v：重新检查实际 PATH；不自动安装。"),
        "terminal":("在另一个终端体验命令行输入、历史与路径。",[cd+files,"Get-Location / Get-ChildItem" if WINDOWS else "pwd / ls","PowerShell 7：Esc/i 切换 Vi 模式，Ctrl+R 搜历史，Ctrl+T 选路径；Bash/Zsh 的历史按键依终端配置。"],"手动确认：你已进入练习目录并看到文件。"),
        "files":("创建一份独立目录中的练习文件。",[cd+files,"Set-Content terminal.txt 'DEVLEARN_OK'" if WINDOWS else "printf 'DEVLEARN_OK\\n' > terminal.txt","Get-Content terminal.txt" if WINDOWS else "cat terminal.txt"],"v：检查真实文件及内容。"),
        "yazi":("Yazi 浏览与文件工作流。",[cd+files,"y","上下移动选中文件，查看 README.md，进入/返回目录。J/K 滚动预览（若已部署对应键位）；O 用默认程序打开，o 选择程序。","退出后由 y 包装器同步工作目录；确认未进入真实项目。"],"手动确认：目录导航、预览、打开方式和退出至少使用一遍。"),
        "preview":("分辨原文件预览和真正编辑。",[cd+files,"y","选中 README.md、parts.csv、preview.png；图像显示取决于终端与后端支持。","选择教程生成的 preview.pdf 和 preview.odt；PDF/Office 需 Poppler 与 LibreOffice 等。预览不是编辑，O 打开系统关联应用。"],"手动确认：仅记录实际看到的预览，没看到则按 s 跳过。"),
        "nvim":("编辑真实练习文件并保存。",[cd+files,"v notes.txt","按 i 插入或修改文本，使文件包含独立一行 DEVLEARN_OK；Esc，输入 :wq 回车保存退出。"],"v：验证文件包含目标行。不会读取真实项目。"),
        "search":("按关键词搜索并定位文件内容。",[cd+files,"rg -n DEVLEARN_MARKER README.md","PowerShell: ftext DEVLEARN_MARKER；Bash/Zsh: rg -n DEVLEARN_MARKER README.md，再用 v 打开。"],"v：实际调用 rg 读取练习文件并验证命中。"),
        "fuzzy":("用 fzf 文件选择与 zoxide 路径跳转。",[cd+files,"ff","搜索 README.md，选择后应打开 Neovim。退出后尝试 z <曾访问目录关键词>，不确定时用 pwd/Get-Location 检查。"],"手动确认：已用 ff 选择文件、打开后退出。zoxide 尚未学习该路径时并不一定能匹配。"),
        "git":("通过已有 GitHelp 走一轮真实的离线练习。",["githelp course 1","githelp lab 1","在另一个终端完成第一关（status → add → commit）；GitHelp 自动验证与保存通关记录。"],"v：读取 GitHelp 进度，确认 commit 关卡实际通过。"),
        "cmake":("建立 C++ 项目并执行自动测试。",[cd+quote_path(root/"cmake"),"cmake -S . -B build","cmake --build build --config Debug","ctest --test-dir build -C Debug --output-on-failure","Windows 若缺少编译器，先打开已配置的开发者终端。"],"v：检查测试登记且实际运行 CTest，通过才记录。"),
        "xmake":("用 Xmake 编译无第三方依赖的小项目。",[cd+quote_path(root/"xmake"),"xmake f -m debug","xmake","xmake run devlearn_demo"],"v：在练习构建目录查找生成的 devlearn_demo，执行并验证输出。需要可用编译器。"),
        "qt":("区分编译器、构建工具、Qt 与视觉 SDK。",["Windows：在仓库根目录运行 pwsh -NoProfile -File .\\scripts\\Manage-Toolchain.ps1 -Profile qt5-msvc","另一个配置：-Profile qt5-mingw；两套工具链不能随意混用。","Qt、HALCON、相机 SDK、许可证由项目要求另行准备；该工具只做清单，不安装/切换编译器。","Linux/macOS：分别用 cmake --version、编译器 --version 等核对，Windows 管理脚本不适用。"],"手动确认：已根据真实项目查清需要的工具链。"),
        "offline":("备份配置、更新与离线部署。",["源码仓库 README → Check → ConfigOnly；配置修改会备份，勿覆盖别人的配置。","Windows：Prepare-Offline.ps1 在线准备，再携带完整目录至离线机，Restore-Offline.ps1 核验恢复。","缓存包不等于授权；检查工具链清单、真实 SDK 和许可证。"],"手动确认：知道备份位置与恢复路径；本课不修改机器配置。"),
    }
    return data[id_]


def safe_run(args,cwd,timeout=30):
    if not args or not args[0]:
        return False,"命令未安装"
    try:
        res=subprocess.run(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                           encoding="utf8",errors="replace",timeout=timeout)
        return res.returncode==0,res.stdout[-3000:]
    except (OSError,subprocess.TimeoutExpired) as e:
        return False,str(e)


def verify_lesson(id_,root):
    root=Path(root)
    if id_=="check":
        return print_checks(),"核对核心工具"
    if id_ in ("files","nvim"):
        path=root/"files"/("terminal.txt" if id_=="files" else "notes.txt")
        try:
            ok="DEVLEARN_OK" in path.read_text(encoding="utf-8-sig").splitlines()
        except (OSError,UnicodeError):
            ok=False
        return ok,"已找到目标行 DEVLEARN_OK" if ok else "未找到目标行，先完成编辑并保存。"
    if id_=="search":
        ok,out=safe_run([shutil.which("rg"),"-n","DEVLEARN_MARKER","README.md"],root/"files")
        return ok and "DEVLEARN_MARKER" in out,out
    if id_=="git":
        path=Path(os.environ.get("GITHELP_LAB_PROGRESS",str(config_root()/"lab-progress.json")))
        try:
            data=json.loads(path.read_text(encoding="utf8"))
            ok=isinstance(data,(list,dict)) and "commit" in data
        except (OSError,ValueError):
            ok=False
        return ok,"GitHelp 基础提交已通关" if ok else "请完成 githelp lab 1 后重试。"
    if id_=="cmake":
        directory=root/"cmake"/"build"
        if not (directory/"CTestTestfile.cmake").is_file():
            return False,"尚未生成 CTest 文件；请先配置和编译。"
        listing_ok,listing=safe_run([shutil.which("ctest"),"--test-dir",str(directory),"-C","Debug","-N"],directory)
        if not listing_ok or "hello" not in listing:
            return False,"未发现预期 hello 测试："+listing
        ok,out=safe_run([shutil.which("ctest"),"--test-dir",str(directory),"-C","Debug","--output-on-failure"],directory)
        return ok,out
    if id_=="xmake":
        build=root/"xmake"/"build"
        name="devlearn_demo.exe" if WINDOWS else "devlearn_demo"
        matches=[p for p in build.rglob(name) if p.is_file() and not p.is_symlink()]
        if not matches:
            return False,"没有已生成的演示程序；先运行 xmake 编译。"
        ok,out=safe_run([str(matches[0].resolve())],root/"xmake")
        return ok and "DEVLEARN_OK" in out,out
    return False,"此课为手动验收，不伪造自动结果。"


def prompt(text):
    try:
        return input(text).strip().lower()
    except (EOFError,KeyboardInterrupt):
        return "q"


def walk_steps(commands):
    i=0
    while i<len(commands):
        print(f"  步骤 {i+1}/{len(commands)}: {commands[i]}")
        choice=prompt("完成本步回车继续，p 上一步，a 展开全部，s 跳过本课，q 退出：")
        if choice in ("s","q"):
            return choice
        if choice=="a":
            for n,command in enumerate(commands,1):
                print(f"  {n}. {command}")
            return ""
        if choice=="p":
            i=max(0,i-1)
        elif not choice or choice=="n":
            i+=1
    return ""


def run_course(root,progress,start=None):
    index=start
    while True:
        if index is None:
            print("\nDevLearn · NewWindowsEvn 引导教程")
            print("练习目录:",root,"（退出清理，请先关闭外部编辑器/终端）")
            for i,(id_,title,group,mode) in enumerate(LESSONS,1):
                state=progress.get(id_,"未完成")
                print(f"[{i:2d}] {group} / {title} · {state}")
            choice=prompt("输入编号；回车继续首个未完成；q 退出：")
            if choice=="q":
                return
            if not choice:
                index=next((i for i,x in enumerate(LESSONS) if x[0] not in progress),0)
            elif choice.isdigit() and 1<=int(choice)<=len(LESSONS):
                index=int(choice)-1
            else:
                continue
        id_,title,group,mode=LESSONS[index]
        why,commands,check=lesson_text(id_,root)
        print(f"\n[{index+1}/{len(LESSONS)}] {group} / {title}")
        print(why)
        print("请在另一终端按顺序操作；下面的命令不会被自动运行。")
        stage=walk_steps(commands)
        if stage=="q":
            return
        if stage=="s":
            print("已跳过，不记录为完成。")
            index=index+1 if index+1<len(LESSONS) else None
            continue
        print("\n",check)
        choice=prompt(("v 执行现场验证" if mode=="auto" else "m 我已手动确认")+"；s 跳过；r 重看；b 返回目录；q 退出：")
        if choice=="q":
            return
        if choice=="b":
            index=None
            continue
        if choice=="s":
            print("已跳过，不记录为完成。")
        elif choice=="v" and mode=="auto":
            ok,detail=verify_lesson(id_,root)
            print(("✓ 验证通过：" if ok else "× 未通过：")+detail)
            if not ok:
                continue
            progress[id_]="verified"
            progress_save(progress)
        elif choice=="m" and mode=="manual":
            progress[id_]="self-checked"
            progress_save(progress)
            print("已记录自检完成（非自动检测）。")
        else:
            continue
        index=index+1 if index+1<len(LESSONS) else None


def main(argv=None):
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf8",errors="replace")
    parser=argparse.ArgumentParser(description="NewWindowsEvn guided local tutorial")
    parser.add_argument("lesson",nargs="?",help="lesson number or check")
    args=parser.parse_args(argv)
    if args.lesson=="check":
        print_checks()
        return
    start=None
    if args.lesson is not None:
        if not args.lesson.isdigit() or not 1<=int(args.lesson)<=len(LESSONS):
            parser.error("lesson must be a valid number or check")
        start=int(args.lesson)-1
    with tempfile.TemporaryDirectory(prefix="newwindows-devlearn-") as directory:
        run_course(make_workspace(directory),progress_load(),start)


if __name__=="__main__":
    main()
