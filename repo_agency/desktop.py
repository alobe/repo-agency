"""Native project picker for the loopback workbench. Tk is optional outside this command."""

import re
import subprocess
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread

from . import __version__, backlog, iteration, launcher, project

RECENT = ".repo-agency/projects.json"
MAX_PROJECTS = 12
ERRORS = (
    OSError,
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
    RecursionError,
    subprocess.SubprocessError,
)


def recent(home):
    """Only store the paths of projects opened successfully by this picker."""
    path = project.safe(home, RECENT)
    if not path.exists():
        return []
    if not path.is_file() or path.stat().st_size > 1024 * 1024:
        raise ValueError("最近项目记录异常，请核对 " + str(path))
    items = project.read(home, RECENT)
    if (
        not isinstance(items, list)
        or len(items) > MAX_PROJECTS
        or any(not isinstance(p, str) or "\0" in p or not Path(p).is_absolute() for p in items)
    ):
        raise ValueError("最近项目记录无效，请核对 " + str(path))
    return [Path(item) for item in items]


def remember(home, root, *, remove=False):
    with project.lock(home, ".repo-agency/projects.lock"):
        paths = [p for p in recent(home) if p != root]
        if not remove:
            paths.insert(0, root)
        project.write(home, RECENT, project.encode([str(p) for p in paths[:MAX_PROJECTS]]))


def target(folder):
    """Resolve the same project boundary as workbench before any installation."""
    start = Path(folder).resolve(strict=True)
    if not start.is_dir():
        raise ValueError("请选择项目文件夹。")
    root = project.locate(start, missing_ok=True)
    if root:
        return root, False
    root = next((p for p in (start, *start.parents) if (p / ".git").exists()), start)
    if root in (root.parent, Path.home().resolve()):
        raise ValueError("请选择具体项目，不要选择主目录或磁盘根目录。")
    return root, True


def _check(root):
    # Opening a saved entry must never turn into a first install in an ancestor
    # or follow a directory that has since become a link to a different project.
    if not root.is_dir() or root.resolve() != root or not project.safe(root, project.MANIFEST).is_file():
        raise ValueError("找不到原项目或安装记录，请重新选择文件夹。")


def _open_state(root):
    """Only permit the current version or an explicit upgrade from an older release."""
    _check(root)
    info = launcher.workbench(root, "status", 0, True)
    version = info.get("project_version")
    if version != __version__:
        if not isinstance(version, str) or not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,8}){2}", version):
            raise ValueError("无法识别项目版本，请先核对 .agency/installation.json。")
        if tuple(map(int, version.split("."))) >= tuple(map(int, __version__.split("."))):
            raise ValueError(f"项目已安装 {version}，请使用匹配的桌面启动包。不会降级。")
    upgrade = version if version != __version__ else None
    return upgrade, info["running"] and (bool(upgrade) or info.get("version") != __version__)


def manage(home, root, action, *, install=False, upgrade_from=None):
    if action not in ("open", "stop"):
        raise ValueError("不支持的工作台操作。")
    if action == "open" and install:
        if target(root) != (root, True):
            raise ValueError("项目目录已变化，请重新选择。")
        project.install(root, [])
    _check(root)
    if action == "open":
        version, must_stop = _open_state(root)
        if must_stop:
            raise ValueError("请先停止正在运行的工作台。")
        if upgrade_from != version:
            raise ValueError("请重新打开项目并确认安装版本。")
        if version:
            # Refuse an intervening server start. install() also takes the project
            # lock and checks managed files against their installation receipts.
            with project.lock(root, launcher.LOCK):
                if project.read(root, project.MANIFEST).get("version") != version:
                    raise ValueError("安装版本已变化，请重新打开项目。")
                project.install(root, [], upgrade=True)
    result = launcher.workbench(root, action, 0, True)
    if action == "open":
        if result.get("project_version") != __version__ or result.get("version") != __version__:
            raise ValueError("安装版本与运行中的工作台不一致，请先停止工作台。")
        launcher._browse(result["url"])
        try:
            remember(home, root)
        except ERRORS as exc:
            result["history_error"] = str(exc)
    return result


