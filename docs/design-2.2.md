# Repo Agency 2.2 工作台指南

[安装和升级](../README.md) · [试用在线示例](https://repo-agency.wang-2014.chatgpt.site/#demo) · [English](#english)

## 先看哪些任务没完成

![开发已完成，计费与支付待评审，项目验收尚未开始](assets/dashboard.png)

图中开发完成了 3 项，评审还差 1 项。点「未完成」只看待办。点「计费与支付」这一行查看评审要求，点「查看评审」查看本轮所有评审和验收记录。

- 勾表示已完成或已通过。失败、返工和阻塞会单独标出。
- 「最近动态」可以展开。后台同步会保留仍在列表中的展开项和键盘焦点。
- 点「交接记录」核对交付内容。若代码或规则有变化，请按新版本重新验收。

## 开始一条需求

在项目根目录运行 `python3 ~/Downloads/repo-agency.pyz ui`。按实际下载位置调整路径。已安装旧版请先按下方步骤升级。

1. 点「新建需求」，输入目标、验收条件和可修改的文件。
2. 点「预览分工」。如果要改文件范围，点「返回修改」，原内容会保留。
3. 点「确认创建」。将执行指令复制给同一仓库里的编程工具。创建本身不会启动模型。

## 管理团队和多条需求

![角色列表和独立操作](assets/agents.png)

在「Agent 中心」点角色行打开配置，点「版本」查看历史，点「停用」后还需要确认。关闭对话框或按 Esc 返回列表。

在「需求池」点排队中的需求可以编辑。已开始的需求可以打开交接与进度。查看需求不会启动工作区。

![需求队列和文件冲突](assets/backlog.png)

窄窗口用「全部页面」跳转。离线快照只显示可查看的页面。

<img src="assets/progress-mobile.png" width="320" alt="窄屏进度"> <img src="assets/workflow-mobile.png" width="320" alt="窄屏工作流">

[角色和知识](agents.md) · [工作流](workflows.md) · [需求池](backlog.md) · [调度和成本](scheduling.md)

## 升级已有项目

暂停派工，关闭旧工作台。用[新版程序](https://github.com/alobe/repo-agency/releases/download/v2.2.0/repo-agency.pyz)在项目根目录运行下面的命令。第一行只预览改动。

```sh
python3 ~/Downloads/repo-agency.pyz init --upgrade --host none --dry-run
python3 ~/Downloads/repo-agency.pyz init --upgrade --host none
python3 .agency/agency.pyz ui
```

配置、宿主选择、自定义角色和历史都会保留。**进行中的迭代需要重新验收。**

## English

The local interface uses Chinese labels. Choose **新建需求** to create a request and **预览分工** to review file assignments before saving. Copy the instructions into your coding tool to start work.

Select **未完成** to filter out completed tasks. Open a row for details. In **Agent 中心**, use the separate version and disable actions. Narrow windows have a page picker labeled **全部页面**.

For existing projects, pause workers and close the older workbench. Run the commands above with the new download. Host choices, configuration, roles and history carry over. Revalidate active work after upgrading.

[English installation guide](../README.en.md)
