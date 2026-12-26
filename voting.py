from pathlib import Path
import tkinter as tk

from tkinter import messagebox


from database import DB_PATH, HOUSES, init_db
from services import cast_ballot, get_ballot_structure, get_election_status, verify_otvc
from ui_utils import (
    ACCENT_BLUE,
    ACCENT_GREEN,
    ACCENT_RED,
    BG_CARD,
    BG_DARK,
    FG_MUTED,
    FG_PRIMARY,
    HOUSE_COLORS,
    Toast,
    apply_dark_theme,
    make_scrollable_frame,
)

BASE_DIR = Path(__file__).resolve().parent



class VotingKioskApp:
    def __init__(self, root: tk.Tk, db_path: Path | str = DB_PATH) -> None:
        self.root = root
        self.db_path = db_path
        init_db(self.db_path)
        apply_dark_theme(self.root)

        self.root.title("VoteMate Kiosk")
        self.root.geometry("960x700")
        self.root.minsize(820, 620)
        self.root.configure(bg=BG_DARK)
        self._fullscreen = False
        self._load_assets()

        self.toast = Toast(self.root)
        self.house_var = tk.StringVar(value=HOUSES[0])
        self.code_var = tk.StringVar()
        self._formatting_code = False
        self.code_var.trace_add("write", self._uppercase_code)

        self.verified_house: str | None = None
        self.verified_code: str | None = None
        self.ballot_posts: list[dict] = []
        self.selection_vars: dict[int, tk.IntVar] = {}
        self.error_label: tk.Label | None = None

        self.container = tk.Frame(self.root, bg=BG_DARK)
        self.container.pack(fill=tk.BOTH, expand=True)

        self._build_entry_screen()
        self.root.bind("<F11>", self._toggle_fullscreen)
        self.root.bind("<Escape>", self._confirm_exit)
        self.root.protocol("WM_DELETE_WINDOW", self._confirm_exit)

    def _load_assets(self) -> None:
        icon_path = BASE_DIR / "icon2.ico"
        if icon_path.exists():
            try:
                self.root.iconbitmap(str(icon_path))
            except tk.TclError:
                pass

    def _toggle_fullscreen(self, _event: tk.Event | None = None) -> None:
        self._fullscreen = not self._fullscreen
        self.root.attributes("-fullscreen", self._fullscreen)

    def _uppercase_code(self, *_args: object) -> None:
        if self._formatting_code:
            return
        value = self.code_var.get()
        upper = value.upper()
        if value != upper:
            self._formatting_code = True
            self.code_var.set(upper)
            self._formatting_code = False

    def _clear_container(self) -> None:
        for child in self.container.winfo_children():
            child.destroy()

    def _set_inline_error(self, message: str) -> None:
        if self.error_label is not None and self.error_label.winfo_exists():
            self.error_label.config(text=message)

    def _build_entry_screen(self) -> None:
        self._clear_container()
        self.verified_house = None
        self.verified_code = None
        self.ballot_posts = []
        self.selection_vars = {}
        self.code_var.set("")

        header = tk.Frame(self.container, bg=BG_CARD, pady=16, padx=24)
        header.pack(fill=tk.X)
        tk.Label(
            header,
            text="VoteMate — Student Voting Kiosk",
            font=("Segoe UI", 20, "bold"),
            bg=BG_CARD,
            fg=FG_PRIMARY,
        ).pack(side=tk.LEFT)
        tk.Label(
            header,
            text="F11: Fullscreen",
            font=("Segoe UI", 9),
            bg=BG_CARD,
            fg=FG_MUTED,
        ).pack(side=tk.RIGHT)

        is_open = get_election_status(self.db_path) == "open"
        if not is_open:
            tk.Label(
                self.container,
                text="Voting is currently closed by the administrator.",
                font=("Segoe UI", 11, "bold"),
                bg=ACCENT_RED,
                fg="#ffffff",
                pady=8,
            ).pack(fill=tk.X)

        card = tk.Frame(self.container, bg=BG_CARD, padx=40, pady=32)
        card.place(relx=0.5, rely=0.53, anchor=tk.CENTER)

        tk.Label(
            card,
            text="Select Your House",
            font=("Segoe UI", 13, "bold"),
            bg=BG_CARD,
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
            bg=FG_PRIMARY,
            fg=BG_DARK,
            highlightthickness=0,
            cursor="hand2",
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
            bg=BG_CARD,
            fg="#e2e8f0",
        ).pack(anchor=tk.W, pady=(0, 4))

        tk.Label(
            card,
            text="Codes are automatically capitalized as you type.",
            font=("Segoe UI", 9),
            bg=BG_CARD,
            fg=FG_MUTED,
        ).pack(anchor=tk.W, pady=(0, 6))

        code_entry = tk.Entry(
            card,
            textvariable=self.code_var,
            font=("Consolas", 16),
            justify=tk.CENTER,
            width=22,
        )
        code_entry.pack(fill=tk.X, ipady=6, pady=(0, 6))
        code_entry.focus_set()
        code_entry.bind("<Return>", lambda _: self._verify_and_continue())

        self.error_label = tk.Label(
            card,
            text="",
            font=("Segoe UI", 10),
            bg=BG_CARD,
            fg="#f87171",
            height=1,
        )
        self.error_label.pack(fill=tk.X, pady=(0, 12))

        tk.Button(
            card,
            text="Continue to Ballot",
            font=("Segoe UI", 12, "bold"),
            bg=ACCENT_BLUE,
            fg="#ffffff",
            activebackground="#1d4ed8",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            pady=10,
            cursor="hand2",
            command=self._verify_and_continue,
        ).pack(fill=tk.X)

        tk.Label(
            self.container,
            text="Your vote is anonymous and your code is only marked used after you confirm.",
            font=("Segoe UI", 10),
            bg=BG_DARK,
            fg=FG_MUTED,
            pady=14,
        ).pack(side=tk.BOTTOM, fill=tk.X)

    def _update_house_banner(self) -> None:
        house = self.house_var.get()
        bg, fg = HOUSE_COLORS.get(house, ("#334155", FG_PRIMARY))
        self.house_banner.config(
            text=f"Voting for {house.capitalize()} House",
            bg=bg,
            fg=fg,
        )
        self._set_inline_error("")

    def _verify_and_continue(self) -> None:
        house = self.house_var.get()
        code = self.code_var.get().strip().upper()
        ok, message = verify_otvc(house, code, self.db_path)
        if not ok:
            self._set_inline_error(message)
            self.toast.show(message, kind="warning")
            self.code_var.set("")
            return

        ballot_posts = get_ballot_structure(house, self.db_path)
        if not ballot_posts:
            msg = "No candidates are currently configured for this house."
            self._set_inline_error(msg)
            self.toast.show(msg, kind="warning")
            return

        self.verified_house = house
        self.verified_code = code
        self.ballot_posts = ballot_posts
        self._build_ballot_screen()

    def _build_ballot_screen(self) -> None:
        self._clear_container()
        house = self.verified_house or ""
        bg, fg = HOUSE_COLORS.get(house, ("#334155", FG_PRIMARY))

        tk.Label(
            self.container,
            text=f"{house.capitalize()} House Ballot",
            font=("Segoe UI", 20, "bold"),
            bg=bg,
            fg=fg,
            pady=14,
        ).pack(fill=tk.X)

        actions = tk.Frame(self.container, bg=BG_DARK, padx=48, pady=16)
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
            cursor="hand2",
            command=self._build_entry_screen,
        ).pack(side=tk.LEFT)

        tk.Button(
            actions,
            text="Review Selections",
            font=("Segoe UI", 11, "bold"),
            bg=ACCENT_BLUE,
            fg="#ffffff",
            relief=tk.FLAT,
            width=20,
            pady=8,
            cursor="hand2",
            command=self._build_confirm_screen,
        ).pack(side=tk.RIGHT)

        scroll_wrapper, body = make_scrollable_frame(self.container, bg=BG_DARK)
        scroll_wrapper.pack(fill=tk.BOTH, expand=True, padx=40, pady=16)

        self.selection_vars = {}
        for post in self.ballot_posts:
            section = tk.LabelFrame(
                body,
                text=post["name"],
                font=("Segoe UI", 12, "bold"),
                bg=BG_CARD,
                fg=FG_PRIMARY,
                padx=16,
                pady=10,
            )
            section.pack(fill=tk.X, pady=8, padx=8)

            var = tk.IntVar(value=post["candidates"][0]["id"])
            self.selection_vars[post["post_id"]] = var

            for candidate in post["candidates"]:
                tk.Radiobutton(
                    section,
                    text=candidate["name"],
                    variable=var,
                    value=candidate["id"],
                    font=("Segoe UI", 11),
                    bg=BG_CARD,
                    fg="#e2e8f0",
                    selectcolor=BG_DARK,
                    activebackground=BG_CARD,
                    activeforeground=FG_PRIMARY,
                    anchor=tk.W,
                    cursor="hand2",
                ).pack(fill=tk.X, pady=2)

    def _build_confirm_screen(self) -> None:
        self._clear_container()
        tk.Label(
            self.container,
            text="Confirm Your Ballot",
            font=("Segoe UI", 20, "bold"),
            bg=BG_CARD,
            fg=FG_PRIMARY,
            pady=14,
        ).pack(fill=tk.X)

        card = tk.Frame(self.container, bg=BG_CARD, padx=36, pady=24)
        card.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        for post in self.ballot_posts:
            selected_id = self.selection_vars[post["post_id"]].get()
            selected_name = next(
                (c["name"] for c in post["candidates"] if c["id"] == selected_id),
                "Unknown",
            )
            row = tk.Frame(card, bg=BG_CARD)
            row.pack(fill=tk.X, pady=6)
            tk.Label(
                row,
                text=f"{post['name']}:",
                font=("Segoe UI", 12, "bold"),
                bg=BG_CARD,
                fg=FG_MUTED,
                width=22,
                anchor=tk.W,
            ).pack(side=tk.LEFT)
            tk.Label(
                row,
                text=selected_name,
                font=("Segoe UI", 12),
                bg=BG_CARD,
                fg=FG_PRIMARY,
                anchor=tk.W,
            ).pack(side=tk.LEFT)

        btn_row = tk.Frame(card, bg=BG_CARD, pady=18)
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
            cursor="hand2",
            command=self._build_ballot_screen,
        ).pack(side=tk.LEFT, padx=(0, 12))

        tk.Button(
            btn_row,
            text="Submit Vote",
            font=("Segoe UI", 11, "bold"),
            bg=ACCENT_GREEN,
            fg="#ffffff",
            relief=tk.FLAT,
            width=18,
            pady=8,
            cursor="hand2",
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
            self.toast.show(str(exc), kind="error", duration_ms=3500)
            self._build_entry_screen()
            return


        self._build_entry_screen()
        self.toast.show("Vote recorded anonymously. Thank you!", kind="success", duration_ms=3000)

    def _confirm_exit(self, _event: tk.Event | None = None) -> None:
        if messagebox.askyesno("Quit", "Exit the voting kiosk?", parent=self.root):
            self.root.destroy()


def main() -> None:
    root = tk.Tk()
    VotingKioskApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
