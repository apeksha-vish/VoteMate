import json
from pathlib import Path
import tkinter as tk

from tkinter import messagebox
from urllib import error as urlerror
from urllib import request as urlrequest


from database import DB_PATH, HOUSES, init_db
from services import (
    activate_kiosk,
    authenticate_kiosk,
    cast_ballot,
    close_kiosk_clean,
    get_ballot_structure,
    get_election_status,
    unlock_kiosk,
    verify_otvc,
)
from ui_utils import (
    ACCENT_AMBER,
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
    get_asset_path,
    load_bg_image,
    make_scrollable_frame,
    place_background,
)

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "kiosk_config.json"


def _load_kiosk_config() -> dict:
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_kiosk_config(mode: str, server_url: str, kiosk_id: str) -> None:
    try:
        CONFIG_PATH.write_text(
            json.dumps({"mode": mode, "server_url": server_url, "kiosk_id": kiosk_id}, indent=2),
            encoding="utf-8",
        )
    except OSError:
        pass


class _KioskBackend:
    def __init__(self, server_url: str | None = None, db_path: Path | str = DB_PATH) -> None:
        self.server_url = server_url.rstrip("/") if server_url else None
        self.db_path = db_path
        self.token: str | None = None
        self.kiosk_id: str | None = None

    def _http(self, method: str, path: str, payload: dict | None = None) -> tuple[int, dict]:
        url = f"{self.server_url}{path}"
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urlrequest.Request(url, data=data, headers=headers, method=method)
        try:
            with urlrequest.urlopen(req, timeout=8) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urlerror.HTTPError as exc:
            try:
                body = json.loads(exc.read().decode("utf-8"))
            except ValueError:
                body = {"error": f"HTTP {exc.code}"}
            return exc.code, body
        except OSError as exc:
            return 0, {"error": f"Cannot reach server: {exc}"}

    def login(self, kiosk_id: str, password: str) -> tuple[bool, str, str]:
        if self.server_url:
            status, body = self._http("POST", "/api/kiosk/login", {"kiosk_id": kiosk_id, "password": password})
            if status != 200:
                return False, "", body.get("error", "Login failed.")
            self.token = body["token"]
            self.kiosk_id = kiosk_id.strip()
            return True, body["state"], ""
        result = authenticate_kiosk(kiosk_id, password, self.db_path)
        if result is None:
            return False, "", "Invalid kiosk credentials or disabled booth."
        self.token, state = result
        self.kiosk_id = kiosk_id.strip()
        return True, state, ""

    def activate(self, exit_password: str) -> tuple[bool, str]:
        if not self.kiosk_id:
            return False, "Not authenticated."
        if self.server_url:
            status, body = self._http("POST", "/api/kiosk/activate", {"exit_password": exit_password})
            if status != 200:
                return False, body.get("error", "Could not activate kiosk.")
            return True, ""
        try:
            activate_kiosk(self.kiosk_id, exit_password, self.db_path)
        except ValueError as exc:
            return False, str(exc)
        return True, ""

    def unlock(self, password: str) -> tuple[bool, str]:
        if not self.kiosk_id:
            return False, "Not authenticated."
        if self.server_url:
            status, body = self._http("POST", "/api/kiosk/unlock", {"password": password})
            if status != 200:
                return False, body.get("error", "Invalid exit or admin password.")
            return True, ""
        if not unlock_kiosk(self.kiosk_id, password, self.db_path):
            return False, "Invalid exit or admin password."
        return True, ""

    def close_clean(self, password: str) -> tuple[bool, str]:
        if not self.kiosk_id:
            return True, ""
        if self.server_url:
            status, body = self._http("POST", "/api/kiosk/close", {"password": password})
            if status != 200:
                return False, body.get("error", "Invalid exit or admin password.")
            return True, ""
        if not close_kiosk_clean(self.kiosk_id, password, self.db_path):
            return False, "Invalid exit or admin password."
        return True, ""

    def election_status(self) -> str:
        if self.server_url:
            status, body = self._http("GET", "/api/election/status")
            return body.get("status", "closed") if status == 200 else "closed"
        return get_election_status(self.db_path)

    def verify_code(self, house: str, code: str) -> tuple[bool, str]:
        if self.server_url:
            status, body = self._http("POST", "/api/otvc/verify", {"house": house, "code": code})
            if status != 200:
                return False, body.get("error", "Verification failed.")
            return bool(body.get("ok")), str(body.get("message", ""))
        return verify_otvc(house, code, self.db_path)

    def ballot_structure(self, house: str) -> list[dict]:
        if self.server_url:
            status, body = self._http("POST", "/api/ballot/structure", {"house": house})
            return body.get("posts", []) if status == 200 else []
        return get_ballot_structure(house, self.db_path)

    def submit_ballot(self, house: str, code: str, selections: dict[int, int]) -> tuple[bool, str]:
        if self.server_url:
            status, body = self._http(
                "POST",
                "/api/ballot/cast",
                {"house": house, "code": code, "selections": {str(k): v for k, v in selections.items()}},
            )
            if status != 200:
                return False, body.get("error", "Vote rejected.")
            return True, ""
        try:
            cast_ballot(house, code, selections, self.db_path)
        except ValueError as exc:
            return False, str(exc)
        return True, ""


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
        self.backend = _KioskBackend(None, self.db_path)
        self.locked_active = False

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

        self._build_booth_login_screen()
        self.root.bind("<F11>", self._toggle_fullscreen)
        self.root.bind("<Escape>", self._prompt_exit_password)
        self.root.bind("<Alt-F4>", self._prompt_exit_password)
        self.root.protocol("WM_DELETE_WINDOW", self._prompt_exit_password)

    def _load_assets(self) -> None:
        icon_path = get_asset_path("icon2.ico")
        if icon_path.exists():
            try:
                self.root.iconbitmap(str(icon_path))
            except tk.TclError:
                pass
        self._bg_kiosk = load_bg_image("image2.png")
        self._bg_ballot = load_bg_image("f.png")
        self._bg_confirm = load_bg_image("f2.png")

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

    def _build_booth_login_screen(self) -> None:
        self._clear_container()
        self.locked_active = False
        place_background(self.container, self._bg_kiosk)
        saved = _load_kiosk_config()

        card = tk.Frame(self.container, bg=BG_CARD, padx=40, pady=30)
        card.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        tk.Label(
            card,
            text="VoteMate Booth Sign-In",
            font=("Segoe UI", 20, "bold"),
            bg=BG_CARD,
            fg=FG_PRIMARY,
        ).pack(pady=(0, 16))

        mode_var = tk.StringVar(value=str(saved.get("mode", "local")))
        server_var = tk.StringVar(value=str(saved.get("server_url", "http://127.0.0.1:8080")))
        kiosk_id_var = tk.StringVar(value=str(saved.get("kiosk_id", "")))
        password_var = tk.StringVar()
        show_pw_var = tk.BooleanVar(value=False)

        mode_row = tk.Frame(card, bg=BG_CARD)
        mode_row.pack(fill=tk.X, pady=(0, 10))
        tk.Radiobutton(
            mode_row,
            text="Local DB",
            variable=mode_var,
            value="local",
            bg=BG_CARD,
            fg="#e2e8f0",
            selectcolor=BG_DARK,
            command=lambda: sync_mode(),
        ).pack(side=tk.LEFT, padx=(0, 16))
        tk.Radiobutton(
            mode_row,
            text="LAN Server",
            variable=mode_var,
            value="lan",
            bg=BG_CARD,
            fg="#e2e8f0",
            selectcolor=BG_DARK,
            command=lambda: sync_mode(),
        ).pack(side=tk.LEFT)

        tk.Label(card, text="Server URL (LAN mode)", bg=BG_CARD, fg=FG_MUTED, font=("Segoe UI", 10)).pack(anchor=tk.W)
        url_row = tk.Frame(card, bg=BG_CARD)
        url_row.pack(fill=tk.X, pady=(2, 10))
        url_entry = tk.Entry(url_row, textvariable=server_var, font=("Segoe UI", 11), width=24)
        url_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=3, padx=(0, 6))

        def test_connection() -> None:
            url = server_var.get().strip().rstrip("/")
            temp = _KioskBackend(url, self.db_path)
            status, _body = temp._http("GET", "/api/ping")
            if status == 200:
                self.toast.show("Server reachable!", kind="success")
            else:
                self.toast.show("Cannot reach server. Check URL and firewall.", kind="error", duration_ms=3500)

        test_btn = tk.Button(
            url_row,
            text="Test",
            bg="#475569",
            fg="#ffffff",
            relief=tk.FLAT,
            padx=10,
            cursor="hand2",
            command=test_connection,
        )
        test_btn.pack(side=tk.RIGHT)

        def sync_mode() -> None:
            state = tk.NORMAL if mode_var.get() == "lan" else tk.DISABLED
            url_entry.config(state=state)
            test_btn.config(state=state)

        sync_mode()

        tk.Label(card, text="Kiosk Booth ID", bg=BG_CARD, fg="#e2e8f0", font=("Segoe UI", 11)).pack(anchor=tk.W)
        id_entry = tk.Entry(card, textvariable=kiosk_id_var, font=("Segoe UI", 12), width=30)
        id_entry.pack(fill=tk.X, ipady=4, pady=(2, 10))
        id_entry.focus_set()

        tk.Label(card, text="Booth Password", bg=BG_CARD, fg="#e2e8f0", font=("Segoe UI", 11)).pack(anchor=tk.W)
        pw_entry = tk.Entry(card, textvariable=password_var, font=("Segoe UI", 12), show="*", width=30)
        pw_entry.pack(fill=tk.X, ipady=4, pady=(2, 4))

        tk.Checkbutton(
            card,
            text="Show password",
            variable=show_pw_var,
            bg=BG_CARD,
            fg=FG_MUTED,
            selectcolor=BG_DARK,
            activebackground=BG_CARD,
            command=lambda: pw_entry.config(show="" if show_pw_var.get() else "*"),
        ).pack(anchor=tk.W, pady=(0, 6))

        err = tk.Label(card, text="", bg=BG_CARD, fg="#f87171", font=("Segoe UI", 10), height=1)
        err.pack(fill=tk.X, pady=(0, 10))

        def connect() -> None:
            mode = mode_var.get()
            url = server_var.get().strip() if mode == "lan" else None
            self.backend = _KioskBackend(url, self.db_path)
            ok, state, message = self.backend.login(kiosk_id_var.get(), password_var.get())
            if not ok:
                err.config(text=message)
                self.toast.show(message, kind="warning")
                password_var.set("")
                return
            _save_kiosk_config(mode, server_var.get().strip(), kiosk_id_var.get().strip())
            if state == "active":
                self.locked_active = True
                self._build_unlock_screen()
            else:
                self._build_set_exit_password_screen()

        pw_entry.bind("<Return>", lambda _: connect())
        tk.Button(
            card,
            text="Connect Booth",
            font=("Segoe UI", 12, "bold"),
            bg=ACCENT_BLUE,
            fg="#ffffff",
            relief=tk.FLAT,
            pady=8,
            cursor="hand2",
            command=connect,
        ).pack(fill=tk.X)

    def _build_unlock_screen(self) -> None:
        self._clear_container()
        place_background(self.container, self._bg_kiosk)
        card = tk.Frame(self.container, bg=BG_CARD, padx=40, pady=32)
        card.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        tk.Label(
            card,
            text="Booth Locked After Unclean Exit",
            font=("Segoe UI", 18, "bold"),
            bg=BG_CARD,
            fg=ACCENT_AMBER,
        ).pack(pady=(0, 10))
        tk.Label(
            card,
            text=f"Enter the previous Exit Password or a Super Admin password\nto unlock booth '{self.backend.kiosk_id}'.",
            font=("Segoe UI", 10),
            bg=BG_CARD,
            fg=FG_MUTED,
            justify=tk.CENTER,
        ).pack(pady=(0, 16))

        pw_var = tk.StringVar()
        pw_entry = tk.Entry(card, textvariable=pw_var, font=("Segoe UI", 12), show="*", width=28)
        pw_entry.pack(fill=tk.X, ipady=4, pady=(0, 8))
        pw_entry.focus_set()

        err = tk.Label(card, text="", bg=BG_CARD, fg="#f87171", font=("Segoe UI", 10), height=1)
        err.pack(fill=tk.X, pady=(0, 12))

        def do_unlock() -> None:
            ok, message = self.backend.unlock(pw_var.get())
            if not ok:
                err.config(text=message)
                self.toast.show(message, kind="error")
                pw_var.set("")
                return
            self.locked_active = False
            self.toast.show("Booth unlocked.", kind="success")
            self._build_set_exit_password_screen()

        pw_entry.bind("<Return>", lambda _: do_unlock())
        tk.Button(
            card,
            text="Unlock Booth",
            font=("Segoe UI", 12, "bold"),
            bg=ACCENT_AMBER,
            fg="#111827",
            relief=tk.FLAT,
            pady=8,
            cursor="hand2",
            command=do_unlock,
        ).pack(fill=tk.X)

    def _build_set_exit_password_screen(self) -> None:
        self._clear_container()
        place_background(self.container, self._bg_kiosk)
        card = tk.Frame(self.container, bg=BG_CARD, padx=40, pady=32)
        card.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        tk.Label(
            card,
            text="Set Session Exit Password",
            font=("Segoe UI", 18, "bold"),
            bg=BG_CARD,
            fg=FG_PRIMARY,
        ).pack(pady=(0, 8))
        tk.Label(
            card,
            text=f"Booth: {self.backend.kiosk_id} — This password is required to close the kiosk.",
            font=("Segoe UI", 10),
            bg=BG_CARD,
            fg=FG_MUTED,
        ).pack(pady=(0, 16))

        pw1 = tk.StringVar()
        pw2 = tk.StringVar()

        tk.Label(card, text="Exit Password (min 4 chars)", bg=BG_CARD, fg="#e2e8f0").pack(anchor=tk.W)
        e1 = tk.Entry(card, textvariable=pw1, font=("Segoe UI", 12), show="*", width=28)
        e1.pack(fill=tk.X, ipady=4, pady=(2, 10))
        e1.focus_set()

        tk.Label(card, text="Confirm Exit Password", bg=BG_CARD, fg="#e2e8f0").pack(anchor=tk.W)
        e2 = tk.Entry(card, textvariable=pw2, font=("Segoe UI", 12), show="*", width=28)
        e2.pack(fill=tk.X, ipady=4, pady=(2, 8))

        err = tk.Label(card, text="", bg=BG_CARD, fg="#f87171", font=("Segoe UI", 10), height=1)
        err.pack(fill=tk.X, pady=(0, 12))

        def start_session() -> None:
            if pw1.get() != pw2.get():
                err.config(text="Passwords do not match.")
                return
            ok, message = self.backend.activate(pw1.get())
            if not ok:
                err.config(text=message)
                return
            self.locked_active = True
            self._build_entry_screen()
            self.toast.show("Booth active and locked.", kind="success")

        e2.bind("<Return>", lambda _: start_session())
        tk.Button(
            card,
            text="Start Voting Session",
            font=("Segoe UI", 12, "bold"),
            bg=ACCENT_GREEN,
            fg="#ffffff",
            relief=tk.FLAT,
            pady=8,
            cursor="hand2",
            command=start_session,
        ).pack(fill=tk.X)

    def _build_entry_screen(self) -> None:
        self._clear_container()
        place_background(self.container, self._bg_kiosk)
        self.verified_house = None
        self.verified_code = None
        self.ballot_posts = []
        self.selection_vars = {}
        self.code_var.set("")

        header = tk.Frame(self.container, bg=BG_CARD, pady=16, padx=24)
        header.pack(fill=tk.X)
        tk.Label(
            header,
            text=f"VoteMate — Voting Kiosk ({self.backend.kiosk_id})",
            font=("Segoe UI", 20, "bold"),
            bg=BG_CARD,
            fg=FG_PRIMARY,
        ).pack(side=tk.LEFT)
        mode_text = "LAN Connected" if self.backend.server_url else "Local Mode"
        mode_bg = ACCENT_GREEN if self.backend.server_url else "#475569"
        tk.Label(
            header,
            text=mode_text,
            font=("Segoe UI", 9, "bold"),
            bg=mode_bg,
            fg="#ffffff",
            padx=8,
            pady=3,
        ).pack(side=tk.LEFT, padx=(12, 0))
        tk.Label(
            header,
            text="F11: Fullscreen  |  Esc: Exit (Password)",
            font=("Segoe UI", 9),
            bg=BG_CARD,
            fg=FG_MUTED,
        ).pack(side=tk.RIGHT)

        if self.backend.election_status() != "open":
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

        self.house_banner = tk.Label(card, text="", font=("Segoe UI", 11, "bold"), pady=8)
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

        self.error_label = tk.Label(card, text="", font=("Segoe UI", 10), bg=BG_CARD, fg="#f87171", height=1)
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
        self.house_banner.config(text=f"Voting for {house.capitalize()} House", bg=bg, fg=fg)
        self._set_inline_error("")

    def _verify_and_continue(self) -> None:
        house = self.house_var.get()
        code = self.code_var.get().strip().upper()
        ok, message = self.backend.verify_code(house, code)
        if not ok:
            self._set_inline_error(message)
            self.toast.show(message, kind="warning")
            self.code_var.set("")
            return

        ballot_posts = self.backend.ballot_structure(house)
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
        place_background(self.container, self._bg_ballot)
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
        place_background(self.container, self._bg_confirm)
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
        selections = {post_id: var.get() for post_id, var in self.selection_vars.items()}
        ok, message = self.backend.submit_ballot(self.verified_house, self.verified_code, selections)
        if not ok:
            self.toast.show(message, kind="error", duration_ms=3500)
            self._build_entry_screen()
            return


        self._build_entry_screen()
        self.toast.show("Vote recorded anonymously. Thank you!", kind="success", duration_ms=3000)

    def _prompt_exit_password(self, _event: tk.Event | None = None) -> str:
        if not self.locked_active:
            if messagebox.askyesno("Quit", "Exit the voting kiosk?", parent=self.root):
                self.root.destroy()
            return "break"

        dialog = tk.Toplevel(self.root)
        dialog.title("Exit Password Required")
        dialog.geometry("380x190")
        dialog.configure(bg=BG_CARD)
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)

        tk.Label(
            dialog,
            text="Enter Exit Password or Super Admin Password:",
            font=("Segoe UI", 10, "bold"),
            bg=BG_CARD,
            fg=FG_PRIMARY,
        ).pack(pady=(18, 8))

        pw_var = tk.StringVar()
        entry = tk.Entry(dialog, textvariable=pw_var, show="*", font=("Segoe UI", 12), width=26)
        entry.pack(ipady=3, pady=(0, 6))
        entry.focus_set()

        err = tk.Label(dialog, text="", bg=BG_CARD, fg="#f87171", font=("Segoe UI", 9))
        err.pack()

        def try_close() -> None:
            ok, message = self.backend.close_clean(pw_var.get())
            if not ok:
                err.config(text=message)
                pw_var.set("")
                return
            dialog.destroy()
            self.root.destroy()

        entry.bind("<Return>", lambda _: try_close())
        btns = tk.Frame(dialog, bg=BG_CARD)
        btns.pack(pady=10)
        tk.Button(btns, text="Cancel", bg="#475569", fg="#ffffff", relief=tk.FLAT, width=10, command=dialog.destroy).pack(
            side=tk.LEFT, padx=6
        )
        tk.Button(btns, text="Exit Kiosk", bg=ACCENT_RED, fg="#ffffff", relief=tk.FLAT, width=12, command=try_close).pack(
            side=tk.LEFT, padx=6
        )
        return "break"


def main() -> None:
    root = tk.Tk()
    VotingKioskApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
