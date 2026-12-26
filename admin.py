from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from auth import Session, authenticate, can_manage_house, change_password, create_user, has_users
from database import DB_PATH, HOUSES, HOUSE_POSTS, init_db
from server import get_local_lan_ip, start_server
from services import (
    add_candidate,
    create_post,
    delete_candidate,
    delete_post,
    generate_otvc_batch,
    get_election_status,
    get_house_results,
    get_otvc_summary,
    get_post_id,
    get_post_results,
    list_candidates,
    list_kiosks,
    list_posts,
    register_kiosk,
    reset_election_data,
    set_election_status,
    set_kiosk_enabled,
    verify_ballot_integrity,
)
from ui_utils import (
    ACCENT_AMBER,
    ACCENT_BLUE,
    ACCENT_GREEN,
    ACCENT_RED,
    BG_CARD,
    BG_DARK,
    BG_INPUT,
    FG_MUTED,
    FG_PRIMARY,
    HOUSE_COLORS,
    Toast,
    apply_dark_theme,
    get_asset_path,
    load_bg_image,
    make_scrollable_frame,
    place_background,
)

BASE_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)


def _format_otvc_grid(codes: list[str], columns: int = 4) -> str:
    rows: list[str] = []
    for idx in range(0, len(codes), columns):
        rows.append("        ".join(codes[idx : idx + columns]))
    return "\n\n".join(rows)


