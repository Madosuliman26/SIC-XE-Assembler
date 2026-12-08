import re
import tkinter as tk
from pathlib import Path
from tempfile import TemporaryDirectory
from tkinter import filedialog, messagebox

from main import assemble_source
from optable import OPTABLE
from parser import parse_line


COLORS = {
    "background": "#0a1020",
    "header": "#111b31",
    "panel": "#151f35",
    "panel_lighter": "#1b2943",
    "editor": "#0d1629",
    "border": "#2a3854",
    "text": "#e6edf8",
    "muted": "#93a2bb",
    "blue": "#648cff",
    "blue_hover": "#5077ed",
    "mint": "#58d6b7",
    "red": "#ff7885",
    "amber": "#f0bd68",
}


class AssemblerGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("SIC/XE Studio")
        self.configure(bg=COLORS["background"])
        self._center_window()
        self._highlight_job = None

        self._build_header()
        self._build_toolbar()
        self._build_workbench()
        self._build_diagnostics()
        self._build_footer()
        self._configure_editor_tags()
        self._bind_shortcuts()

        self._set_line_numbers()
        self._load_startup_sample()

    def _center_window(self):
        width = min(1380, max(900, self.winfo_screenwidth() - 70))
        height = min(900, max(650, self.winfo_screenheight() - 100))
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        y = max(0, (self.winfo_screenheight() - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.minsize(900, 650)

    def _build_header(self):
        header = tk.Frame(self, bg=COLORS["header"], height=88)
        header.pack(fill="x")
        header.pack_propagate(False)

        brand = tk.Frame(header, bg=COLORS["header"])
        brand.pack(side="left", fill="y", padx=26, pady=14)
        mark = tk.Canvas(
            brand, width=48, height=48, bg=COLORS["header"],
            highlightthickness=0, bd=0,
        )
        mark.pack(side="left", padx=(0, 14))
        mark.create_rectangle(1, 1, 47, 47, fill=COLORS["blue"], outline="")
        mark.create_text(24, 24, text="XE", fill="white",
                         font=("Segoe UI", 13, "bold"))

        title_block = tk.Frame(brand, bg=COLORS["header"])
        title_block.pack(side="left", pady=(1, 0))
        tk.Label(
            title_block, text="SIC/XE STUDIO",
            font=("Segoe UI", 17, "bold"), fg=COLORS["text"],
            bg=COLORS["header"],
        ).pack(anchor="w")
        tk.Label(
            title_block, text="ONE-PASS ASSEMBLER  /  OBJECT PROGRAM BUILDER",
            font=("Segoe UI", 8, "bold"), fg=COLORS["muted"],
            bg=COLORS["header"],
        ).pack(anchor="w", pady=(3, 0))

        status_wrap = tk.Frame(header, bg=COLORS["header"])
        status_wrap.pack(side="right", padx=26)
        self.status_dot = tk.Label(
            status_wrap, text="●", font=("Segoe UI", 9),
            fg=COLORS["muted"], bg=COLORS["header"],
        )
        self.status_dot.pack(side="left", padx=(0, 8))
        self.status_label = tk.Label(
            status_wrap, text="READY", font=("Segoe UI", 9, "bold"),
            fg=COLORS["muted"], bg=COLORS["header"],
        )
        self.status_label.pack(side="left")

    def _build_toolbar(self):
        toolbar = tk.Frame(self, bg=COLORS["background"])
        toolbar.pack(fill="x", padx=24, pady=16)

        self._button(toolbar, "Open source", self.open_source).pack(side="left")
        self._button(toolbar, "Load TESTFW", self.load_sample).pack(side="left", padx=8)
        self._button(toolbar, "Clear", self.clear_all).pack(side="left")

        self.assemble_button = self._button(
            toolbar, "Assemble program", self.assemble, primary=True,
        )
        self.assemble_button.pack(side="right")

    def _button(self, parent, text, command, primary=False):
        if primary:
            return tk.Button(
                parent, text=text, command=command,
                font=("Segoe UI", 10, "bold"),
                bg=COLORS["blue"], fg="white",
                activebackground=COLORS["blue_hover"], activeforeground="white",
                disabledforeground="#b8c5df", relief="flat", bd=0,
                padx=20, pady=10, cursor="hand2",
            )
        return tk.Button(
            parent, text=text, command=command,
            font=("Segoe UI", 9, "bold"),
            bg=COLORS["panel_lighter"], fg=COLORS["text"],
            activebackground="#263756", activeforeground="white",
            relief="flat", bd=0, padx=14, pady=9, cursor="hand2",
        )

    def _build_workbench(self):
        workbench = tk.Frame(self, bg=COLORS["background"])
        workbench.pack(fill="both", expand=True, padx=24)
        workbench.columnconfigure(0, weight=1, uniform="workbench")
        workbench.columnconfigure(1, weight=1, uniform="workbench")
        workbench.rowconfigure(0, weight=1)

        self.source_card, self.source = self._build_editor_card(
            workbench, 0, "SOURCE", "Fixed-format SIC/XE", "#8d7aff",
        )
        self.output_card, self.output = self._build_output_card(workbench)

    def _card(self, parent, column, title, subtitle, accent):
        card = tk.Frame(
            parent, bg=COLORS["panel"], highlightthickness=1,
            highlightbackground=COLORS["border"],
        )
        card.grid(row=0, column=column, sticky="nsew",
                  padx=(0, 7) if column == 0 else (7, 0))
        card.columnconfigure(0, weight=1)
        card.rowconfigure(1, weight=1)

        heading = tk.Frame(card, bg=COLORS["panel"], height=62)
        heading.grid(row=0, column=0, sticky="ew")
        heading.grid_propagate(False)
        tk.Frame(heading, bg=accent, width=3).pack(side="left", fill="y")
        labels = tk.Frame(heading, bg=COLORS["panel"])
        labels.pack(side="left", padx=15, pady=11)
        tk.Label(
            labels, text=title, font=("Segoe UI", 9, "bold"),
            fg=COLORS["text"], bg=COLORS["panel"],
        ).pack(anchor="w")
        tk.Label(
            labels, text=subtitle, font=("Segoe UI", 8),
            fg=COLORS["muted"], bg=COLORS["panel"],
        ).pack(anchor="w", pady=(3, 0))
        return card

    def _build_editor_card(self, parent, column, title, subtitle, accent):
        card = self._card(parent, column, title, subtitle, accent)
        editor_shell = tk.Frame(card, bg=COLORS["editor"])
        editor_shell.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        editor_shell.rowconfigure(0, weight=1)
        editor_shell.columnconfigure(1, weight=1)

        self.line_numbers = tk.Text(
            editor_shell, width=4, padx=8, pady=13,
            font=("Consolas", 10), bg="#111b2e", fg="#65738d",
            relief="flat", bd=0, state="disabled", takefocus=0,
            wrap="none",
        )
        self.line_numbers.grid(row=0, column=0, sticky="ns")
        source = tk.Text(
            editor_shell, wrap="none", undo=True, maxundo=-1,
            font=("Consolas", 10), padx=13, pady=13,
            bg=COLORS["editor"], fg="#d7e2f2",
            insertbackground=COLORS["mint"],
            selectbackground="#30456b", selectforeground="white",
            relief="flat", bd=0, tabs=("32p",),
        )
        source.grid(row=0, column=1, sticky="nsew")
        vertical = tk.Scrollbar(
            editor_shell, orient="vertical", command=self._scroll_source,
            bg=COLORS["panel"], troughcolor=COLORS["editor"],
            activebackground=COLORS["blue"], relief="flat", bd=0,
        )
        vertical.grid(row=0, column=2, sticky="ns")
        self.source_scrollbar = vertical
        horizontal = tk.Scrollbar(
            editor_shell, orient="horizontal", command=source.xview,
            bg=COLORS["panel"], troughcolor=COLORS["editor"],
            activebackground=COLORS["blue"], relief="flat", bd=0,
        )
        horizontal.grid(row=1, column=1, sticky="ew")
        source.configure(
            yscrollcommand=self._source_scrolled,
            xscrollcommand=horizontal.set,
        )
        source.bind("<<Modified>>", self._source_modified)
        source.bind("<KeyRelease>", self._schedule_highlight, add=True)
        source.bind("<MouseWheel>", self._sync_line_scroll, add=True)
        self.source = source

        return card, source

    def _build_output_card(self, parent):
        card = self._card(
            parent, 1, "ASSEMBLY OUTPUT", "RECORDS  /  TRACE  /  REARRANGED SOURCE",
            COLORS["mint"],
        )
        card.rowconfigure(1, weight=0)
        card.rowconfigure(2, weight=1)

        tabs = tk.Frame(card, bg=COLORS["panel"])
        tabs.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 8))
        self.records_tab = self._tab_button(tabs, "H / T / E", "records")
        self.records_tab.pack(side="left")
        self.trace_tab = self._tab_button(tabs, "SIMPLE TRACE", "trace")
        self.trace_tab.pack(side="left", padx=(6, 0))
        self.rearranged_tab = self._tab_button(tabs, "REARRANGED", "rearranged")
        self.rearranged_tab.pack(side="left", padx=(6, 0))

        stack = tk.Frame(card, bg=COLORS["editor"])
        stack.grid(row=2, column=0, sticky="nsew", padx=10, pady=(0, 10))
        stack.rowconfigure(0, weight=1)
        stack.columnconfigure(0, weight=1)

        self.records_view = tk.Frame(stack, bg=COLORS["editor"])
        self.records_view.grid(row=0, column=0, sticky="nsew")
        self.output = self._scrollable_text(self.records_view, "Consolas", 10)
        self.output.tag_configure("header", foreground="#86a8ff",
                                  font=("Consolas", 10, "bold"))
        self.output.tag_configure("text", foreground=COLORS["mint"])
        self.output.tag_configure("end", foreground=COLORS["amber"],
                                  font=("Consolas", 10, "bold"))

        self.trace_view = tk.Frame(stack, bg=COLORS["editor"])
        self.trace_view.grid(row=0, column=0, sticky="nsew")
        self.trace_output = self._scrollable_text(self.trace_view, "Consolas", 9)
        self.trace_output.tag_configure("section", foreground="#86a8ff",
                                        font=("Consolas", 9, "bold"))
        self.trace_output.tag_configure("error", foreground=COLORS["red"])

        self.rearranged_view = tk.Frame(stack, bg=COLORS["editor"])
        self.rearranged_view.grid(row=0, column=0, sticky="nsew")
        self.rearranged_output = self._scrollable_text(
            self.rearranged_view, "Consolas", 10,
        )
        self.rearranged_output.tag_configure("source", foreground="#d7e2f2")
        self.output_view = "records"
        self.record_count = 0

        self.record_badge = tk.Label(
            card, text="0 RECORDS", font=("Segoe UI", 8, "bold"),
            fg=COLORS["mint"], bg="#203b42", padx=9, pady=4,
        )
        self.record_badge.place(relx=1.0, x=-18, y=18, anchor="ne")
        self._select_output_view("records")
        return card, self.output

    def _scrollable_text(self, parent, family, size):
        shell = tk.Frame(parent, bg=COLORS["editor"])
        shell.pack(fill="both", expand=True)
        shell.rowconfigure(0, weight=1)
        shell.columnconfigure(0, weight=1)
        text = tk.Text(
            shell, wrap="none", font=(family, size),
            padx=14, pady=13, bg=COLORS["editor"], fg="#d7e2f2",
            selectbackground="#30456b", selectforeground="white",
            relief="flat", bd=0, state="disabled",
        )
        text.grid(row=0, column=0, sticky="nsew")
        vertical = tk.Scrollbar(
            shell, orient="vertical", command=text.yview,
            bg=COLORS["panel"], troughcolor=COLORS["editor"],
            activebackground=COLORS["blue"], relief="flat", bd=0,
        )
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal = tk.Scrollbar(
            shell, orient="horizontal", command=text.xview,
            bg=COLORS["panel"], troughcolor=COLORS["editor"],
            activebackground=COLORS["blue"], relief="flat", bd=0,
        )
        horizontal.grid(row=1, column=0, sticky="ew")
        text.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        return text

    def _tab_button(self, parent, text, view):
        return tk.Button(
            parent, text=text, command=lambda: self._select_output_view(view),
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
            padx=13, pady=7, cursor="hand2",
        )

    def _select_output_view(self, view):
        views = {
            "records": self.records_view,
            "trace": self.trace_view,
            "rearranged": self.rearranged_view,
        }
        buttons = {
            "records": self.records_tab,
            "trace": self.trace_tab,
            "rearranged": self.rearranged_tab,
        }
        badges = {
            "records": f"{self.record_count} RECORDS",
            "trace": "SIMPLE TRACE",
            "rearranged": "REARRANGED SOURCE",
        }
        views[view].tkraise()
        self.output_view = view
        selected = {"bg": COLORS["blue"], "fg": "white",
                    "activebackground": COLORS["blue_hover"], "activeforeground": "white"}
        idle = {"bg": COLORS["panel_lighter"], "fg": COLORS["muted"],
                "activebackground": "#263756", "activeforeground": "white"}
        for key, button in buttons.items():
            button.configure(**(selected if key == view else idle))
        if hasattr(self, "record_badge"):
            self.record_badge.configure(text=badges[view])

    def _build_diagnostics(self):
        panel = tk.Frame(
            self, bg=COLORS["panel"], highlightthickness=1,
            highlightbackground=COLORS["border"],
        )
        panel.pack(fill="x", padx=24, pady=(14, 12))

        top = tk.Frame(panel, bg=COLORS["panel"])
        top.pack(fill="x", padx=15, pady=(10, 7))
        tk.Label(
            top, text="DIAGNOSTICS", font=("Segoe UI", 9, "bold"),
            fg=COLORS["text"], bg=COLORS["panel"],
        ).pack(side="left")
        self.diagnostic_summary = tk.Label(
            top, text="READY WHEN YOU ARE", font=("Segoe UI", 8, "bold"),
            fg=COLORS["muted"], bg=COLORS["panel"],
        )
        self.diagnostic_summary.pack(side="right")

        body = tk.Frame(panel, bg=COLORS["editor"])
        body.pack(fill="x", padx=10, pady=(0, 10))
        body.columnconfigure(0, weight=1)
        self.error_output = tk.Text(
            body, height=3, wrap="word", padx=12, pady=9,
            font=("Segoe UI", 9), bg=COLORS["editor"], fg=COLORS["muted"],
            relief="flat", bd=0, state="disabled",
        )
        self.error_output.grid(row=0, column=0, sticky="ew")
        scrollbar = tk.Scrollbar(
            body, orient="vertical", command=self.error_output.yview,
            bg=COLORS["panel"], troughcolor=COLORS["editor"],
            activebackground=COLORS["blue"], relief="flat", bd=0,
        )
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.error_output.configure(yscrollcommand=scrollbar.set)
        self._set_diagnostics("Enter source code, then assemble to see results.", "idle")

    def _build_footer(self):
        footer = tk.Frame(self, bg=COLORS["background"])
        footer.pack(fill="x", padx=24, pady=(0, 13))
        self._button(footer, "Copy H/T/E", self.copy_output).pack(side="left")
        self._button(footer, "Save object file", self.save_output).pack(side="left", padx=8)
        tk.Label(
            footer, text="CTRL+ENTER  ASSEMBLE     CTRL+O  OPEN     CTRL+S  SAVE",
            font=("Segoe UI", 8, "bold"), fg="#697994",
            bg=COLORS["background"],
        ).pack(side="right", pady=9)

    def _configure_editor_tags(self):
        self.source.tag_configure("label", foreground="#c2a2ff", font=("Consolas", 10, "bold"))
        self.source.tag_configure("opcode", foreground="#72c8f2", font=("Consolas", 10, "bold"))
        self.source.tag_configure("directive", foreground="#f2bc70", font=("Consolas", 10, "bold"))
        self.source.tag_configure("prefix", foreground=COLORS["mint"], font=("Consolas", 10, "bold"))
        self.source.tag_configure("literal", foreground=COLORS["mint"])
        self.source.tag_configure("comment", foreground="#70809a")

    def _bind_shortcuts(self):
        self.bind("<Control-o>", lambda _event: self.open_source())
        self.bind("<Control-s>", lambda _event: self.save_output())
        self.bind("<Control-Return>", lambda _event: self.assemble())
        self.bind("<F5>", lambda _event: self.assemble())
        self.source.bind("<Control-a>", self._select_all)

    def _select_all(self, _event):
        self.source.tag_add("sel", "1.0", "end-1c")
        return "break"

    def _source_scrolled(self, first, last):
        self.source_scrollbar.set(first, last)
        self.line_numbers.yview_moveto(first)

    def _scroll_source(self, *args):
        self.source.yview(*args)
        self.line_numbers.yview(*args)

    def _sync_line_scroll(self, _event):
        self.after_idle(lambda: self.line_numbers.yview_moveto(self.source.yview()[0]))

    def _source_modified(self, _event=None):
        if self.source.edit_modified():
            self.source.edit_modified(False)
            self._set_line_numbers()
            self._schedule_highlight()

    def _set_line_numbers(self):
        count = int(self.source.index("end-1c").split(".")[0])
        content = "\n".join(str(line) for line in range(1, count + 1))
        self.line_numbers.configure(state="normal")
        self.line_numbers.delete("1.0", "end")
        self.line_numbers.insert("1.0", content)
        self.line_numbers.configure(state="disabled")
        self.line_numbers.yview_moveto(self.source.yview()[0])

    def _schedule_highlight(self, _event=None):
        if self._highlight_job is not None:
            self.after_cancel(self._highlight_job)
        self._highlight_job = self.after(100, self._highlight_source)

    def _highlight_source(self):
        self._highlight_job = None
        for tag in ("label", "opcode", "directive", "prefix", "literal", "comment"):
            self.source.tag_remove(tag, "1.0", "end")

        directives = {"START", "END", "LTORG", "RESW", "RESB", "WORD", "BYTE"}
        for number, raw in enumerate(self.source.get("1.0", "end-1c").splitlines(), 1):
            row = f"{number}.0"
            if raw.lstrip().startswith("."):
                self.source.tag_add("comment", row, f"{number}.end")
                continue
            try:
                line = parse_line(number, raw)
            except (IndexError, ValueError):
                continue
            if line.label:
                self.source.tag_add("label", row, f"{number}.8")
            opcode_start = 8
            if line.prefix:
                self.source.tag_add("prefix", f"{number}.8", f"{number}.9")
                opcode_start = 9
            if line.opcode in directives:
                self.source.tag_add("directive", f"{number}.{opcode_start}", f"{number}.16")
            elif line.opcode in OPTABLE:
                self.source.tag_add("opcode", f"{number}.{opcode_start}", f"{number}.16")

            for match in re.finditer(r"=([CX]'.*?')", raw):
                self.source.tag_add("literal", f"{number}.{match.start()}",
                                    f"{number}.{match.end()}")
            if line.comment:
                comment_start = raw.find(line.comment, 16)
                if comment_start >= 0:
                    self.source.tag_add("comment", f"{number}.{comment_start}",
                                        f"{number}.end")

    def _load_startup_sample(self):
        sample = Path(__file__).resolve().with_name("TESTFW.txt")
        if sample.is_file():
            try:
                self._replace_source(sample.read_text(encoding="utf-8-sig"))
                self._set_status("SAMPLE LOADED", "idle")
                return
            except OSError:
                pass
        self._set_status("READY", "idle")

    def _replace_source(self, text):
        self.source.delete("1.0", "end")
        self.source.insert("1.0", text)
        self.source.edit_modified(False)
        self._set_line_numbers()
        self._schedule_highlight()

    def _set_status(self, text, tone):
        tones = {
            "idle": COLORS["muted"],
            "working": COLORS["blue"],
            "success": COLORS["mint"],
            "error": COLORS["red"],
            "warning": COLORS["amber"],
        }
        color = tones.get(tone, COLORS["muted"])
        self.status_label.configure(text=text.upper(), fg=color)
        self.status_dot.configure(fg=color)

    def _set_diagnostics(self, text, tone):
        tones = {
            "idle": (COLORS["muted"], COLORS["editor"]),
            "success": (COLORS["mint"], "#10251f"),
            "error": (COLORS["red"], "#2a1826"),
            "warning": (COLORS["amber"], "#2a241b"),
            "working": (COLORS["blue"], "#17243a"),
        }
        foreground, background = tones.get(tone, tones["idle"])
        self.error_output.configure(fg=foreground, bg=background)
        self.error_output.configure(state="normal")
        self.error_output.delete("1.0", "end")
        if text:
            self.error_output.insert("1.0", text)
        self.error_output.configure(state="disabled")
        summary = {
            "idle": "READY WHEN YOU ARE",
            "success": "ASSEMBLY SUCCESSFUL",
            "error": "ISSUES FOUND",
            "warning": "INPUT NEEDED",
            "working": "ASSEMBLING",
        }.get(tone, "DIAGNOSTICS")
        if tone == "error":
            count = len(text.splitlines())
            summary = f"{count} ISSUE{'S' if count != 1 else ''} FOUND"
        self.diagnostic_summary.configure(text=summary, fg=foreground)

    def _show_records(self, records):
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        lines = records.splitlines()
        for index, line in enumerate(lines):
            if index:
                self.output.insert("end", "\n")
            tag = "header" if line.startswith("H") else "end" if line.startswith("E") else "text"
            self.output.insert("end", line, tag)
        self.output.configure(state="disabled")
        self.record_count = len(lines)
        self._select_output_view("records")

    def _show_trace(self, result=None):
        lines = [
            "LINE  LOCCTR  SOURCE STATEMENT                         OBJECT CODE",
            "----  ------  ----------------------------------------  -----------",
        ]
        trace_lines = result.trace if result else ()
        row_pattern = re.compile(r"^\s*(\d+)\s+([0-9A-Fa-f]{6})\s{2}(.*)$")
        for raw in trace_lines:
            match = row_pattern.match(raw)
            if not match:
                continue
            line_number, locctr, statement_and_code = match.groups()
            statement = statement_and_code[:30].rstrip()
            object_code = statement_and_code[31:].strip()
            lines.append(
                f"{line_number:>4}  {locctr.upper()}  {statement:<40}  {object_code}"
            )

        errors = result.errors if result else ()
        if errors:
            lines.extend(("", "ERRORS"))
            lines.extend(errors)

        self.trace_output.configure(state="normal")
        self.trace_output.delete("1.0", "end")
        section_names = {lines[0], "ERRORS"}
        for index, line in enumerate(lines):
            if index:
                self.trace_output.insert("end", "\n")
            tag = "section" if line in section_names else (
                "error" if line.startswith("Error line ") else None
            )
            if tag:
                self.trace_output.insert("end", line, tag)
            else:
                self.trace_output.insert("end", line)
        self.trace_output.configure(state="disabled")

    def _show_rearranged(self, source):
        self.rearranged_output.configure(state="normal")
        self.rearranged_output.delete("1.0", "end")
        if source:
            self.rearranged_output.insert("1.0", source, "source")
        self.rearranged_output.configure(state="disabled")

    def open_source(self):
        path = filedialog.askopenfilename(
            parent=self, title="Open SIC/XE source",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            text = Path(path).read_text(encoding="utf-8-sig")
            self._replace_source(text)
            self._set_status(f"OPENED {Path(path).name}", "idle")
        except (OSError, UnicodeError) as exc:
            messagebox.showerror("Could not open source", str(exc), parent=self)

    def load_sample(self):
        sample = Path(__file__).resolve().with_name("TESTFW.txt")
        try:
            self._replace_source(sample.read_text(encoding="utf-8-sig"))
            self._set_status("TESTFW SAMPLE LOADED", "idle")
        except (OSError, UnicodeError) as exc:
            self._set_diagnostics(f"Could not load TESTFW.txt:\n{exc}", "error")
            self._set_status("SAMPLE LOAD FAILED", "error")

    def clear_all(self):
        self._replace_source("")
        self._show_trace()
        self._show_rearranged("")
        self._show_records("")
        self._set_diagnostics("Enter SIC/XE source code, then assemble.", "idle")
        self._set_status("EDITOR CLEARED", "idle")
        self.source.focus_set()

    def assemble(self):
        source_text = self.source.get("1.0", "end-1c")
        if not source_text.strip():
            self._show_records("")
            self._show_trace()
            self._show_rearranged("")
            self._set_diagnostics("Enter source code before assembling.", "warning")
            self._set_status("NO SOURCE CODE", "warning")
            self.source.focus_set()
            return

        self._show_records("")
        self._show_trace()
        self._show_rearranged("")
        self._set_diagnostics("Processing source and building object records...", "working")
        self._set_status("ASSEMBLING", "working")
        self.assemble_button.configure(state="disabled", text="Assembling...")
        self.update_idletasks()
        try:
            with TemporaryDirectory() as directory:
                work = Path(directory)
                result = assemble_source(
                    source_text,
                    rearranged=work / "rearranged.txt",
                    object_path=work / "object.txt",
                )
                rearranged_source = (work / "rearranged.txt").read_text()
            self._show_rearranged(rearranged_source)
            self._show_trace(result)
            self._show_records(result.hte_records)
            if result.errors:
                self._set_diagnostics("\n".join(result.errors), "error")
                self._set_status(f"FINISHED WITH {len(result.errors)} ISSUE(S)", "error")
            else:
                self._set_diagnostics("No errors. The object program is ready.", "success")
                self._set_status("ASSEMBLY COMPLETE", "success")
        except (OSError, ValueError, IndexError, KeyError, TypeError) as exc:
            self._set_diagnostics(f"Assembly could not be completed:\n{exc}", "error")
            self._set_status("ASSEMBLY FAILED", "error")
        finally:
            self.assemble_button.configure(state="normal", text="Assemble program")

    def copy_output(self):
        records = self.output.get("1.0", "end-1c")
        if not records:
            self._set_status("NO RECORDS TO COPY", "warning")
            return
        self.clipboard_clear()
        self.clipboard_append(records)
        self._set_status("OBJECT RECORDS COPIED", "success")

    def save_output(self):
        records = self.output.get("1.0", "end-1c")
        if not records:
            self._set_status("NO RECORDS TO SAVE", "warning")
            return
        path = filedialog.asksaveasfilename(
            parent=self, title="Save H/T/E object records",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
            initialfile="TESTFW_student_obj.txt",
        )
        if not path:
            return
        try:
            Path(path).write_text(records + "\n", encoding="utf-8")
            self._set_status(f"SAVED {Path(path).name}", "success")
        except OSError as exc:
            messagebox.showerror("Could not save object file", str(exc), parent=self)


def main():
    app = AssemblerGUI()
    app.mainloop()


if __name__ == "__main__":
    main()
