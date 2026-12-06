"""Local web UI (NiceGUI), generated from the tool registry. Runs entirely on localhost."""
from __future__ import annotations

import asyncio
import base64
import inspect
import json

from nicegui import ui

from . import __version__
from .logs import setup_logging
from .registry import FileResult, Tool, groups, load_all
from .tools.files import detect_image

DOCS_URL = "https://simplutils.santhanakrishnan.dev"


def _data_uri(data: bytes, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


def _tool_panel(t: Tool) -> None:
    values = {p.name: (None if p.required else p.default) for p in t.params}
    refs = {}
    state = {"bytes": None, "result": None, "files": [], "names": [], "running": False}

    def clear_result() -> None:
        state["result"] = None
        refs["output"].value = ""
        refs["download"].set_visibility(False)
        refs["copy"].set_visibility(False)
        refs["preview"].clear()
        refs["status"].text = "Ready when you are."

    def reset() -> None:
        clear_result()
        state["bytes"] = None
        state["files"].clear()
        state["names"].clear()
        if t.input_kind == "text":
            refs["input"].value = ""
            refs["counter"].text = "0 characters"
        elif t.input_kind in ("file", "files"):
            refs["upload"].reset()
            refs["filename"].text = "No files selected"
        for param in t.params:
            values[param.name] = None if param.required else param.default
            if param.name in refs["options"]:
                refs["options"][param.name].value = values[param.name]

    def clear_files() -> None:
        state["bytes"] = None
        state["files"].clear()
        state["names"].clear()
        refs["upload"].reset()
        refs["filename"].text = "No files selected"
        clear_result()

    async def execute(*_) -> None:
        if state["running"]:
            return
        if t.input_kind == "file":
            data = state["bytes"]
            if data is None:
                refs["status"].text = "Choose a file before running this tool."
                return
        elif t.input_kind == "files":
            data = state["files"]
            if not data:
                refs["status"].text = "Choose one or more files before running this tool."
                return
        elif t.input_kind == "text":
            data = refs["input"].value
            if not data:
                refs["status"].text = "Enter some text before running this tool."
                return
        else:
            data = None

        state["running"] = True
        refs["run"].set_enabled(False)
        refs["status"].text = "Working…"
        refs["output"].value = ""
        refs["download"].set_visibility(False)
        refs["copy"].set_visibility(False)
        refs["preview"].clear()
        try:
            result = await asyncio.to_thread(t.run, data, **values)
        except Exception as e:  # Render tool errors without breaking the local UI.
            refs["status"].text = "The tool could not complete."
            refs["output"].value = f"Error: {e}"
        else:
            refs["status"].text = "Done"
            refs["copy"].set_visibility(True)
            if isinstance(result, FileResult):
                state["result"] = result
                refs["output"].value = f"{result.filename} · {len(result.data):,} bytes"
                refs["download"].set_visibility(True)
                if result.mime.startswith("image/"):
                    with refs["preview"]:
                        ui.image(_data_uri(result.data, result.mime)).classes(
                            "max-h-96 max-w-full rounded-xl border border-slate-200 object-contain "
                            "dark:border-slate-700"
                        )
            else:
                refs["output"].value = result
        finally:
            state["running"] = False
            refs["run"].set_enabled(True)

    async def on_upload(e) -> None:
        data = e.file.read()
        if inspect.isawaitable(data):
            data = await data
        clear_result()
        if t.input_kind == "files":
            state["files"].append(data)
            state["names"].append(e.file.name)
            refs["filename"].text = (
                f"{len(state['names'])} file(s): " + ", ".join(state["names"])
            )
        else:
            state["bytes"] = data
            refs["filename"].text = f"{e.file.name} · {len(data):,} bytes"
            kind = detect_image(data)
            if kind:
                with refs["preview"]:
                    ui.image(_data_uri(data, kind[0])).classes(
                        "max-h-96 max-w-full rounded-xl border border-slate-200 object-contain "
                        "dark:border-slate-700"
                    )

    def copy_output() -> None:
        value = refs["output"].value
        if value:
            ui.run_javascript(f"navigator.clipboard.writeText({json.dumps(value)})")
            ui.notify("Output copied", type="positive")

    def download() -> None:
        result = state["result"]
        if result is not None:
            ui.download(result.data, result.filename, result.mime)

    with ui.card().classes("w-full rounded-2xl border border-slate-200 shadow-sm dark:border-slate-700"):
        with ui.row().classes("w-full items-start justify-between gap-4"):
            with ui.column().classes("min-w-0 gap-1"):
                ui.label(t.title).classes("text-2xl font-bold tracking-tight")
                ui.label(t.description).classes("text-sm text-slate-500 dark:text-slate-400")
            ui.badge(t.group).props("outline color=primary").classes("shrink-0")

        if t.input_kind == "text":
            refs["input"] = ui.textarea(
                "Input", placeholder="Type or paste your text here..."
            ).props("outlined autogrow").classes("w-full")
            refs["counter"] = ui.label("0 characters").classes(
                "self-end text-xs text-slate-500 dark:text-slate-400"
            )

            def update_counter(e) -> None:
                length = len(e.value or "")
                refs["counter"].text = f"{length:,} character(s)"
                clear_result()

            refs["input"].on_value_change(update_counter)
        elif t.input_kind in ("file", "files"):
            multi = t.input_kind == "files"
            refs["upload"] = ui.upload(
                label="Drop files here or browse" if multi else "Drop a file here or browse",
                multiple=multi,
                auto_upload=True,
                on_upload=on_upload,
            ).classes("w-full")
            refs["filename"] = ui.label("No files selected").classes(
                "text-sm text-slate-500 dark:text-slate-400"
            )
            if multi:
                ui.button(
                    "Clear selected files", on_click=clear_files, icon="delete_outline"
                ).props("flat dense no-caps")

        if t.params:
            ui.separator().classes("my-1")
            ui.label("Options").classes("text-sm font-semibold uppercase tracking-wide text-slate-500")
            with ui.row().classes("w-full flex-wrap items-end gap-3"):
                refs["options"] = {}
                for param in t.params:
                    label = param.name.replace("_", " ")
                    if param.required:
                        label += " *"
                    if param.choices:
                        control = ui.select(
                            list(param.choices),
                            value=None if param.required else param.default,
                            label=label,
                        )
                    elif param.type is bool:
                        control = ui.switch(label, value=param.default)
                    elif param.type is int:
                        control = ui.number(
                            label,
                            value=None if param.required else param.default,
                            precision=0,
                        )
                    else:
                        control = ui.input(
                            label,
                            value="" if param.required else param.default,
                        )
                    refs["options"][param.name] = control

                    def update_option(e, name=param.name, value_type=param.type) -> None:
                        value = e.value
                        if value_type is int and value is not None:
                            value = int(value)
                        values[name] = value
                        clear_result()

                    control.on_value_change(update_option)

        ui.separator().classes("my-1")
        with ui.row().classes("w-full items-center gap-2"):
            refs["run"] = ui.button(
                "Run tool", on_click=execute, icon="play_arrow"
            ).props("unelevated no-caps").classes("px-4")
            ui.button("Reset", on_click=reset, icon="restart_alt").props(
                "flat no-caps"
            )
            refs["status"] = ui.label("Ready when you are.").classes(
                "ml-auto text-sm text-slate-500 dark:text-slate-400"
            )

    with ui.card().classes("mt-4 w-full rounded-2xl border border-slate-200 shadow-sm dark:border-slate-700"):
        with ui.row().classes("w-full items-center justify-between"):
            with ui.column().classes("gap-0"):
                ui.label("Output").classes("text-lg font-semibold")
                ui.label("Your result will appear here.").classes(
                    "text-xs text-slate-500 dark:text-slate-400"
                )
            with ui.row().classes("gap-2"):
                refs["copy"] = ui.button(
                    "Copy", on_click=copy_output, icon="content_copy"
                ).props("outline no-caps")
                refs["download"] = ui.button(
                    "Download", on_click=download, icon="download"
                ).props("outline color=positive no-caps")
        refs["output"] = ui.textarea().props(
            "outlined readonly autogrow input-class=font-mono"
        ).classes("w-full")
        refs["preview"] = ui.column().classes("w-full items-center")
    refs["copy"].set_visibility(False)
    refs["download"].set_visibility(False)


def run(port: int = 8080, show: bool = True) -> None:
    setup_logging()
    all_tools = load_all()
    default_tool = "b64-encode" if "b64-encode" in all_tools else next(iter(all_tools))
    state = {"tool": default_tool, "query": ""}
    tool_groups = groups()

    @ui.page("/")
    def index() -> None:
        dark = ui.dark_mode(False)

        ui.add_head_html(
            """
            <style>
                body { background: #f8fafc; }
                .dark body { background: #0f172a; }
                .q-drawer { border-right: 1px solid rgba(148, 163, 184, .2); }
                .q-field__control { border-radius: 12px; }
                .q-btn { border-radius: 10px; }
            </style>
            """
        )

        @ui.refreshable
        def nav() -> None:
            query = state["query"].strip().lower()
            for group_name, tools in tool_groups.items():
                matches = [
                    tool for tool in tools
                    if not query
                    or query in group_name.lower()
                    or query in tool.title.lower()
                    or query in tool.name.lower()
                    or query in tool.description.lower()
                ]
                if not matches:
                    continue
                with ui.expansion(
                    f"{group_name} · {len(matches)}",
                    icon="folder_open",
                    value=any(tool.name == state["tool"] for tool in matches),
                ).classes("w-full"):
                    for tool in matches:
                        active = tool.name == state["tool"]
                        ui.button(
                            tool.title,
                            on_click=lambda tool=tool: select(tool.name),
                        ).props(
                            "flat no-caps align=left "
                            + ("color=primary" if active else "color=grey-8")
                        ).classes("w-full justify-start")

        @ui.refreshable
        def panel() -> None:
            with ui.column().classes("mx-auto w-full max-w-5xl gap-4 p-4 md:p-8"):
                with ui.row().classes("items-center gap-2 text-sm text-slate-500 dark:text-slate-400"):
                    ui.label("Toolbox")
                    ui.icon("chevron_right").classes("text-base")
                    ui.label(all_tools[state["tool"]].group)
                _tool_panel(all_tools[state["tool"]])

        def select(name: str) -> None:
            state["tool"] = name
            nav.refresh()
            panel.refresh()

        def search(e) -> None:
            state["query"] = e.value or ""
            nav.refresh()

        page_refs = {}
        with ui.header().classes("items-center justify-between border-b border-slate-200 bg-white px-4 text-slate-900 dark:border-slate-700 dark:bg-slate-900 dark:text-white"):
            with ui.row().classes("items-center gap-3"):
                ui.button(
                    icon="menu",
                    on_click=lambda: page_refs["drawer"].toggle(),
                ).props("flat round").classes("md:hidden")
                ui.icon("handyman").classes("text-2xl text-primary")
                with ui.column().classes("gap-0"):
                    ui.label("simplutils").classes("text-lg font-bold leading-tight")
                    ui.label(f"Developer toolbox · v{__version__}").classes(
                        "text-xs opacity-70"
                    )
            with ui.row().classes("items-center gap-2"):
                ui.link("Documentation", DOCS_URL, new_tab=True).classes(
                    "text-sm font-medium text-primary no-underline"
                )
                ui.button(icon="dark_mode", on_click=dark.toggle).props(
                    "flat round"
                ).tooltip("Toggle dark mode")

        with ui.left_drawer(fixed=True).props("width=280") as drawer:
            page_refs["drawer"] = drawer
            drawer.classes(
            "bg-white p-3 dark:bg-slate-900"
            )
            ui.input(
                placeholder="Search tools...",
                on_change=search,
            ).props("outlined dense clearable").classes("mb-3 w-full")
            with ui.scroll_area().classes("h-[calc(100vh-7rem)] w-full"):
                nav()

        with ui.column().classes("w-full"):
            panel()

    ui.run(
        title="simplutils",
        port=port,
        show=show,
        reload=False,
        favicon="🧰",
        host="127.0.0.1",
    )