def describe(root):
    """Read recorded facts only. Browsing recents never runs Git or project commands."""
    _check(root)
    info = launcher.workbench(root, "status", 0, True)
    # A broken activity record must not disable a running server's Stop action.
    try:
        queued = sum(i["status"] == "queued" for i in backlog._read(root)["items"])
        request = "尚无需求"
        if project.safe(root, iteration.ACTIVE).is_file():
            state = iteration.load(root)
            stage = {"finished": "已完成", "abandoned": "已中止"}.get(state.get("closed"), "进行中")
            request = f"{stage} · " + " ".join(state["request"].split())[:120]
    except ERRORS as exc:
        info["error"] = str(exc)
        request, queued = "无法读取需求", "—"
    return {**info, "request": request, "queued": queued}


def _picker(window):
    import tkinter as tk
    from tkinter import filedialog, font, messagebox, ttk

    home = Path.home().resolve()
    # Minimal X11 Tk builds can report zero width for every Chinese glyph.
    # Keep controls usable in those installations, even without Xft.
    default = font.nametofont("TkDefaultFont")
    chinese = default.measure("项") > 0

    def label(zh, en):
        return zh if chinese else en

    window.title("Repo Agency · " + label("我的项目", "Projects"))
    window.geometry("790x496")
    window.minsize(660, 425)
    window.configure(background="#ffffff")
    window.rowconfigure(1, weight=1)
    window.columnconfigure(0, weight=1)
    style = ttk.Style(window)
    style.theme_use("clam")
    ink, muted, violet = "#22212e", "#636271", "#6742d8"
    style.configure(".", background="white", foreground=ink, font="TkDefaultFont")
    style.configure("TButton", padding=(12, 7), borderwidth=0, background="#f2f1f6")
    style.map("TButton", background=[("active", "#e8e5f1")], foreground=[("disabled", "#9694a0")])
    style.configure("Primary.TButton", background=violet, foreground="white")
    style.map("Primary.TButton", background=[("disabled", "#f2f1f6"), ("active", "#5333ba")])
    style.configure("Treeview", background="white", fieldbackground="white", rowheight=44, borderwidth=0)
    style.configure("Treeview.Heading", background="#f7f6fa", foreground=muted, padding=8, borderwidth=0)
    style.map("Treeview", background=[("selected", "#f1edff")], foreground=[("selected", "#472a9d")])

    header = ttk.Frame(window, padding=(24, 20))
    header.grid(row=0, column=0, sticky="ew")
    title = default.copy()
    title.configure(size=16, weight="bold")
    ttk.Label(header, text=label("我的项目", "My projects"), font=title).pack(side="left")
    ttk.Label(header, text=f"Repo Agency  {__version__}", foreground=muted).pack(side="left", padx=12)

    body = ttk.Frame(window, padding=(20, 0))
    body.grid(row=1, column=0, sticky="nsew")
    table = ttk.Treeview(
        body, show="headings", columns=("name", "request", "queue", "status"), selectmode="browse"
    )
    for key, heading, width in (
        ("name", label("项目", "Project"), 165),
        ("request", label("最近需求", "Latest request"), 320),
        ("queue", label("排队中", "Queue"), 72),
        ("status", label("工作台", "Service"), 94),
    ):
        anchor = "w" if key in ("name", "request") else "center"
        table.heading(key, text=heading, anchor=anchor)
        table.column(key, width=width, minwidth=60, anchor=anchor, stretch=anchor == "w")
    scroll = ttk.Scrollbar(body, command=table.yview, orient="vertical")
    table.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    table.pack(fill="both", expand=True)
    hint = ttk.Label(
        body,
        text=label(
            "选择代码所在的文件夹，打开本机工作台。", "Choose a project folder to open its local workbench."
        ),
        foreground=muted,
    )
    bottom = ttk.Frame(window, padding=(24, 14, 24, 18))
    bottom.grid(row=2, column=0, sticky="ew")
    bottom.columnconfigure(0, weight=1)
    location = ttk.Entry(bottom, state="readonly")
    path = tk.StringVar()
    location.configure(textvariable=path)
    location.grid(row=0, column=0, sticky="ew")
    notice = tk.StringVar()
    ttk.Label(bottom, textvariable=notice, foreground=muted).grid(row=1, column=0, sticky="ew", pady=(5, 12))
    buttons = ttk.Frame(bottom)
    buttons.grid(row=2, column=0, sticky="ew")
    records = {}
    busy = False

    def selected():
        selection = table.selection()
        return records.get(selection[0]) if selection else None

    def show(*_):
        item = selected()
        root, info = item if item else (None, {})
        path.set(str(root or ""))
        notice.set(info.get("error") or info.get("warning") or info.get("url") or "")
        for button, active in (
            (choose, True),
            (refresh, True),
            (example, True),
            (forget, item),
            (grant_button, item and "error" not in info),
            (start, item and "error" not in info),
            (stop, info.get("running")),
            (copy, info.get("url")),
        ):
            button.configure(state="normal" if active and not busy else "disabled")

    def reload(prefer=None):
        prior = selected()
        active = prefer or (prior[0] if prior else None)
        try:
            paths = recent(home)
        except ERRORS as exc:
            messagebox.showerror(
                label("无法读取最近项目", "Could not read project history"), str(exc), parent=window
            )
            paths = []
        table.delete(*table.get_children())
        records.clear()
        for i, root in enumerate(paths):
            try:
                info = describe(root)
                request = info["request"]
                if not chinese:
                    request = request.replace("尚无需求", "No requests").replace("进行中", "Active")
                    request = request.replace("已完成", "Finished").replace("已中止", "Closed")
                    if not default.measure(request):
                        request = "Open to view"
                status = label("已启动", "Running") if info["running"] else label("未启动", "Stopped")
                fields = (request, info["queued"], status)
            except ERRORS as exc:
                info = {"error": str(exc)}
                fields = (label("无法读取", "Unavailable"), "—", "—")
            name = root.name if default.measure(root.name) else f"Project {i + 1}"
            key = table.insert("", "end", values=("  " + name, *fields))
            records[key] = root, info
            if root == active or i == 0:
                table.selection_set(key)
                table.focus(key)
                table.see(key)
        if paths:
            hint.place_forget()
            bottom.grid()
        else:
            bottom.grid_remove()
            hint.place(relx=0.5, rely=0.5, anchor="center")
        show()

    def act(action, root=None, install=False):
        nonlocal busy
        if busy or (root is None and not selected()):
            return
        root = root or selected()[0]
        upgrade_from = None
        reopen = False
        if action == "open" and not install:
            try:
                upgrade_from, must_stop = _open_state(root)
            except ERRORS as exc:
                messagebox.showerror(label("无法打开项目", "Could not open project"), str(exc), parent=window)
                return
            if must_stop:
                if not messagebox.askokcancel(
                    label("请先停止工作台", "Stop workbench first"),
                    label(
                        f"{root}\n\n需要切换版本。先停止工作台再继续？不会停止 Agent 任务。",
                        f"{root}\n\nStop the existing workbench before continuing? Agent jobs will keep running.",
                    ),
                    default="cancel",
                    parent=window,
                ):
                    return
                action, reopen = "stop", True
            elif upgrade_from and not messagebox.askokcancel(
                label("升级项目", "Upgrade project"),
                label(
                    f"{root}\n\n将 Repo Agency 从 {upgrade_from} 升级到 {__version__}？"
                    "\n\n更新项目程序和已安装的项目技能，保留配置、角色和历史。"
                    "请先暂停派工，进行中的迭代需要重新验收。",
                    f"{root}\n\nUpgrade Repo Agency from {upgrade_from} to {__version__}? "
                    "This updates managed program and project skills, keeping settings, roles and history. "
                    "Pause dispatch first. Active work needs fresh acceptance checks.",
                ),
                default="cancel",
                parent=window,
            ):
                return
        busy = True
        show()
        notice.set(
            label("正在打开项目…", "Opening…") if action == "open" else label("正在停止工作台…", "Stopping…")
        )
        replies = SimpleQueue()

        def run():
            try:
                replies.put(manage(home, root, action, install=install, upgrade_from=upgrade_from))
            except Exception as exc:
                replies.put(exc)

        def poll():
            nonlocal busy
            try:
                reply = replies.get_nowait()
            except Empty:
                window.after(80, poll)
                return
            busy = False
            show()
            if isinstance(reply, Exception):
                messagebox.showerror(label("操作未完成", "Operation failed"), str(reply), parent=window)
                return
            if reply.get("history_error"):
                messagebox.showerror(
                    label("工作台已打开，最近项目未保存", "Workbench opened but history could not be saved"),
                    reply["history_error"],
                    parent=window,
                )
                notice.set(reply["url"])
                return
            reload(root)
            if reopen:
                window.after_idle(lambda: act("open", root))

        Thread(target=run).start()
        window.after(80, poll)

    def pick():
        folder = filedialog.askdirectory(
            parent=window, title=label("选择项目文件夹", "Select a project directory"), mustexist=True
        )
        if not folder:
            return
        try:
            root, install = target(folder)
            if install and not messagebox.askokcancel(
                label("初始化项目", "Set up project"),
                label(
                    f"在以下目录创建 .agency 并打开工作台？\n\n{root}\n\n不会启动模型或修改业务代码。",
                    f"Create .agency here and open the local workbench?\n\n{root}\n\nNo model will run.",
                ),
                parent=window,
            ):
                return
            act("open", root, install)
        except ERRORS as exc:
            messagebox.showerror(label("无法打开项目", "Could not open project"), str(exc), parent=window)

    def remove():
        try:
            remember(home, selected()[0], remove=True)
            reload()
        except ERRORS as exc:
            messagebox.showerror(
                label("无法移除记录", "Could not remove history entry"), str(exc), parent=window
            )

    def copy_url():
        window.clipboard_clear()
        window.clipboard_append(selected()[1]["url"])
        notice.set(label("已复制工作台地址", "Address copied"))

    def button(parent, label, command, side="right", primary=False):
        widget = ttk.Button(
            parent, text=label, command=command, style="Primary.TButton" if primary else "TButton"
        )
        widget.pack(side=side, padx=3)
        return widget

    choose = button(header, label("选择项目", "Choose folder"), pick, primary=True)
    rooms = {}

    def shared(grant=None, target_root=None):
        from . import hub

        try:
            roots = tuple(
                r
                for r, _ in records.values()
                if project.safe(r, project.MANIFEST).is_file()
                and project.read(r, project.MANIFEST).get("version") == __version__
            )
            if not roots:
                raise ValueError("请先选择并打开一个项目。")
            if target_root is not None:
                if target_root not in roots:
                    raise ValueError("项目已变化，请重新打开。")
                roots = (target_root,) + tuple(r for r in roots if r != target_root)
            key = (roots, project.digest(project.encode(grant)))
            if key not in rooms:
                rooms[key] = hub.server(roots, execution=grant)
                Thread(target=rooms[key].serve_forever, daemon=True).start()
            room = rooms[key].hub
            with room.lock:
                launcher._browse(room.invite("owner"))
        except ERRORS as exc:
            messagebox.showerror("Repo Agency", str(exc), parent=window)

    def try_example():
        from . import trial

        try:
            if "trial" not in rooms:
                _, http = trial.open_trial(home / ".repo-agency/trials")
                rooms["trial"] = http
                Thread(target=http.serve_forever, daemon=True).start()
            room = rooms["trial"].hub
            with room.lock:
                launcher._browse(room.invite("owner"))
        except ERRORS as exc:
            messagebox.showerror("Repo Agency", str(exc), parent=window)

    def configure():
        if not selected():
            return
        root = selected()[0]
        try:
            _check(root)
            checks = iteration.config(root).get("checks", {})
            from . import snapshot

            committed = (
                (root / ".git").exists()
                and not (root / ".git").is_symlink()
                and snapshot.capture(root)["head"]
            )
        except ERRORS as exc:
            messagebox.showerror("Repo Agency", str(exc), parent=window)
            return
        sheet = tk.Toplevel(window)
        sheet.title(label("授权执行", "Execution permissions"))
        sheet.transient(window)
        sheet.columnconfigure(0, weight=1)
        section = ttk.Frame(sheet, padding=24)
        section.grid(sticky="nsew")
        section.columnconfigure(0, weight=1)

        def explain(text):
            ttk.Label(section, text=text, wraplength=510, justify="left").pack(fill="x", pady=(0, 10))

        explain(str(root))
        explain(
            label(
                "只为这个项目授权。所选助手可能发送数据和产生费用。主机需已配置对应工具，原生模式需宿主处理队列。",
                "Applies to this project only. The selected tool must be configured and may send data or incur charges. Native requires a connected host.",
            )
        )
        if not committed:
            explain(
                label(
                    "开发需要已有 Git 提交。可先试用示例，或打开已提交的项目。",
                    "Writes need an existing Git commit. Try the example or open a committed project.",
                )
            )
        runtime = ttk.Combobox(
            section,
            state="readonly",
            values=["Codex", "Claude Code", "DeepSeek Harness", label("原生子代理", "Native workers")],
        )
        runtime.current(0)
        runtime.pack(fill="x", pady=(0, 10))
        write, run, qa = (tk.BooleanVar() for _ in range(3))
        for key, caption in [
            (write, label("允许修改已确认范围内的文件", "Allow writes in reviewed scope")),
            (run, label("执行项目检查", "Run project checks")),
            (qa, label("允许测试人员复跑下列检查", "Allow QA to rerun these checks")),
        ]:
            ttk.Checkbutton(
                section,
                text=caption,
                variable=key,
                state="normal" if (committed if key is write else checks) else "disabled",
            ).pack(anchor="w", pady=4)
        if checks:
            preview = tk.Text(section, height=6, width=60, wrap="word")
            preview.insert("1.0", project.encode(checks).decode())
            preview.configure(state="disabled")
            preview.pack(fill="both", pady=10)
        else:
            explain(label("项目还没有配置检查。", "No checks configured."))
        explain(
            label(
                "进入团队工作台后，仍需在当前需求确认执行范围。退出桌面选择器将关闭团队服务。",
                "Review the current scope before running. Closing the desktop picker stops team services.",
            )
        )

        def authorize():
            grant = {
                "runtime": ("codex", "claude", "dsh", "native")[runtime.current()],
                "allow_write": write.get(),
                "run_checks": run.get(),
                "qa_checks": qa.get(),
                "checks": checks,
            }
            sheet.destroy()
            shared(grant, root)

        button(section, label("授权并进入团队", "Authorize and open team"), authorize, primary=True)
        button(section, label("取消", "Cancel"), sheet.destroy)

    button(header, label("团队协作", "Team"), shared)
    example = button(header, label("试用示例", "Try example"), try_example)
    refresh = button(header, label("刷新", "Refresh"), reload)
    forget = button(buttons, label("移除记录", "Forget"), remove, "left")
    grant_button = button(buttons, label("授权执行", "Authorize"), configure, "left")
    start = button(buttons, label("打开工作台", "Open"), lambda: act("open"), primary=True)
    stop = button(buttons, label("停止工作台", "Stop"), lambda: act("stop"))
    copy = button(buttons, label("复制地址", "Copy URL"), copy_url)
    table.bind("<<TreeviewSelect>>", show)
    table.bind("<Double-Button-1>", lambda e: start.invoke() if table.identify_row(e.y) else None)
    table.bind("<Return>", lambda _: start.invoke())
    window.bind("<Control-o>", lambda _: choose.invoke())
    window.bind("<F5>", lambda _: refresh.invoke())
    reload()
    (table if records else choose).focus_set()
    window.mainloop()
    for room in rooms.values():
        room.shutdown()
        room.server_close()


def main():
    try:
        import tkinter as tk
    except ImportError as exc:
        raise ValueError("桌面入口需要 Python 的 Tk 组件。也可在项目中运行 workbench。") from exc
    try:
        window = tk.Tk()
    except tk.TclError as exc:
        raise ValueError("无法连接图形桌面，请在桌面环境启动，或使用 workbench --no-open。") from exc
    _picker(window)
    return 0
