# 订阅升级 · Subscription upgrade

## 在工作台试一次

桌面点击「试用示例」，或运行 `repo-agency trial`。需要安装 Git。程序只在 `~/.repo-agency/trials` 的新副本内创建首次提交，预载本例的两份资料，不修改当前项目。

1. 打开待办需求，对照报价表和需求单，选择起算日并确认。
2. 查看分工，预览后建立任务。核对两个文件和 billing 检查，再确认执行。
3. 进入业务验收后点击「试算结果」，把日期切到 30 日。分别核对两条实测，填写依据并确认归档。

这个入口使用固定的本机开发和复核脚本，不会调用模型。签回默认可选。退出后副本保留，重新打开普通项目不会继承执行授权。

## 只查看或手动导入

1. 在浏览器打开本目录的 `index.html`。选 6 月 21 日和 30 日，查看差价和计费天数。无需联网或模型账户。
2. 将 `subscription` 文件夹复制到你有写入权限、且位于其他 Git 仓库之外的位置。打开 Repo Agency，点击“选择项目”，选中副本并确认初始化。解压出的桌面包位于独立可写目录时，也可直接选择 `examples/subscription`。
3. 新建需求，同时添加 `需求单.md` 和 `报价表.csv`。核对两种规则，先保持未选，再试试每种选择。未确认不能启动。确认前先核对月中和月末两个金额。

## 更改实现并复核

在示例副本里运行。每次切换都会改写 `policy.txt` 和 `index.html`，没有联网操作。

```sh
python3 -B set_policy.py next_day
python3 -B verify.py
python3 -B set_policy.py same_day
python3 -B verify.py
```

使用便携包且未安装系统 Python 时，将 `python3` 换成便携目录内的 `runtime/bin/python3.13`，Windows 使用 `runtime\python.exe`，路径含空格时请加引号。切换后刷新预览。产品决议控制验收目标，程序实现需要另外改动。在正式迭代中只运行选定分支，完成开发和独立评审后，通过工作台项目检查运行 `verify.py`，见[实测接入说明](https://github.com/alobe/repo-agency/blob/main/docs/requirements.md)。

| 规则 / Policy | June 21 | June 30 |
| --- | --- | --- |
| 当天起算 / `same_day` | 30 CNY | 3 CNY |
| 次日起算 / `next_day` | 27 CNY | 0 CNY |

## Try it in English

On the desktop choose **Try example**, or run `repo-agency trial`. Git is required. Review the two files, decide which day billing begins, then approve the two-file plan and run. Try both dates and check each result before archiving. The trial creates a separate working copy under `~/.repo-agency/trials` and uses deterministic local scripts, with no model calls.

Open `index.html` offline. Pick June 21 and June 30. The monthly price difference is CNY 90, or CNY 3 per day in June.

In Repo Agency, select the extracted `examples/subscription` folder or a writable copy outside any other Git repository. Approve setup. Start a request and add `需求单.md` (brief) and `报价表.csv` (quote) together. The files disagree about the first billable day. Resolve the conflict and check both amounts before starting.

Use the commands above in a working copy. Each policy change rewrites `policy.txt` and `index.html`. Reload the page to see the new rule. The portable kit includes `runtime/bin/python3.13` or `runtime\python.exe` on Windows. Use that executable in place of `python3` if needed. The check calls the billing function and verifies that the preview matches the implementation.
