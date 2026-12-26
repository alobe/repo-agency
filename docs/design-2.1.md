# 工作台指南 · Repo Agency 2.1

[安装和升级](../README.md) · [在线试分工](https://repo-agency.wang-2014.chatgpt.site/#playground) · [English](#english)

## 第一次使用

在项目根目录运行 `python3 ~/Downloads/repo-agency.pyz ui`，把路径换成下载的文件位置。已有项目请先按下方步骤升级。工作台只在本机打开，首次使用时可以直接点「新建需求」。

![新建需求和常用入口](https://raw.githubusercontent.com/alobe/repo-agency/v2.1.0/docs/assets/welcome.png)

1. 写下目标、验收条件和需要改动的文件。点「预览分工」，核对人选和依赖，再创建需求。
2. 复制执行指令，粘贴给同一项目里的编程工具。创建需求本身不会启动付费模型。
3. 回到「需求进度」。上方三条进度条分别统计开发、独立评审和验收。进度条下方会提示下一步。
4. 点「未完成」隐藏已通过的项目。点任务行打开交付或评审记录，点「全部记录」查看验收条件和活动记录。

![席位计费示例中开发任务全部完成，计费与支付仍待独立评审](https://raw.githubusercontent.com/alobe/repo-agency/v2.1.0/docs/assets/dashboard.png)

上图里开发任务已经全部完成，还有一位评审员没提交结果，验收检查也没运行。点「查看评审」就能找到缺少的评审。代码或规则更新后，如果记录显示「已失效」，需要针对新版本重新核对。

## 找到对应的操作

| 想做的事 | 入口 |
| --- | --- |
| 看谁可以同时开工 | 迭代协作里的「任务依赖」 |
| 排队、检查文件冲突 | [需求池](backlog.md) |
| 新建计费审计员，绑定业务规则 | [Agent 中心和技能与知识](agents.md) |
| 配置方案确认或交付签核 | [工作流](workflows.md) |
| 查看调用用量，配置模型偏好 | [调度与成本](scheduling.md) |
| 回看往期交付和经验 | 项目记录里的「历史与复盘」 |

![团队成员、项目专家与角色筛选](https://raw.githubusercontent.com/alobe/repo-agency/v2.1.0/docs/assets/agents.png)

窄屏下点顶部「全部页面」直接跳转。工作台默认只监听本机的 `127.0.0.1`，窄屏布局也适用于桌面分屏。离线快照仅供查看，不含角色编辑、签核等管理入口。

<img src="https://raw.githubusercontent.com/alobe/repo-agency/v2.1.0/docs/assets/progress-mobile.png" width="320" alt="窄屏需求进度与全部页面入口"> <img src="https://raw.githubusercontent.com/alobe/repo-agency/v2.1.0/docs/assets/workflow-mobile.png" width="320" alt="窄屏工作流与当前步骤">

## 升级已有项目

暂停派工并关闭旧工作台。在项目根目录使用[新版程序](https://github.com/alobe/repo-agency/releases/download/v2.1.0/repo-agency.pyz)预览升级，再应用变更。

```sh
python3 ~/Downloads/repo-agency.pyz init --upgrade --host none --dry-run
python3 ~/Downloads/repo-agency.pyz init --upgrade --host none
python3 .agency/agency.pyz ui
```

`--host none` 沿用已安装的宿主。配置、自定义角色和历史都会保留。版本变化会使未完成迭代的旧验收失效，请核对进度并重新验收。

## English

Start the local workbench from your repository with `python3 ~/Downloads/repo-agency.pyz ui`. Adjust the file path to match your download. The local interface uses Chinese labels. Select **新建需求** to describe the change, preview assignments, then copy the execution instructions into your coding tool.

The overview tracks development, independent reviews and verification separately. Select **未完成** for outstanding work or open any row to inspect the supporting evidence. Use **全部页面** on a narrow screen to jump to a different page. The exported HTML snapshot is read-only.

For existing projects, pause workers and close the older workbench. Use the commands above to preview and apply the upgrade while keeping your host selection. Settings, roles and history carry over. Revalidate active work after the version change.

[Installation and upgrade guide](../README.en.md) · [2.0 release review in Chinese](review-2.0.md)
