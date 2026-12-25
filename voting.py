from pathlib import Path
import tkinter as tk

from tkinter import messagebox


from database import DB_PATH, HOUSES, init_db
from services import cast_ballot, get_ballot_structure, verify_otvc

BASE_DIR = Path(__file__).resolve().parent
HOUSE_COLORS = {
    "yellow": ("#facc15", "#111827"),
    "green": ("#15803d", "#ffffff"),
    "red": ("#b91c1c", "#ffffff"),
    "blue": ("#1d4ed8", "#ffffff"),
}


class VotingKioskApp:
    def __init__(self, root: tk.Tk, db_path: Path | str = DB_PATH) -> None:
        self.root = root
        self.db_path = db_path
        init_db(self.db_path)

        self.root.title("VoteMate Kiosk")
        self.root.geometry("960x700")
        self.root.minsize(820, 620)
        self.root.configure(bg="#0f172a")
        self._load_assets()

        self.house_var = tk.StringVar(value=HOUSES[0])
        self.code_var = tk.StringVar()
        self.verified_house: str | None = None
        self.verified_code: str | None = None
        self.ballot_posts: list[dict] = []
        self.selection_vars: dict[int, tk.IntVar] = {}

        self.container = tk.Frame(self.root, bg="#0f172a")
        self.container.pack(fill=tk.BOTH, expand=True)

        self._build_entry_screen()
        self.root.bind("<Escape>", self._confirm_exit)
        self.root.protocol("WM_DELETE_WINDOW", self._confirm_exit)

    def _load_assets(self) -> None:
        icon_path = BASE_DIR / "icon2.ico"
        if icon_path.exists():
            try:
                self.root.iconbitmap(str(icon_path))
            except tk.TclError:
                pass

    def _clear_container(self) -> None:
        for child in self.container.winfo_children():
            child.destroy()

    def _build_entry_screen(self) -> None:
        self._clear_container()
        self.verified_house = None
        self.verified_code = None
        self.ballot_posts = []
        self.selection_vars = {}
        self.code_var.set("")

        header = tk.Label(
            self.container,
            text="VoteMate — Student Voting Kiosk",
            font=("Segoe UI", 22, "bold"),
            bg="#1e293b",
            fg="#f8fafc",
            pady=18,
        )
        header.pack(fill=tk.X)

        card = tk.Frame(self.container, bg="#1e293b", padx=40, pady=32)
        card.place(relx=0.5, rely=0.52, anchor=tk.CENTER)

        tk.Label(
            card,
            text="Select Your House",
            font=("Segoe UI", 13, "bold"),
            bg="#1e293b",
            fg="#e2e8f0",
        ).pack(anchor=tk.W, pady=(0, 6))

        house_menu = tk.OptionMenu(
            card,
            self.house_var,
            *HOUSES,
            command=lambda _: self._update_house_banner(),
        )
        house_menu.config(
            font=("Segoe UI", 12),
            width=24,
            bg="#f8fafc",
            fg="#0f172a",
            highlightthickness=0,
        )
        house_menu.pack(fill=tk.X, pady=(0, 14))

        self.house_banner = tk.Label(
            card,
            text="",
            font=("Segoe UI", 11, "bold"),
            pady=8,
        )
        self.house_banner.pack(fill=tk.X, pady=(0, 20))
        self._update_house_banner()

        tk.Label(
            card,
            text="Enter One-Time Voting Code (OTVC)",
            font=("Segoe UI", 13, "bold"),
            bg="#1e293b",
            fg="#e2e8f0",
        ).pack(anchor=tk.W, pady=(0, 6))

        code_entry = tk.Entry(
            card,
            textvariable=self.code_var,
            font=("Consolas", 16),
            justify=tk.CENTER,
            width=22,
        )
        code_entry.pack(fill=tk.X, ipady=6, pady=(0, 18))
        code_entry.focus_set()
        code_entry.bind("<Return>", lambda _: self._verify_and_continue())

        tk.Button(
            card,
            text="Continue to Ballot",
            font=("Segoe UI", 12, "bold"),
            bg="#2563eb",
            fg="#ffffff",
            activebackground="#1d4ed8",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            pady=10,
            command=self._verify_and_continue,
        ).pack(fill=tk.X)

        tk.Label(
            self.container,
            text="Your vote is anonymous and your code is only marked used after you confirm.",
            font=("Segoe UI", 10),
            bg="#0f172a",
            fg="#94a3b8",
            pady=14,
        ).pack(side=tk.BOTTOM, fill=tk.X)

    def _update_house_banner(self) -> None:
        house = self.house_var.get()
        bg, fg = HOUSE_COLORS.get(house, ("#334155", "#f8fafc"))
        self.house_banner.config(
            text=f"Voting for {house.capitalize()} House",
            bg=bg,
            fg=fg,
        )

    def _verify_and_continue(self) -> None:
        house = self.house_var.get()
        code = self.code_var.get().strip().upper()
        ok, message = verify_otvc(house, code, self.db_path)
        if not ok:
            messagebox.showwarning("Invalid Code", message, parent=self.root)
            self.code_var.set("")
            return

        ballot_posts = get_ballot_structure(house, self.db_path)
        if not ballot_posts:
            messagebox.showinfo(
                "No Candidates",
                "No candidates are currently configured for this house.",
                parent=self.root,
            )
            return

        self.verified_house = house
        self.verified_code = code
        self.ballot_posts = ballot_posts
        self._build_ballot_screen()

    def _build_ballot_screen(self) -> None:
        self._clear_container()
        house = self.verified_house or ""
        bg, fg = HOUSE_COLORS.get(house, ("#334155", "#f8fafc"))

        tk.Label(
            self.container,
            text=f"{house.capitalize()} House Ballot",
            font=("Segoe UI", 20, "bold"),
            bg=bg,
            fg=fg,
            pady=14,
        ).pack(fill=tk.X)

        body = tk.Frame(self.container, bg="#0f172a", padx=48, pady=24)
        body.pack(fill=tk.BOTH, expand=True)

        self.selection_vars = {}
        for post in self.ballot_posts:
            section = tk.LabelFrame(
                body,
                text=post["name"],
                font=("Segoe UI", 12, "bold"),
                bg="#1e293b",
                fg="#f8fafc",
                padx=16,
                pady=10,
            )
            section.pack(fill=tk.X, pady=8)

            var = tk.IntVar(value=post["candidates"][0]["id"])
            self.selection_vars[post["post_id"]] = var

            for candidate in post["candidates"]:
                tk.Radiobutton(
                    section,
                    text=candidate["name"],
                    variable=var,
                    value=candidate["id"],
                    font=("Segoe UI", 11),
                    bg="#1e293b",
                    fg="#e2e8f0",
                    selectcolor="#0f172a",
                    activebackground="#1e293b",
                    activeforeground="#f8fafc",
                    anchor=tk.W,
                ).pack(fill=tk.X, pady=2)

        actions = tk.Frame(self.container, bg="#0f172a", padx=48, pady=18)
        actions.pack(fill=tk.X, side=tk.BOTTOM)

        tk.Button(
            actions,
            text="Cancel",
            font=("Segoe UI", 11),
            bg="#475569",
            fg="#ffffff",
            relief=tk.FLAT,
            width=16,
            pady=8,
            command=self._build_entry_screen,
        ).pack(side=tk.LEFT)

        tk.Button(
            actions,
            text="Review Selections",
            font=("Segoe UI", 11, "bold"),
            bg="#2563eb",
            fg="#ffffff",
            relief=tk.FLAT,
            width=20,
            pady=8,
            command=self._build_confirm_screen,
        ).pack(side=tk.RIGHT)

    def _build_confirm_screen(self) -> None:
        self._clear_container()
        tk.Label(
            self.container,
            text="Confirm Your Ballot",
            font=("Segoe UI", 20, "bold"),
            bg="#1e293b",
            fg="#f8fafc",
            pady=14,
        ).pack(fill=tk.X)

        card = tk.Frame(self.container, bg="#1e293b", padx=36, pady=24)
        card.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        for post in self.ballot_posts:
            selected_id = self.selection_vars[post["post_id"]].get()
            selected_name = next(
                (c["name"] for c in post["candidates"] if c["id"] == selected_id),
                "Unknown",
            )
            row = tk.Frame(card, bg="#1e293b")
            row.pack(fill=tk.X, pady=6)
            tk.Label(
                row,
                text=f"{post['name']}:",
                font=("Segoe UI", 12, "bold"),
                bg="#1e293b",
                fg="#94a3b8",
                width=22,
                anchor=tk.W,
            ).pack(side=tk.LEFT)
            tk.Label(
                row,
                text=selected_name,
                font=("Segoe UI", 12),
                bg="#1e293b",
                fg="#f8fafc",
                anchor=tk.W,
            ).pack(side=tk.LEFT)

        btn_row = tk.Frame(card, bg="#1e293b", pady=18)
        btn_row.pack(fill=tk.X)

        tk.Button(
            btn_row,
            text="Back",
            font=("Segoe UI", 11),
            bg="#475569",
            fg="#ffffff",
            relief=tk.FLAT,
            width=14,
            pady=8,
            command=self._build_ballot_screen,
        ).pack(side=tk.LEFT, padx=(0, 12))

        tk.Button(
            btn_row,
            text="Submit Vote",
            font=("Segoe UI", 11, "bold"),
            bg="#16a34a",
            fg="#ffffff",
            relief=tk.FLAT,
            width=18,
            pady=8,
            command=self._submit_ballot,
        ).pack(side=tk.RIGHT)

    def _submit_ballot(self) -> None:
        if not self.verified_house or not self.verified_code:
            self._build_entry_screen()
            return
        selections = {
            post_id: var.get() for post_id, var in self.selection_vars.items()
        }
        try:
            cast_ballot(
                self.verified_house,
                self.verified_code,
                selections,
                self.db_path,
            )
        except ValueError as exc:
            messagebox.showerror("Vote Rejected", str(exc), parent=self.root)
            self._build_entry_screen()
            return

        messagebox.showinfo(
            "Vote Recorded",
            "Thank you! Your vote has been recorded anonymously.",
            parent=self.root,
        )
        self._build_entry_screen()

    def _confirm_exit(self, _event: tk.Event | None = None) -> None:
        if messagebox.askyesno("Quit", "Exit the voting kiosk?", parent=self.root):
            self.root.destroy()


def main() -> None:
    root = tk.Tk()
    VotingKioskApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
