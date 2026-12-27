# 用桌面入口切换项目

[下载桌面启动包](https://github.com/alobe/repo-agency/releases/latest/download/repo-agency-desktop.zip) · [下载校验清单](https://github.com/alobe/repo-agency/releases/latest/download/SHA256SUMS.txt)

桌面选择器负责打开项目和管理本机工作台。工作台在默认浏览器中运行。启动包使用电脑上的 Python 3.10 或更高版本，需要 Tk 图形组件，不包含 Python、编程助手或模型。

如果电脑上没有 Python 或 Tk，请直接下载[含运行时的便携版](portable.md)。多人使用见[团队协作](hub.md)。

## 第一次打开

1. 核对下载包的 SHA-256 和清单中的 `repo-agency-desktop.zip`。将整个压缩包解到独立文件夹，保留其中的 `repo-agency.pyz` 和启动文件。
2. 根据系统打开对应文件。

   | 系统 | 启动方式 |
   | --- | --- |
   | Windows | 双击 `Repo Agency.pyw`。需要关联到 Python 的窗口模式启动器。 |
   | macOS | 双击 `Repo Agency.command`。如系统拦截，核对来源后使用下方的 Python 命令。 |
   | Linux | 在文件管理器中运行 `repo-agency.sh`。如果解压后没有执行权限，在该文件夹运行 `sh repo-agency.sh`。 |

3. 点击「选择项目」，选择代码所在的文件夹。首次打开时确认提示中的根目录。选择子目录可能会定位到已有项目或 Git 仓库的根目录。
4. 在打开的工作台中创建需求。如果浏览器没有自动打开，选中项目并点击「复制地址」，在同一台电脑的浏览器打开。

首次确认后，选择器会在项目根目录创建 `.agency/`。打开版本一致的项目会复用当前工作台或启动一个新工作台。选择项目不会派工、启动模型或安装聊天技能。要从聊天发起工作，可另行[安装用户技能](chat.md)。

3.1.0 起可直接点「试用示例」。它会在新目录里运行[离线练习](../examples/subscription/README.md)，需要 Git。原有项目不会被提交或改动。试用期间再次点击会打开本次副本。工作台关闭后，普通项目不会继承示例授权。

## 管理多个项目

- 最近打开的项目最多显示 12 个。双击整行，或选中后按回车打开。`Ctrl+O` 选择文件夹，`F5` 刷新。
- 「最近需求」显示本机迭代记录，「排队中」只统计需求池里尚未启动的条目。刷新列表不扫描源代码。要重新核对当前改动和验收结果，请打开对应工作台。
- 每个项目可以独立运行。关闭选择器或浏览器不会停止工作台。选中项目后点「停止工作台」关闭该项目的本机服务。此操作不会取消正在执行的 Agent 任务。
- 「移除记录」只会忘记路径，不停止服务、不删除项目。若需要同时停止，先点「停止工作台」。再次选择原文件夹即可恢复列表项。

最近项目的绝对路径保存在当前用户主目录的 `.repo-agency/projects.json`。任务信息从各项目的本机记录读取。不要将桌面截图中的客户名称、项目路径或工作台地址当作公开交付内容。

## 常见问题

**系统没有关联启动文件。** 在解压后的 `Repo Agency` 文件夹中运行一次以下命令。macOS 或 Linux 使用 `python3 -I -S repo-agency.pyz desktop`，Windows 使用 `py -3 -I -S repo-agency.pyz desktop`。

**系统提示缺少 Tk。** 在终端运行 `python3 -m tkinter` 检查图形组件。Windows 下使用 `py -3 -m tkinter`。可安装包含 Tcl/Tk 的 Python 发行版。Debian 和 Ubuntu 的系统 Python 可安装 `python3-tk`。精简 Linux 环境中的 Tk 若无法显示中文，选择器会使用英文按钮，浏览器工作台不受影响。

**没有图形桌面。** 如果只需要本机工作台，可在项目目录使用 `python3 -I -S /path/to/repo-agency.pyz workbench --no-open` 获取本地地址。工作台限本机访问，使用后以同一程序执行 `workbench stop`。

**更换安装包。** 移动或替换解压目录前，停止由该目录启动的工作台。打开旧版项目时，选择器会核对本机和项目版本。工作台仍在运行时，先确认停止，再单独确认升级。两次操作均可取消。若已停止工作台又取消升级，项目保留旧版本，工作台保持停止。

确认前请先暂停派工。升级等同于 `init --upgrade --host none`，只更新受管理的程序和已安装的项目技能，保留配置、自定义角色和历史。正在进行的迭代需要重新验收。遇到手动修改过的托管文件，选择器会停止升级并保留文件。项目版本更高时，请改用匹配的启动包，选择器不会降级。

## 从源码打包

在项目源码根目录执行 `python3 -B tools/build_desktop.py`。输出为 `dist/repo-agency-desktop.zip`。其中的 `repo-agency.pyz` 应与同一份源码执行 `python3 -B tools/build.py` 的输出逐字节一致。
