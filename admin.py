from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from auth import Session, authenticate, can_manage_house, change_password
from database import DB_PATH, HOUSES, HOUSE_POSTS, init_db
from services import (
    add_candidate,
    create_post,
    delete_candidate,
    delete_post,
    generate_otvc_batch,
    get_house_results,
    get_post_id,
    get_post_results,
    list_candidates,
    list_posts,
    reset_election_data,
)

BASE_DIR = Path(__file__).resolve().parent


class AdminPortalApp:
    def __init__(self, root: tk.Tk, db_path: Path | str = DB_PATH) -> None:
        self.root = root
        self.db_path = db_path
        init_db(self.db_path)

        self.root.title("VoteMate Admin Portal")
        self.root.geometry("1040x720")
        self.root.minsize(900, 640)
        self.root.configure(bg="#0f172a")

        icon_path = BASE_DIR / "icon2.ico"
        if icon_path.exists():
            try:
                self.root.iconbitmap(str(icon_path))
            except tk.TclError:
                pass

        self.session: Session | None = None
        self.container = tk.Frame(self.root, bg="#0f172a")
        self.container.pack(fill=tk.BOTH, expand=True)

        self._show_login()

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
        self._clear()
        self.session = None

        card = tk.Frame(self.container, bg="#1e293b", padx=40, pady=36)
        card.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        tk.Label(
            card,
            text="VoteMate Admin Login",
            font=("Segoe UI", 20, "bold"),
            bg="#1e293b",
            fg="#f8fafc",
        ).pack(pady=(0, 20))

        tk.Label(
            card,
            text="Username",
            font=("Segoe UI", 11),
            bg="#1e293b",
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
            bg="#1e293b",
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
        pw_entry.pack(fill=tk.X, ipady=4, pady=(4, 20))

        def submit() -> None:
            session = authenticate(username_var.get(), password_var.get(), self.db_path)
            if session is None:
                messagebox.showwarning(
                    "Login Failed",
                    "Invalid username or password.",
                    parent=self.root,
                )
                password_var.set("")
                return
            self.session = session
            self._show_dashboard()

        pw_entry.bind("<Return>", lambda _: submit())
        tk.Button(
            card,
            text="Sign In",
            font=("Segoe UI", 12, "bold"),
            bg="#2563eb",
            fg="#ffffff",
            relief=tk.FLAT,
            pady=8,
            command=submit,
        ).pack(fill=tk.X)

    def _show_dashboard(self) -> None:
        self._clear()
        if not self.session:
            self._show_login()
            return

        header = tk.Frame(self.container, bg="#1e293b", padx=20, pady=12)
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
            bg="#1e293b",
            fg="#f8fafc",
        ).pack(side=tk.LEFT)

        tk.Button(
            header,
            text="Logout",
            font=("Segoe UI", 10),
            bg="#475569",
            fg="#ffffff",
            relief=tk.FLAT,
            padx=12,
            pady=4,
            command=self._show_login,
        ).pack(side=tk.RIGHT)

        tk.Button(
            header,
            text="Launch Kiosk",
            font=("Segoe UI", 10, "bold"),
            bg="#16a34a",
            fg="#ffffff",
            relief=tk.FLAT,
            padx=12,
            pady=4,
            command=self._launch_kiosk,
        ).pack(side=tk.RIGHT, padx=(0, 8))

        notebook = ttk.Notebook(self.container)
        notebook.pack(fill=tk.BOTH, expand=True, padx=16, pady=16)

        self._build_candidates_tab(notebook)
        self._build_otvc_tab(notebook)
        self._build_results_tab(notebook)
        if self.session.role == "superadmin":
            self._build_posts_tab(notebook)
        self._build_settings_tab(notebook)

    def _launch_kiosk(self) -> None:
        kiosk_path = BASE_DIR / "voting.py"
        if not kiosk_path.exists():
            messagebox.showerror("Missing File", "voting.py was not found.", parent=self.root)
            return
        subprocess.Popen([sys.executable, str(kiosk_path)], cwd=str(BASE_DIR))

    def _build_candidates_tab(self, notebook: ttk.Notebook) -> None:
        tab = tk.Frame(notebook, bg="#0f172a", padx=16, pady=16)
        notebook.add(tab, text="House Candidates")

        houses = self._allowed_houses()
        house_var = tk.StringVar(value=houses[0])
        post_var = tk.StringVar(value=HOUSE_POSTS[0])
        name_var = tk.StringVar()

        controls = tk.Frame(tab, bg="#1e293b", padx=14, pady=12)
        controls.pack(fill=tk.X, pady=(0, 12))

        tk.Label(controls, text="House:", bg="#1e293b", fg="#e2e8f0").pack(side=tk.LEFT)
        house_menu = tk.OptionMenu(controls, house_var, *houses, command=lambda _: refresh())
        house_menu.pack(side=tk.LEFT, padx=(4, 14))

        tk.Label(controls, text="Post:", bg="#1e293b", fg="#e2e8f0").pack(side=tk.LEFT)
        post_menu = tk.OptionMenu(controls, post_var, *HOUSE_POSTS, command=lambda _: refresh())
        post_menu.pack(side=tk.LEFT, padx=(4, 14))

        tk.Label(controls, text="Candidate Name:", bg="#1e293b", fg="#e2e8f0").pack(side=tk.LEFT)
        tk.Entry(controls, textvariable=name_var, width=24).pack(side=tk.LEFT, padx=(4, 10))

        tree = ttk.Treeview(tab, columns=("id", "name"), show="headings", height=14)
        tree.heading("id", text="ID")
        tree.heading("name", text="Candidate Name")
        tree.column("id", width=80, anchor=tk.CENTER)
        tree.column("name", width=400, anchor=tk.W)
        tree.pack(fill=tk.BOTH, expand=True)

        def refresh() -> None:
            for item in tree.get_children():
                tree.delete(item)
            post_id = get_post_id(post_var.get(), self.db_path)
            if post_id is None:
                return
            for cand in list_candidates(post_id, house_var.get(), self.db_path):
                tree.insert("", tk.END, values=(cand["id"], cand["name"]))

        def add_action() -> None:
            if not self.session or not can_manage_house(self.session, house_var.get()):
                messagebox.showwarning("Access Denied", "Not authorized for this house.", parent=self.root)
                return
            post_id = get_post_id(post_var.get(), self.db_path)
            if post_id is None:
                return
            try:
                add_candidate(post_id, name_var.get(), house_var.get(), self.db_path)
            except Exception as exc:
                messagebox.showwarning("Error", str(exc), parent=self.root)
                return
            name_var.set("")
            refresh()

        def delete_action() -> None:
            selected = tree.focus()
            if not selected:
                return
            values = tree.item(selected, "values")
            if not values:
                return
            delete_candidate(int(values[0]), self.db_path)
            refresh()

        tk.Button(controls, text="Add", bg="#2563eb", fg="#ffffff", relief=tk.FLAT, command=add_action).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        tk.Button(controls, text="Delete Selected", bg="#dc2626", fg="#ffffff", relief=tk.FLAT, command=delete_action).pack(
            side=tk.LEFT
        )
        refresh()

    def _build_otvc_tab(self, notebook: ttk.Notebook) -> None:
        tab = tk.Frame(notebook, bg="#0f172a", padx=16, pady=16)
        notebook.add(tab, text="OTVC Codes")

        houses = self._allowed_houses()
        house_var = tk.StringVar(value=houses[0])
        count_var = tk.StringVar(value="10")
        replace_var = tk.BooleanVar(value=False)

        form = tk.Frame(tab, bg="#1e293b", padx=16, pady=14)
        form.pack(fill=tk.X, pady=(0, 12))

        tk.Label(form, text="House:", bg="#1e293b", fg="#e2e8f0").pack(side=tk.LEFT)
        tk.OptionMenu(form, house_var, *houses).pack(side=tk.LEFT, padx=(4, 14))

        tk.Label(form, text="Count (1-500):", bg="#1e293b", fg="#e2e8f0").pack(side=tk.LEFT)
        tk.Entry(form, textvariable=count_var, width=8).pack(side=tk.LEFT, padx=(4, 14))

        tk.Checkbutton(
            form,
            text="Replace existing codes for house",
            variable=replace_var,
            bg="#1e293b",
            fg="#e2e8f0",
            selectcolor="#0f172a",
            activebackground="#1e293b",
        ).pack(side=tk.LEFT, padx=(0, 14))

        output = tk.Text(tab, height=16, font=("Consolas", 11), bg="#1e293b", fg="#f8fafc")
        output.pack(fill=tk.BOTH, expand=True)

        def generate_action() -> None:
            house = house_var.get()
            if not self.session or not can_manage_house(self.session, house):
                messagebox.showwarning("Access Denied", "Not authorized for this house.", parent=self.root)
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
                messagebox.showwarning("Error", str(exc), parent=self.root)
                return
            output.delete("1.0", tk.END)
            output.insert(tk.END, "\n".join(codes))

            save_path = filedialog.asksaveasfilename(
                parent=self.root,
                title="Save OTVC Codes",
                defaultextension=".txt",
                initialfile=f"code_for_{house}.txt",
                filetypes=[("Text Files", "*.txt")],
            )
            if save_path:
                Path(save_path).write_text("\n".join(codes) + "\n", encoding="utf-8")

        tk.Button(
            form,
            text="Generate & Export",
            bg="#2563eb",
            fg="#ffffff",
            relief=tk.FLAT,
            command=generate_action,
        ).pack(side=tk.LEFT)

    def _build_results_tab(self, notebook: ttk.Notebook) -> None:
        tab = tk.Frame(notebook, bg="#0f172a", padx=16, pady=16)
        notebook.add(tab, text="Results")

        houses = self._allowed_houses()
        house_var = tk.StringVar(value=houses[0])

        top = tk.Frame(tab, bg="#1e293b", padx=14, pady=10)
        top.pack(fill=tk.X, pady=(0, 12))

        tk.Label(top, text="House:", bg="#1e293b", fg="#e2e8f0").pack(side=tk.LEFT)
        tk.OptionMenu(top, house_var, *houses, command=lambda _: refresh()).pack(side=tk.LEFT, padx=(4, 14))
        turnout_label = tk.Label(top, text="", bg="#1e293b", fg="#facc15", font=("Segoe UI", 11, "bold"))
        turnout_label.pack(side=tk.LEFT, padx=(10, 0))

        text_box = tk.Text(tab, font=("Consolas", 11), bg="#1e293b", fg="#f8fafc", height=20)
        text_box.pack(fill=tk.BOTH, expand=True)

        def refresh() -> None:
            data = get_house_results(house_var.get(), self.db_path)
            turnout_label.config(text=f"Turnout: {data['turnout']} / {data['issued_codes']} codes used")
            lines = [f"=== {data['house'].capitalize()} House Results ==="]
            for post_name, entries in data["posts"].items():
                lines.append(f"\n[{post_name}]")
                if not entries:
                    lines.append("  (No candidates)")
                for entry in entries:
                    lines.append(f"  {entry['name']}: {entry['votes']} votes")

            custom_posts = list_posts(include_house_posts=False, db_path=self.db_path)
            if custom_posts:
                lines.append("\n=== Custom Posts (School-Wide) ===")
                for post in custom_posts:
                    pdata = get_post_results(post["id"], self.db_path)
                    lines.append(f"\n[{pdata['name']}] (Total: {pdata['total_votes']})")
                    for entry in pdata["candidates"]:
                        lines.append(f"  {entry['name']}: {entry['votes']} votes")

            text_box.delete("1.0", tk.END)
            text_box.insert(tk.END, "\n".join(lines))

        tk.Button(top, text="Refresh", bg="#2563eb", fg="#ffffff", relief=tk.FLAT, command=refresh).pack(
            side=tk.RIGHT
        )
        refresh()

    def _build_posts_tab(self, notebook: ttk.Notebook) -> None:
        tab = tk.Frame(notebook, bg="#0f172a", padx=16, pady=16)
        notebook.add(tab, text="Custom Posts")

        post_name_var = tk.StringVar()
        cand_name_var = tk.StringVar()

        top = tk.Frame(tab, bg="#1e293b", padx=14, pady=10)
        top.pack(fill=tk.X, pady=(0, 12))

        tk.Label(top, text="New Post:", bg="#1e293b", fg="#e2e8f0").pack(side=tk.LEFT)
        tk.Entry(top, textvariable=post_name_var, width=22).pack(side=tk.LEFT, padx=(4, 8))

        posts_tree = ttk.Treeview(tab, columns=("id", "name"), show="headings", height=6)
        posts_tree.heading("id", text="ID")
        posts_tree.heading("name", text="Post Name")
        posts_tree.column("id", width=70, anchor=tk.CENTER)
        posts_tree.column("name", width=360, anchor=tk.W)
        posts_tree.pack(fill=tk.X, pady=(0, 10))

        cand_bar = tk.Frame(tab, bg="#1e293b", padx=14, pady=10)
        cand_bar.pack(fill=tk.X, pady=(0, 8))
        tk.Label(cand_bar, text="Candidate for selected post:", bg="#1e293b", fg="#e2e8f0").pack(side=tk.LEFT)
        tk.Entry(cand_bar, textvariable=cand_name_var, width=22).pack(side=tk.LEFT, padx=(4, 8))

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
                messagebox.showwarning("Error", str(exc), parent=self.root)
                return
            post_name_var.set("")
            refresh_posts()

        def del_post_action() -> None:
            selected = posts_tree.focus()
            if not selected:
                return
            delete_post(int(posts_tree.item(selected, "values")[0]), self.db_path)
            refresh_posts()

        def add_cand_action() -> None:
            selected = posts_tree.focus()
            if not selected:
                messagebox.showwarning("Select Post", "Please select a post first.", parent=self.root)
                return
            post_id = int(posts_tree.item(selected, "values")[0])
            try:
                add_candidate(post_id, cand_name_var.get(), None, self.db_path)
            except Exception as exc:
                messagebox.showwarning("Error", str(exc), parent=self.root)
                return
            cand_name_var.set("")
            refresh_cands()

        def del_cand_action() -> None:
            selected = cands_tree.focus()
            if not selected:
                return
            delete_candidate(int(cands_tree.item(selected, "values")[0]), self.db_path)
            refresh_cands()

        tk.Button(top, text="Add Post", bg="#2563eb", fg="#ffffff", relief=tk.FLAT, command=add_post_action).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        tk.Button(top, text="Delete Selected", bg="#dc2626", fg="#ffffff", relief=tk.FLAT, command=del_post_action).pack(
            side=tk.LEFT
        )
        tk.Button(cand_bar, text="Add Candidate", bg="#2563eb", fg="#ffffff", relief=tk.FLAT, command=add_cand_action).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        tk.Button(cand_bar, text="Delete Selected", bg="#dc2626", fg="#ffffff", relief=tk.FLAT, command=del_cand_action).pack(
            side=tk.LEFT
        )
        refresh_posts()

    def _build_settings_tab(self, notebook: ttk.Notebook) -> None:
        tab = tk.Frame(notebook, bg="#0f172a", padx=16, pady=16)
        notebook.add(tab, text="Settings")

        pw_frame = tk.LabelFrame(
            tab,
            text="Change Password",
            font=("Segoe UI", 12, "bold"),
            bg="#1e293b",
            fg="#f8fafc",
            padx=16,
            pady=14,
        )
        pw_frame.pack(fill=tk.X, pady=(0, 16))

        old_pw = tk.StringVar()
        new_pw = tk.StringVar()

        tk.Label(pw_frame, text="Current Password:", bg="#1e293b", fg="#e2e8f0").grid(row=0, column=0, sticky=tk.W, pady=4)
        tk.Entry(pw_frame, textvariable=old_pw, show="*", width=26).grid(row=0, column=1, padx=8, pady=4)
        tk.Label(pw_frame, text="New Password:", bg="#1e293b", fg="#e2e8f0").grid(row=1, column=0, sticky=tk.W, pady=4)
        tk.Entry(pw_frame, textvariable=new_pw, show="*", width=26).grid(row=1, column=1, padx=8, pady=4)

        def update_pw() -> None:
            if not self.session:
                return
            try:
                ok = change_password(self.session, old_pw.get(), new_pw.get(), self.db_path)
            except ValueError as exc:
                messagebox.showwarning("Error", str(exc), parent=self.root)
                return
            if not ok:
                messagebox.showwarning("Error", "Current password is incorrect.", parent=self.root)
                return
            messagebox.showinfo("Updated", "Password changed. Please sign in again.", parent=self.root)
            self._show_login()

        tk.Button(pw_frame, text="Update Password", bg="#2563eb", fg="#ffffff", relief=tk.FLAT, command=update_pw).grid(
            row=2, column=1, sticky=tk.W, padx=8, pady=8
        )

        if self.session and self.session.role == "superadmin":
            reset_frame = tk.LabelFrame(
                tab,
                text="Election Controls",
                font=("Segoe UI", 12, "bold"),
                bg="#1e293b",
                fg="#f8fafc",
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
                messagebox.showinfo("Reset Complete", "All ballots have been cleared.", parent=self.root)

            tk.Button(
                reset_frame,
                text="Reset Election Data",
                bg="#dc2626",
                fg="#ffffff",
                relief=tk.FLAT,
                command=reset_action,
            ).pack(anchor=tk.W)


def main() -> None:
    root = tk.Tk()
    AdminPortalApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