class AdminPortalApp:
    def __init__(self, root: tk.Tk, db_path: Path | str = DB_PATH) -> None:
        self.root = root
        self.db_path = db_path
        init_db(self.db_path)
        apply_dark_theme(self.root)

        self.root.title("VoteMate Admin Portal")
        self.root.geometry("1080x740")
        self.root.minsize(920, 640)
        self.root.configure(bg=BG_DARK)

        icon_path = get_asset_path("icon2.ico")
        if icon_path.exists():
            try:
                self.root.iconbitmap(str(icon_path))
            except tk.TclError:
                pass
        self._bg_login = load_bg_image("image2.png")

        self.toast = Toast(self.root)
        self.session: Session | None = None
        self.status_btn: tk.Button | None = None
        self._server = None
        self._server_port: int | None = None
        self.container = tk.Frame(self.root, bg=BG_DARK)
        self.container.pack(fill=tk.BOTH, expand=True)

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._show_login()

    def _on_close(self) -> None:
        self._stop_server()
        self.root.destroy()

    def _stop_server(self) -> None:
        if self._server is not None:
            try:
                self._server.shutdown()
                self._server.server_close()
            except OSError:
                pass
            self._server = None
            self._server_port = None

    def _clear(self) -> None:
        for child in self.container.winfo_children():
            child.destroy()

    def _allowed_houses(self) -> list[str]:
        if not self.session:
            return []
        if self.session.role == "superadmin":
            return list(HOUSES)
        return [self.session.house] if self.session.house else []

    def _show_login(self) -> None:
        if not has_users(self.db_path):
            self._show_first_run_setup()
            return
        self._clear()
        self.session = None
        self.status_btn = None
        place_background(self.container, self._bg_login)

        card = tk.Frame(self.container, bg=BG_CARD, padx=40, pady=36)
        card.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        tk.Label(
            card,
            text="VoteMate Admin Login",
            font=("Segoe UI", 20, "bold"),
            bg=BG_CARD,
            fg=FG_PRIMARY,
        ).pack(pady=(0, 20))

        tk.Label(
            card,
            text="Username",
            font=("Segoe UI", 11),
            bg=BG_CARD,
            fg="#cbd5e1",
        ).pack(anchor=tk.W)
        username_var = tk.StringVar()
        user_entry = tk.Entry(card, textvariable=username_var, font=("Segoe UI", 12), width=28)
        user_entry.pack(fill=tk.X, ipady=4, pady=(4, 14))
        user_entry.focus_set()

        tk.Label(
            card,
            text="Password",
            font=("Segoe UI", 11),
            bg=BG_CARD,
            fg="#cbd5e1",
        ).pack(anchor=tk.W)
        password_var = tk.StringVar()
        pw_entry = tk.Entry(
            card,
            textvariable=password_var,
            font=("Segoe UI", 12),
            show="*",
            width=28,
        )
        pw_entry.pack(fill=tk.X, ipady=4, pady=(4, 8))

        error_label = tk.Label(card, text="", font=("Segoe UI", 10), bg=BG_CARD, fg="#f87171", height=1)
        error_label.pack(fill=tk.X, pady=(0, 12))

        def submit() -> None:
            session = authenticate(username_var.get(), password_var.get(), self.db_path)
            if session is None:
                error_label.config(text="Invalid username or password.")
                self.toast.show("Invalid username or password.", kind="warning")
                password_var.set("")
                return
            self.session = session
            self._show_dashboard()
            self.toast.show(f"Signed in as {session.username}.", kind="success")

        pw_entry.bind("<Return>", lambda _: submit())
        tk.Button(
            card,
            text="Sign In",
            font=("Segoe UI", 12, "bold"),
            bg=ACCENT_BLUE,
            fg="#ffffff",
            relief=tk.FLAT,
            pady=8,
            cursor="hand2",
            command=submit,
        ).pack(fill=tk.X)

    def _show_first_run_setup(self) -> None:
        self._clear()
        self.session = None
        self.status_btn = None
        place_background(self.container, self._bg_login)

        card = tk.Frame(self.container, bg=BG_CARD, padx=40, pady=34)
        card.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        tk.Label(
            card,
            text="First-Time Admin Setup",
            font=("Segoe UI", 20, "bold"),
            bg=BG_CARD,
            fg=FG_PRIMARY,
        ).pack(pady=(0, 6))
        tk.Label(
            card,
            text="Create your Super Admin account to get started.",
            font=("Segoe UI", 10),
            bg=BG_CARD,
            fg=FG_MUTED,
        ).pack(pady=(0, 18))

        username_var = tk.StringVar(value="admin")
        pw1_var = tk.StringVar()
        pw2_var = tk.StringVar()

        tk.Label(card, text="Username", font=("Segoe UI", 11), bg=BG_CARD, fg="#cbd5e1").pack(anchor=tk.W)
        u_entry = tk.Entry(card, textvariable=username_var, font=("Segoe UI", 12), width=28)
        u_entry.pack(fill=tk.X, ipady=4, pady=(4, 12))

        tk.Label(card, text="Password (min 4 chars)", font=("Segoe UI", 11), bg=BG_CARD, fg="#cbd5e1").pack(anchor=tk.W)
        p1_entry = tk.Entry(card, textvariable=pw1_var, font=("Segoe UI", 12), show="*", width=28)
        p1_entry.pack(fill=tk.X, ipady=4, pady=(4, 12))
        p1_entry.focus_set()

        tk.Label(card, text="Confirm Password", font=("Segoe UI", 11), bg=BG_CARD, fg="#cbd5e1").pack(anchor=tk.W)
        p2_entry = tk.Entry(card, textvariable=pw2_var, font=("Segoe UI", 12), show="*", width=28)
        p2_entry.pack(fill=tk.X, ipady=4, pady=(4, 8))

        err = tk.Label(card, text="", font=("Segoe UI", 10), bg=BG_CARD, fg="#f87171", height=1)
        err.pack(fill=tk.X, pady=(0, 12))

        def create_admin() -> None:
            uname = username_var.get().strip()
            pw1 = pw1_var.get()
            pw2 = pw2_var.get()
            if not uname:
                err.config(text="Username is required.")
                return
            if len(pw1) < 4:
                err.config(text="Password must be at least 4 characters.")
                return
            if pw1 != pw2:
                err.config(text="Passwords do not match.")
                return
            try:
                create_user(uname, pw1, "superadmin", db_path=self.db_path)
            except Exception as exc:
                err.config(text=str(exc))
                return
            session = authenticate(uname, pw1, self.db_path)
            if session is not None:
                self.session = session
                self._show_dashboard()
                self.toast.show(f"Admin account '{uname}' created!", kind="success")
            else:
                self._show_login()

        p2_entry.bind("<Return>", lambda _: create_admin())
        tk.Button(
            card,
            text="Create Admin Account",
            font=("Segoe UI", 12, "bold"),
            bg=ACCENT_GREEN,
            fg="#ffffff",
            relief=tk.FLAT,
            pady=8,
            cursor="hand2",
            command=create_admin,
        ).pack(fill=tk.X)

    def _show_dashboard(self) -> None:
        self._clear()
        if not self.session:
            self._show_login()
            return

        header = tk.Frame(self.container, bg=BG_CARD, padx=20, pady=12)
        header.pack(fill=tk.X)

        role_text = (
            "Super Admin"
            if self.session.role == "superadmin"
            else f"{(self.session.house or '').capitalize()} House Admin"
        )
        tk.Label(
            header,
            text=f"VoteMate Admin — {self.session.username} ({role_text})",
            font=("Segoe UI", 14, "bold"),
            bg=BG_CARD,
            fg=FG_PRIMARY,
        ).pack(side=tk.LEFT)

        tk.Button(
            header,
            text="Logout",
            font=("Segoe UI", 10),
            bg="#475569",
            fg="#ffffff",
            relief=tk.FLAT,
            padx=12,
            pady=5,
            cursor="hand2",
            command=self._show_login,
        ).pack(side=tk.RIGHT)

        tk.Button(
            header,
            text="Launch Kiosk",
            font=("Segoe UI", 10, "bold"),
            bg=ACCENT_GREEN,
            fg="#ffffff",
            relief=tk.FLAT,
            padx=12,
            pady=5,
            cursor="hand2",
            command=self._launch_kiosk,
        ).pack(side=tk.RIGHT, padx=(0, 8))

        if self.session.role == "superadmin":
            self.status_btn = tk.Button(
                header,
                text="",
                font=("Segoe UI", 10, "bold"),
                relief=tk.FLAT,
                padx=12,
                pady=5,
                cursor="hand2",
                command=self._toggle_election_status,
            )
            self.status_btn.pack(side=tk.RIGHT, padx=(0, 8))
            self._refresh_status_button()

        notebook = ttk.Notebook(self.container)
        notebook.pack(fill=tk.BOTH, expand=True, padx=16, pady=16)

        self._build_candidates_tab(notebook)
        self._build_otvc_tab(notebook)
        self._build_results_tab(notebook)
        if self.session.role == "superadmin":
            self._build_posts_tab(notebook)
            self._build_kiosks_tab(notebook)
        self._build_settings_tab(notebook)

    def _refresh_status_button(self) -> None:
        if self.status_btn is None or not self.status_btn.winfo_exists():
            return
        status = get_election_status(self.db_path)
        if status == "open":
            self.status_btn.config(text="Election: OPEN (Click to Close)", bg=ACCENT_AMBER, fg="#111827")
        else:
            self.status_btn.config(text="Election: CLOSED (Click to Open)", bg=ACCENT_RED, fg="#ffffff")

    def _toggle_election_status(self) -> None:
        current = get_election_status(self.db_path)
        target = "closed" if current == "open" else "open"
        set_election_status(target, self.db_path)
        self._refresh_status_button()
        self.toast.show(f"Election is now {target.upper()}.", kind="info")

    def _launch_kiosk(self) -> None:
        if getattr(sys, "frozen", False):
            exe_path = BASE_DIR / "VoteMateKiosk.exe"
            if not exe_path.exists():
                self.toast.show("VoteMateKiosk.exe not found in app folder.", kind="error", duration_ms=3500)
                return
            subprocess.Popen([str(exe_path)], cwd=str(BASE_DIR))
        else:
            kiosk_path = BASE_DIR / "voting.py"
            if not kiosk_path.exists():
                self.toast.show("voting.py was not found.", kind="error", duration_ms=3500)
                return
            subprocess.Popen([sys.executable, str(kiosk_path)], cwd=str(BASE_DIR))
        self.toast.show("Voting kiosk launched.", kind="success")

    def _make_house_badge(self, parent: tk.Widget, house: str) -> tk.Label:
        bg, fg = HOUSE_COLORS.get(house, ("#334155", FG_PRIMARY))
        return tk.Label(
            parent,
            text=f"{house.capitalize()} House",
            font=("Segoe UI", 10, "bold"),
            bg=bg,
            fg=fg,
            padx=12,
            pady=4,
        )

    def _build_candidates_tab(self, notebook: ttk.Notebook) -> None:
        tab = tk.Frame(notebook, bg=BG_DARK, padx=16, pady=16)
        notebook.add(tab, text="House Candidates")

        houses = self._allowed_houses()
        house_var = tk.StringVar(value=houses[0])
        post_var = tk.StringVar(value=HOUSE_POSTS[0])
        name_var = tk.StringVar()

        controls = tk.Frame(tab, bg=BG_CARD, padx=14, pady=12)
        controls.pack(fill=tk.X, pady=(0, 12))

        badge = self._make_house_badge(controls, house_var.get())
        badge.pack(side=tk.LEFT, padx=(0, 12))

        tk.Label(controls, text="House:", bg=BG_CARD, fg="#e2e8f0").pack(side=tk.LEFT)
        tk.OptionMenu(controls, house_var, *houses, command=lambda _: refresh()).pack(side=tk.LEFT, padx=(4, 12))

        tk.Label(controls, text="Post:", bg=BG_CARD, fg="#e2e8f0").pack(side=tk.LEFT)
        tk.OptionMenu(controls, post_var, *HOUSE_POSTS, command=lambda _: refresh()).pack(side=tk.LEFT, padx=(4, 12))

        tk.Label(controls, text="Name:", bg=BG_CARD, fg="#e2e8f0").pack(side=tk.LEFT)
        name_entry = tk.Entry(controls, textvariable=name_var, width=22)
        name_entry.pack(side=tk.LEFT, padx=(4, 10))

        tree = ttk.Treeview(tab, columns=("id", "name"), show="headings", height=14)
        tree.heading("id", text="ID")
        tree.heading("name", text="Candidate Name")
        tree.column("id", width=80, anchor=tk.CENTER)
        tree.column("name", width=440, anchor=tk.W)
        tree.pack(fill=tk.BOTH, expand=True)

        def refresh() -> None:
            house = house_var.get()
            bg, fg = HOUSE_COLORS.get(house, ("#334155", FG_PRIMARY))
            badge.config(text=f"{house.capitalize()} House", bg=bg, fg=fg)
            for item in tree.get_children():
                tree.delete(item)
            post_id = get_post_id(post_var.get(), self.db_path)
            if post_id is None:
                return
            for cand in list_candidates(post_id, house, self.db_path):
                tree.insert("", tk.END, values=(cand["id"], cand["name"]))

        def add_action() -> None:
            if not self.session or not can_manage_house(self.session, house_var.get()):
                self.toast.show("Not authorized for this house.", kind="error")
                return
            post_id = get_post_id(post_var.get(), self.db_path)
            if post_id is None:
                return
            try:
                add_candidate(post_id, name_var.get(), house_var.get(), self.db_path)
            except Exception as exc:
                self.toast.show(str(exc), kind="warning")
                return
            name_var.set("")
            refresh()
            self.toast.show("Candidate added.", kind="success")

        def delete_action() -> None:
            selected = tree.focus()
            if not selected:
                self.toast.show("Select a candidate first.", kind="warning")
                return
            values = tree.item(selected, "values")
            if not values:
                return
            if not messagebox.askyesno(
                "Delete Candidate",
                f"Delete candidate '{values[1]}'?",
                parent=self.root,
            ):
                return
            delete_candidate(int(values[0]), self.db_path)
            refresh()
            self.toast.show("Candidate deleted.", kind="info")

        name_entry.bind("<Return>", lambda _: add_action())
        tk.Button(controls, text="Add", bg=ACCENT_BLUE, fg="#ffffff", relief=tk.FLAT, cursor="hand2", command=add_action).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        tk.Button(
            controls,
            text="Delete Selected",
            bg=ACCENT_RED,
            fg="#ffffff",
            relief=tk.FLAT,
            cursor="hand2",
            command=delete_action,
        ).pack(side=tk.LEFT)
        refresh()

    def _build_otvc_tab(self, notebook: ttk.Notebook) -> None:
        tab = tk.Frame(notebook, bg=BG_DARK, padx=16, pady=16)
        notebook.add(tab, text="OTVC Codes")

        houses = self._allowed_houses()
        house_var = tk.StringVar(value=houses[0])
        count_var = tk.StringVar(value="10")
        replace_var = tk.BooleanVar(value=False)
        grid_var = tk.BooleanVar(value=True)
        last_codes: list[str] = []

        form = tk.Frame(tab, bg=BG_CARD, padx=16, pady=12)
        form.pack(fill=tk.X, pady=(0, 8))

        badge = self._make_house_badge(form, house_var.get())
        badge.pack(side=tk.LEFT, padx=(0, 12))

        tk.Label(form, text="House:", bg=BG_CARD, fg="#e2e8f0").pack(side=tk.LEFT)
        tk.OptionMenu(form, house_var, *houses, command=lambda _: refresh_summary()).pack(side=tk.LEFT, padx=(4, 12))

        tk.Label(form, text="Count (1-500):", bg=BG_CARD, fg="#e2e8f0").pack(side=tk.LEFT)
        tk.Entry(form, textvariable=count_var, width=7).pack(side=tk.LEFT, padx=(4, 12))

        tk.Checkbutton(
            form,
            text="Replace existing",
            variable=replace_var,
            bg=BG_CARD,
            fg="#e2e8f0",
            selectcolor=BG_DARK,
            activebackground=BG_CARD,
        ).pack(side=tk.LEFT, padx=(0, 10))

        tk.Checkbutton(
            form,
            text="4-column printable",
            variable=grid_var,
            bg=BG_CARD,
            fg="#e2e8f0",
            selectcolor=BG_DARK,
            activebackground=BG_CARD,
        ).pack(side=tk.LEFT, padx=(0, 12))

        summary_label = tk.Label(tab, text="", font=("Segoe UI", 10, "bold"), bg=BG_DARK, fg=FG_MUTED, anchor=tk.W)
        summary_label.pack(fill=tk.X, pady=(0, 8))

        output = tk.Text(tab, height=15, font=("Consolas", 11), bg=BG_CARD, fg=FG_PRIMARY, padx=12, pady=10)
        output.pack(fill=tk.BOTH, expand=True)

        def refresh_summary() -> None:
            house = house_var.get()
            bg, fg = HOUSE_COLORS.get(house, ("#334155", FG_PRIMARY))
            badge.config(text=f"{house.capitalize()} House", bg=bg, fg=fg)
            s = get_otvc_summary(house, self.db_path)
            summary_label.config(
                text=f"Issued: {s['issued']}    |    Used: {s['used']}    |    Remaining: {s['remaining']}"
            )

        def copy_action() -> None:
            content = output.get("1.0", tk.END).strip()
            if not content:
                self.toast.show("No codes to copy.", kind="warning")
                return
            self.root.clipboard_clear()
            self.root.clipboard_append(content)
            self.toast.show("Codes copied to clipboard.", kind="success")

        def generate_action() -> None:
            nonlocal last_codes
            house = house_var.get()
            if not self.session or not can_manage_house(self.session, house):
                self.toast.show("Not authorized for this house.", kind="error")
                return
            if replace_var.get():
                existing = get_otvc_summary(house, self.db_path)["issued"]
                if existing > 0 and not messagebox.askyesno(
                    "Overwrite Codes",
                    f"This will replace all {existing} existing codes for {house.capitalize()} House. Continue?",
                    parent=self.root,
                ):
                    return
            try:
                count = int(count_var.get())
                codes = generate_otvc_batch(
                    house,
                    count,
                    replace_existing=replace_var.get(),
                    db_path=self.db_path,
                )
            except Exception as exc:
                self.toast.show(str(exc), kind="warning")
                return
            last_codes = codes
            rendered = _format_otvc_grid(codes) if grid_var.get() else "\n".join(codes)
            output.delete("1.0", tk.END)
            output.insert(tk.END, rendered)
            refresh_summary()
            self.toast.show(f"Generated {len(codes)} codes for {house.capitalize()} House.", kind="success")

            save_path = filedialog.asksaveasfilename(
                parent=self.root,
                title="Save OTVC Codes",
                defaultextension=".txt",
                initialfile=f"code_for_{house}.txt",
                filetypes=[("Text Files", "*.txt")],
            )
            if save_path:
                Path(save_path).write_text(rendered + "\n", encoding="utf-8")
                self.toast.show("Codes exported to file.", kind="success")

        tk.Button(
            form,
            text="Generate & Export",
            bg=ACCENT_BLUE,
            fg="#ffffff",
            relief=tk.FLAT,
            cursor="hand2",
            command=generate_action,
        ).pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(
            form,
            text="Copy",
            bg="#475569",
            fg="#ffffff",
            relief=tk.FLAT,
            cursor="hand2",
            command=copy_action,
        ).pack(side=tk.LEFT)
        refresh_summary()

    def _build_results_tab(self, notebook: ttk.Notebook) -> None:
        tab = tk.Frame(notebook, bg=BG_DARK, padx=16, pady=16)
        notebook.add(tab, text="Results")

        houses = self._allowed_houses()
        house_var = tk.StringVar(value=houses[0])

        top = tk.Frame(tab, bg=BG_CARD, padx=14, pady=10)
        top.pack(fill=tk.X, pady=(0, 12))

        badge = self._make_house_badge(top, house_var.get())
        badge.pack(side=tk.LEFT, padx=(0, 12))

        tk.Label(top, text="House:", bg=BG_CARD, fg="#e2e8f0").pack(side=tk.LEFT)
        tk.OptionMenu(top, house_var, *houses, command=lambda _: refresh(show_toast=False)).pack(side=tk.LEFT, padx=(4, 14))
        turnout_label = tk.Label(top, text="", bg=BG_CARD, fg="#facc15", font=("Segoe UI", 11, "bold"))
        turnout_label.pack(side=tk.LEFT, padx=(10, 0))

        scroll_wrapper, body = make_scrollable_frame(tab, bg=BG_DARK)
        scroll_wrapper.pack(fill=tk.BOTH, expand=True)

        def render_post_section(title: str, entries: list[dict], bar_color: str) -> None:
            section = tk.LabelFrame(
                body,
                text=title,
                font=("Segoe UI", 12, "bold"),
                bg=BG_CARD,
                fg=FG_PRIMARY,
                padx=16,
                pady=12,
            )
            section.pack(fill=tk.X, pady=8, padx=4)
            if not entries:
                tk.Label(section, text="No candidates configured.", bg=BG_CARD, fg=FG_MUTED).pack(anchor=tk.W)
                return
            total = sum(e["votes"] for e in entries)
            max_votes = max((e["votes"] for e in entries), default=0)
            for entry in entries:
                pct = (entry["votes"] / total * 100) if total > 0 else 0.0
                row = tk.Frame(section, bg=BG_CARD)
                row.pack(fill=tk.X, pady=5)
                leader = " (Leader)" if max_votes > 0 and entry["votes"] == max_votes else ""
                tk.Label(
                    row,
                    text=f"{entry['name']}{leader}",
                    font=("Segoe UI", 10, "bold" if leader else "normal"),
                    bg=BG_CARD,
                    fg=FG_PRIMARY,
                    width=28,
                    anchor=tk.W,
                ).pack(side=tk.LEFT)
                bar_bg = tk.Canvas(row, height=18, bg=BG_INPUT, highlightthickness=0)
                bar_bg.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=10)
                bar_bg.update_idletasks()
                bar_width = max(int(360 * (pct / 100)), 0)
                if bar_width > 0:
                    bar_bg.create_rectangle(0, 0, bar_width, 18, fill=bar_color, width=0)
                tk.Label(
                    row,
                    text=f"{entry['votes']} votes ({pct:.1f}%)",
                    font=("Consolas", 10),
                    bg=BG_CARD,
                    fg=FG_MUTED,
                    width=18,
                    anchor=tk.E,
                ).pack(side=tk.RIGHT)

        def refresh(show_toast: bool = True) -> None:
            house = house_var.get()
            bg, fg = HOUSE_COLORS.get(house, (ACCENT_BLUE, FG_PRIMARY))
            badge.config(text=f"{house.capitalize()} House", bg=bg, fg=fg)
            for child in body.winfo_children():
                child.destroy()

            data = get_house_results(house, self.db_path)
            turnout_label.config(text=f"Turnout: {data['turnout']} / {data['issued_codes']} codes used")

            for post_name, entries in data["posts"].items():
                render_post_section(f"{house.capitalize()} — {post_name}", entries, bg)

            for post in list_posts(include_house_posts=False, db_path=self.db_path):
                pdata = get_post_results(post["id"], self.db_path)
                render_post_section(
                    f"{pdata['name']} (School-Wide, Total: {pdata['total_votes']})",
                    pdata["candidates"],
                    ACCENT_BLUE,
                )
            if show_toast:
                self.toast.show("Results refreshed.", kind="info")

        tk.Button(
            top,
            text="Refresh",
            bg=ACCENT_BLUE,
            fg="#ffffff",
            relief=tk.FLAT,
            cursor="hand2",
            command=lambda: refresh(show_toast=True),
        ).pack(side=tk.RIGHT)
        refresh(show_toast=False)


    def _build_posts_tab(self, notebook: ttk.Notebook) -> None:
        tab = tk.Frame(notebook, bg=BG_DARK, padx=16, pady=16)
        notebook.add(tab, text="Custom Posts")

        post_name_var = tk.StringVar()
        cand_name_var = tk.StringVar()

        top = tk.Frame(tab, bg=BG_CARD, padx=14, pady=10)
        top.pack(fill=tk.X, pady=(0, 12))

        tk.Label(top, text="New Post:", bg=BG_CARD, fg="#e2e8f0").pack(side=tk.LEFT)
        post_entry = tk.Entry(top, textvariable=post_name_var, width=22)
        post_entry.pack(side=tk.LEFT, padx=(4, 8))

        posts_tree = ttk.Treeview(tab, columns=("id", "name"), show="headings", height=6)
        posts_tree.heading("id", text="ID")
        posts_tree.heading("name", text="Post Name")
        posts_tree.column("id", width=70, anchor=tk.CENTER)
        posts_tree.column("name", width=360, anchor=tk.W)
        posts_tree.pack(fill=tk.X, pady=(0, 10))

        cand_bar = tk.Frame(tab, bg=BG_CARD, padx=14, pady=10)
        cand_bar.pack(fill=tk.X, pady=(0, 8))
        tk.Label(cand_bar, text="Candidate for selected post:", bg=BG_CARD, fg="#e2e8f0").pack(side=tk.LEFT)
        cand_entry = tk.Entry(cand_bar, textvariable=cand_name_var, width=22)
        cand_entry.pack(side=tk.LEFT, padx=(4, 8))

        cands_tree = ttk.Treeview(tab, columns=("id", "name"), show="headings", height=8)
        cands_tree.heading("id", text="ID")
        cands_tree.heading("name", text="Candidate Name")
        cands_tree.column("id", width=70, anchor=tk.CENTER)
        cands_tree.column("name", width=360, anchor=tk.W)
        cands_tree.pack(fill=tk.BOTH, expand=True)

        def refresh_posts() -> None:
            for item in posts_tree.get_children():
                posts_tree.delete(item)
            for post in list_posts(include_house_posts=False, db_path=self.db_path):
                posts_tree.insert("", tk.END, values=(post["id"], post["name"]))
            refresh_cands()

        def refresh_cands() -> None:
            for item in cands_tree.get_children():
                cands_tree.delete(item)
            selected = posts_tree.focus()
            if not selected:
                return
            post_id = int(posts_tree.item(selected, "values")[0])
            for cand in list_candidates(post_id, None, self.db_path):
                cands_tree.insert("", tk.END, values=(cand["id"], cand["name"]))

        posts_tree.bind("<<TreeviewSelect>>", lambda _: refresh_cands())

        def add_post_action() -> None:
            try:
                create_post(post_name_var.get(), is_house_post=False, db_path=self.db_path)
            except Exception as exc:
                self.toast.show(str(exc), kind="warning")
                return
            post_name_var.set("")
            refresh_posts()
            self.toast.show("Custom post created.", kind="success")

        def del_post_action() -> None:
            selected = posts_tree.focus()
            if not selected:
                self.toast.show("Select a post first.", kind="warning")
                return
            values = posts_tree.item(selected, "values")
            if not messagebox.askyesno(
                "Delete Post",
                f"Delete post '{values[1]}' and all its candidates and votes?",
                parent=self.root,
            ):
                return
            delete_post(int(values[0]), self.db_path)
            refresh_posts()
            self.toast.show("Post deleted.", kind="info")

        def add_cand_action() -> None:
            selected = posts_tree.focus()
            if not selected:
                self.toast.show("Please select a post first.", kind="warning")
                return
            post_id = int(posts_tree.item(selected, "values")[0])
            try:
                add_candidate(post_id, cand_name_var.get(), None, self.db_path)
            except Exception as exc:
                self.toast.show(str(exc), kind="warning")
                return
            cand_name_var.set("")
            refresh_cands()
            self.toast.show("Candidate added.", kind="success")

        def del_cand_action() -> None:
            selected = cands_tree.focus()
            if not selected:
                self.toast.show("Select a candidate first.", kind="warning")
                return
            values = cands_tree.item(selected, "values")
            if not messagebox.askyesno(
                "Delete Candidate",
                f"Delete candidate '{values[1]}'?",
                parent=self.root,
            ):
                return
            delete_candidate(int(values[0]), self.db_path)
            refresh_cands()
            self.toast.show("Candidate deleted.", kind="info")

        post_entry.bind("<Return>", lambda _: add_post_action())
        cand_entry.bind("<Return>", lambda _: add_cand_action())
        tk.Button(top, text="Add Post", bg=ACCENT_BLUE, fg="#ffffff", relief=tk.FLAT, cursor="hand2", command=add_post_action).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        tk.Button(top, text="Delete Selected", bg=ACCENT_RED, fg="#ffffff", relief=tk.FLAT, cursor="hand2", command=del_post_action).pack(
            side=tk.LEFT
        )
        tk.Button(cand_bar, text="Add Candidate", bg=ACCENT_BLUE, fg="#ffffff", relief=tk.FLAT, cursor="hand2", command=add_cand_action).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        tk.Button(cand_bar, text="Delete Selected", bg=ACCENT_RED, fg="#ffffff", relief=tk.FLAT, cursor="hand2", command=del_cand_action).pack(
            side=tk.LEFT
        )
        refresh_posts()

    def _build_kiosks_tab(self, notebook: ttk.Notebook) -> None:
        tab = tk.Frame(notebook, bg=BG_DARK, padx=16, pady=16)
        notebook.add(tab, text="Kiosks & Server")

        server_frame = tk.LabelFrame(
            tab,
            text="LAN Server Control",
            font=("Segoe UI", 12, "bold"),
            bg=BG_CARD,
            fg=FG_PRIMARY,
            padx=14,
            pady=12,
        )
        server_frame.pack(fill=tk.X, pady=(0, 12))

        port_var = tk.StringVar(value="8080")
        lan_url_var = tk.StringVar(value="")
        server_status_label = tk.Label(
            server_frame,
            text="",
            font=("Segoe UI", 10, "bold"),
            bg=BG_CARD,
            fg=FG_MUTED,
        )

        def refresh_server_label() -> None:
            if self._server is not None:
                url = f"http://{get_local_lan_ip()}:{self._server_port}"
                lan_url_var.set(url)
                server_status_label.config(text=f"Running — {url}", fg="#4ade80")
            else:
                lan_url_var.set("")
                server_status_label.config(text="Stopped", fg=FG_MUTED)

        def copy_url() -> None:
            url = lan_url_var.get()
            if not url:
                self.toast.show("Start the server first to copy its URL.", kind="warning")
                return
            self.root.clipboard_clear()
            self.root.clipboard_append(url)
            self.toast.show(f"Copied {url}", kind="success")

        def start_srv() -> None:
            if self._server is not None:
                self.toast.show("Server is already running.", kind="info")
                return
            try:
                port = int(port_var.get())
                server, _thread = start_server("0.0.0.0", port, self.db_path)
            except Exception as exc:
                self.toast.show(str(exc), kind="error")
                return
            self._server = server
            self._server_port = port
            refresh_server_label()
            self.toast.show(f"LAN server started on port {port}.", kind="success")

        def stop_srv() -> None:
            self._stop_server()
            refresh_server_label()
            self.toast.show("LAN server stopped.", kind="info")

        tk.Label(server_frame, text="Port:", bg=BG_CARD, fg="#e2e8f0").pack(side=tk.LEFT)
        tk.Entry(server_frame, textvariable=port_var, width=8).pack(side=tk.LEFT, padx=(4, 10))
        tk.Button(server_frame, text="Start Server", bg=ACCENT_GREEN, fg="#ffffff", relief=tk.FLAT, cursor="hand2", command=start_srv).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        tk.Button(server_frame, text="Stop Server", bg=ACCENT_RED, fg="#ffffff", relief=tk.FLAT, cursor="hand2", command=stop_srv).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        tk.Button(server_frame, text="Copy URL", bg="#475569", fg="#ffffff", relief=tk.FLAT, cursor="hand2", command=copy_url).pack(
            side=tk.LEFT, padx=(0, 12)
        )
        server_status_label.pack(side=tk.LEFT)
        refresh_server_label()

        integrity_frame = tk.LabelFrame(
            tab,
            text="Ballot Tamper-Evidence Check",
            font=("Segoe UI", 12, "bold"),
            bg=BG_CARD,
            fg=FG_PRIMARY,
            padx=14,
            pady=10,
        )
        integrity_frame.pack(fill=tk.X, pady=(0, 12))

        integrity_label = tk.Label(integrity_frame, text="Not checked yet.", bg=BG_CARD, fg=FG_MUTED, font=("Segoe UI", 10))

        def check_integrity() -> None:
            ok, message = verify_ballot_integrity(self.db_path)
            integrity_label.config(text=message, fg="#4ade80" if ok else "#f87171")
            self.toast.show(message, kind="success" if ok else "error", duration_ms=3500)

        tk.Button(
            integrity_frame,
            text="Verify Ballot Integrity",
            bg=ACCENT_BLUE,
            fg="#ffffff",
            relief=tk.FLAT,
            cursor="hand2",
            command=check_integrity,
        ).pack(side=tk.LEFT, padx=(0, 12))
        integrity_label.pack(side=tk.LEFT)

        reg_frame = tk.Frame(tab, bg=BG_CARD, padx=14, pady=10)
        reg_frame.pack(fill=tk.X, pady=(0, 10))

        kiosk_id_var = tk.StringVar()
        kiosk_pw_var = tk.StringVar()
        tk.Label(reg_frame, text="Booth ID:", bg=BG_CARD, fg="#e2e8f0").pack(side=tk.LEFT)
        tk.Entry(reg_frame, textvariable=kiosk_id_var, width=16).pack(side=tk.LEFT, padx=(4, 10))
        tk.Label(reg_frame, text="Password:", bg=BG_CARD, fg="#e2e8f0").pack(side=tk.LEFT)
        tk.Entry(reg_frame, textvariable=kiosk_pw_var, show="*", width=16).pack(side=tk.LEFT, padx=(4, 10))

        tree = ttk.Treeview(tab, columns=("id", "enabled", "state", "last_seen"), show="headings", height=10)
        tree.heading("id", text="Booth ID")
        tree.heading("enabled", text="Enabled")
        tree.heading("state", text="Session State")
        tree.heading("last_seen", text="Last Seen")
        tree.column("id", width=180, anchor=tk.W)
        tree.column("enabled", width=100, anchor=tk.CENTER)
        tree.column("state", width=130, anchor=tk.CENTER)
        tree.column("last_seen", width=220, anchor=tk.W)
        tree.pack(fill=tk.BOTH, expand=True)

        def refresh_kiosks() -> None:
            for item in tree.get_children():
                tree.delete(item)
            for row in list_kiosks(self.db_path):
                tree.insert(
                    "",
                    tk.END,
                    values=(
                        row["kiosk_id"],
                        "Yes" if row["enabled"] else "Revoked",
                        row["state"],
                        row["last_seen"] or "Never",
                    ),
                )

        def add_kiosk_action() -> None:
            try:
                register_kiosk(kiosk_id_var.get(), kiosk_pw_var.get(), self.db_path)
            except ValueError as exc:
                self.toast.show(str(exc), kind="warning")
                return
            kiosk_id_var.set("")
            kiosk_pw_var.set("")
            refresh_kiosks()
            self.toast.show("Booth registered.", kind="success")

        def toggle_kiosk_action() -> None:
            selected = tree.focus()
            if not selected:
                self.toast.show("Select a booth first.", kind="warning")
                return
            values = tree.item(selected, "values")
            currently_enabled = values[1] == "Yes"
            set_kiosk_enabled(values[0], not currently_enabled, self.db_path)
            refresh_kiosks()
            self.toast.show(
                f"Booth '{values[0]}' {'revoked' if currently_enabled else 'enabled'}.",
                kind="info",
            )

        tk.Button(reg_frame, text="Register Booth", bg=ACCENT_BLUE, fg="#ffffff", relief=tk.FLAT, cursor="hand2", command=add_kiosk_action).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        tk.Button(reg_frame, text="Enable / Revoke", bg=ACCENT_AMBER, fg="#111827", relief=tk.FLAT, cursor="hand2", command=toggle_kiosk_action).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        tk.Button(reg_frame, text="Refresh", bg="#475569", fg="#ffffff", relief=tk.FLAT, cursor="hand2", command=refresh_kiosks).pack(
            side=tk.LEFT
        )
        refresh_kiosks()

    def _build_settings_tab(self, notebook: ttk.Notebook) -> None:
        tab = tk.Frame(notebook, bg=BG_DARK, padx=16, pady=16)
        notebook.add(tab, text="Settings")

        pw_frame = tk.LabelFrame(
            tab,
            text="Change Password",
            font=("Segoe UI", 12, "bold"),
            bg=BG_CARD,
            fg=FG_PRIMARY,
            padx=16,
            pady=14,
        )
        pw_frame.pack(fill=tk.X, pady=(0, 16))

        old_pw = tk.StringVar()
        new_pw = tk.StringVar()

        tk.Label(pw_frame, text="Current Password:", bg=BG_CARD, fg="#e2e8f0").grid(row=0, column=0, sticky=tk.W, pady=4)
        tk.Entry(pw_frame, textvariable=old_pw, show="*", width=26).grid(row=0, column=1, padx=8, pady=4)
        tk.Label(pw_frame, text="New Password:", bg=BG_CARD, fg="#e2e8f0").grid(row=1, column=0, sticky=tk.W, pady=4)
        tk.Entry(pw_frame, textvariable=new_pw, show="*", width=26).grid(row=1, column=1, padx=8, pady=4)

        def update_pw() -> None:
            if not self.session:
                return
            try:
                ok = change_password(self.session, old_pw.get(), new_pw.get(), self.db_path)
            except ValueError as exc:
                self.toast.show(str(exc), kind="warning")
                return
            if not ok:
                self.toast.show("Current password is incorrect.", kind="error")
                return

            self._show_login()
            self.toast.show("Password changed. Please sign in again.", kind="success")

        tk.Button(pw_frame, text="Update Password", bg=ACCENT_BLUE, fg="#ffffff", relief=tk.FLAT, cursor="hand2", command=update_pw).grid(
            row=2, column=1, sticky=tk.W, padx=8, pady=8
        )

        if self.session and self.session.role == "superadmin":
            reset_frame = tk.LabelFrame(
                tab,
                text="Election Controls",
                font=("Segoe UI", 12, "bold"),
                bg=BG_CARD,
                fg=FG_PRIMARY,
                padx=16,
                pady=14,
            )
            reset_frame.pack(fill=tk.X)

            def reset_action() -> None:
                if not messagebox.askyesno(
                    "Reset Election",
                    "This clears all cast ballots and marks all OTVC codes unused. Continue?",
                    parent=self.root,
                ):
                    return
                if not messagebox.askyesno(
                    "Confirm Reset",
                    "Are you absolutely sure you want to reset election data?",
                    parent=self.root,
                ):
                    return
                reset_election_data(self.db_path)
                self._refresh_status_button()
                self.toast.show("All ballots have been cleared.", kind="success")

            tk.Button(
                reset_frame,
                text="Reset Election Data",
                bg=ACCENT_RED,
                fg="#ffffff",
                relief=tk.FLAT,
                cursor="hand2",
                command=reset_action,
            ).pack(anchor=tk.W)


def main() -> None:
    root = tk.Tk()
    AdminPortalApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
