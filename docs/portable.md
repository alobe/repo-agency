# 不安装 Python 打开工作台

便携包内含 Python 和图形组件。使用有图形桌面和浏览器的电脑，下载符合系统和芯片的版本。

| 系统 | [发行页](https://github.com/alobe/repo-agency/releases/latest)上的文件 | 解压后打开 |
| --- | --- | --- |
| Windows x64 | [repo-agency-windows-x64.zip](https://github.com/alobe/repo-agency/releases/latest/download/repo-agency-windows-x64.zip) | `Repo Agency.cmd` |
| macOS，Apple 芯片 | [repo-agency-macos-arm64.zip](https://github.com/alobe/repo-agency/releases/latest/download/repo-agency-macos-arm64.zip) | `Repo Agency.command` |
| macOS，Intel 芯片 | [repo-agency-macos-x64.zip](https://github.com/alobe/repo-agency/releases/latest/download/repo-agency-macos-x64.zip) | `Repo Agency.command` |
| Linux x64，glibc 和 X11 或 XWayland | [repo-agency-linux-x64.zip](https://github.com/alobe/repo-agency/releases/latest/download/repo-agency-linux-x64.zip) | `repo-agency.sh` |

1. 核对 GitHub 发行版和下载校验值。完整解压到一个独立目录。保留 `runtime`、`repo-agency.pyz` 和启动文件的相对位置。
2. 打开对应的启动文件。便携包未做系统代码签名或公证，操作系统和企业安全策略可能会拦截。遇到拦截时请核对来源，遵守本机管理要求。若仅因解压工具丢失执行权限，可改用保留 Unix 权限的解压工具重新解压。
3. 点击「选择项目」，选中可信的项目文件夹。确认初次初始化后在本机浏览器使用工作台。[切换项目与升级](desktop.md)
4. 移动或删除便携目录前，先在选择器中停止已打开的工作台，再退出选择器。代码与项目交付记录保存在项目目录里。

便携包解决应用启动依赖。查看需求和本机验收无需模型账户。并行工作树需要 Git，实际开发还需要你授权的编程助手或本机执行器。项目检查命令使用项目自身的环境，内置 Python 不会替你安装项目依赖或修改系统 PATH。

## 先用样例试一次

3.1.0 起，桌面点击「试用示例」可以让程序准备独立副本、初始提交、两份资料和项目检查。需另有 Git。授权后运行固定脚本，点「试算结果」比较两天的金额。退出桌面选择器时服务停止，文件留在 `~/.repo-agency/trials`。试用不调用模型。下面的手动导入也适用于 3.0.0。

新版便携包和[通用桌面包](desktop.md)都内置了 `examples/subscription`。请将包解压到可写、位于其他 Git 仓库之外的目录。通用桌面包仍需安装带 Tk 的 Python。

1. 打开桌面选择器，直接选择解压目录中的 `examples/subscription` 并确认初始化。想保留一份初始样例时，可先复制该文件夹。
2. 新建需求，一起添加该目录的 `需求单.md` 和 `报价表.csv`。两份资料对升级日是否收费有分歧。未选时不能启动。比较当天和次日方案，查看 6 月 21 日和 30 日的金额。
3. 在浏览器打开样例自带的 `index.html`，选日期试算。默认实现当天收费，月中 30 元、月末 3 元。确认次日方案后，需由开发者把实现改成次日起算，再验收月中 27 元、月末 0 元。切换方法和复核命令见[中英双语上手说明](../examples/subscription/README.md)。

便携包用户可直接用内置解释器运行样例检查。以 Linux 或 macOS 为例，在解压后的 `Repo Agency` 目录运行

```sh
./runtime/bin/python3.13 -B examples/subscription/verify.py
```

Windows PowerShell 使用 `.\runtime\python.exe -B examples\subscription\verify.py`。检查同时核对实际计费函数与静态预览。在正式项目中[将检查结果绑定到验收条件](requirements.md)。

## 从终端使用

打开你要处理的项目目录。将以下路径换成实际路径。启动文件不带参数时打开选择器，带参数时运行对应的命令。

```sh
"/path/to/Repo Agency/repo-agency.sh" --version
"/path/to/Repo Agency/repo-agency.sh" workbench --no-open
"/path/to/Repo Agency/repo-agency.sh" workbench stop
```

macOS 将文件名改成 `Repo Agency.command`。Windows PowerShell 可运行 `& 'C:\Tools\Repo Agency\Repo Agency.cmd' --version`。

## 维护与验证

`tools/portable.py` 从 [Python Build Standalone](https://github.com/astral-sh/python-build-standalone/releases/tag/20261110) 获取 CPython 3.13.18 官方发布资产。运行时和对应源代码许可归档都固定了 SHA-256。构建过程中保留 CPython、Tcl/Tk、依赖库及本项目的许可证。移除开发头文件、安装工具、手册及别名链接。详细来源见压缩包内的 `README.txt` 和 `licenses/runtime`。

在源码目录运行 `python3 -B tools/portable.py --target linux-x64 --smoke`。首次构建需要联网。可用 `--cache 路径` 缓存上游压缩包，下次构建仍会校验。原生冒烟验证需要对应的系统、架构和图形桌面。Linux 无图形会话时可使用 `xvfb-run -a` 启动临时显示服务。

GitHub Actions 的 `Build offline desktop kits` 接受 `main` 或包含桌面入口的已有标签，固定同一源代码提交，在四个原生平台分别构建并验证版本、迁移后初始化、工作台启停和 Tk 窗口。验证时 PATH 中没有系统 Python。包含订阅样例的版本还要在新路径打开样例目录，识别两份资料的冲突，运行两个计费分支并核对客户预览。使用 `--source` 构建未附样例的历史版本时，只打包对应版本已有的功能。工作流只上传通过测试的归档供维护者复核，不创建发行版。

发布先在目标提交的 main 上运行桌面工作流，选择 main，并保留运行编号。所有原生测试通过后，给同一提交加版本标签。在 Build release draft 填入该标签和运行编号。发布工作流核对来源、提交、平台、程序内每个文件、示例和启动器，收齐四包后统一生成校验清单。创建草稿后另行核验下载再公开。
