from pathlib import Path
import sys
import tkinter as tk
from tkinter import ttk

BG_DARK = "#0f172a"
BG_CARD = "#1e293b"
BG_INPUT = "#0b1220"
BORDER_COLOR = "#334155"
FG_PRIMARY = "#f8fafc"
FG_MUTED = "#94a3b8"
ACCENT_BLUE = "#2563eb"
ACCENT_GREEN = "#16a34a"
ACCENT_RED = "#dc2626"
ACCENT_AMBER = "#d97706"

HOUSE_COLORS = {
    "yellow": ("#facc15", "#111827"),
    "green": ("#15803d", "#ffffff"),
    "red": ("#b91c1c", "#ffffff"),
    "blue": ("#1d4ed8", "#ffffff"),
}

TOAST_COLORS = {
    "success": (ACCENT_GREEN, "#ffffff"),
    "info": (ACCENT_BLUE, "#ffffff"),
    "warning": (ACCENT_AMBER, "#111827"),
    "error": (ACCENT_RED, "#ffffff"),
}


def get_asset_path(filename: str) -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / filename
    return Path(__file__).resolve().parent / filename


def load_bg_image(filename: str) -> object | None:
    path = get_asset_path(filename)
    if not path.exists():
        return None
    try:
        from PIL import Image

        return Image.open(path)
    except Exception:
        pass
    try:
        return tk.PhotoImage(file=str(path))
    except tk.TclError:
        return None


def place_background(parent: tk.Widget, image: object | None) -> tk.Label | None:
    if image is None:
        return None
    label = tk.Label(parent, borderwidth=0, bg=BG_DARK)
    label.place(x=0, y=0, relwidth=1, relheight=1)
    label.lower()

    if hasattr(image, "resize"):
        from PIL import Image, ImageTk

        state = {"after_id": None, "photo": None}

        def render(width: int, height: int) -> None:
            if width < 2 or height < 2 or not label.winfo_exists():
                return
            img_w, img_h = image.size
            scale = max(width / img_w, height / img_h)
            new_w = max(int(img_w * scale), width)
            new_h = max(int(img_h * scale), height)
            resized = image.resize((new_w, new_h), Image.Resampling.LANCZOS)
            left = max((new_w - width) // 2, 0)
            top = max((new_h - height) // 2, 0)
            cropped = resized.crop((left, top, left + width, top + height))
            photo = ImageTk.PhotoImage(cropped)
            state["photo"] = photo
            label.config(image=photo)
            label.image = photo

        def on_resize(event: tk.Event) -> None:
            if state["after_id"] is not None:
                try:
                    parent.after_cancel(state["after_id"])
                except tk.TclError:
                    pass
            w, h = event.width, event.height
            state["after_id"] = parent.after(40, lambda: render(w, h))

        parent.bind("<Configure>", on_resize, add="+")
        parent.update_idletasks()
        render(max(parent.winfo_width(), 960), max(parent.winfo_height(), 700))
    else:
        label.config(image=image)
        label.image = image
    return label


def apply_dark_theme(root: tk.Tk) -> None:
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure("TNotebook", background=BG_DARK, borderwidth=0)
    style.configure(
        "TNotebook.Tab",
        background=BG_CARD,
        foreground=FG_MUTED,
        padding=(16, 8),
        font=("Segoe UI", 10, "bold"),
        borderwidth=0,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", ACCENT_BLUE), ("active", "#334155")],
        foreground=[("selected", FG_PRIMARY), ("active", FG_PRIMARY)],
    )

    style.configure(
        "Treeview",
        background=BG_CARD,
        foreground=FG_PRIMARY,
        fieldbackground=BG_CARD,
        rowheight=28,
        font=("Segoe UI", 10),
        borderwidth=0,
    )
    style.configure(
        "Treeview.Heading",
        background="#0b1220",
        foreground=FG_PRIMARY,
        font=("Segoe UI", 10, "bold"),
        relief=tk.FLAT,
        padding=(8, 6),
    )
    style.map(
        "Treeview",
        background=[("selected", ACCENT_BLUE)],
        foreground=[("selected", FG_PRIMARY)],
    )
    style.configure(
        "Vertical.TScrollbar",
        background=BG_CARD,
        troughcolor=BG_DARK,
        arrowcolor=FG_PRIMARY,
        borderwidth=0,
    )


class Toast:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self._active: tk.Frame | None = None
        self._after_id: str | None = None

    def show(self, message: str, kind: str = "info", duration_ms: int = 2500) -> None:
        self.dismiss()
        bg, fg = TOAST_COLORS.get(kind, TOAST_COLORS["info"])
        frame = tk.Frame(
            self.root,
            bg=bg,
            padx=16,
            pady=10,
            highlightthickness=1,
            highlightbackground="#0f172a",
        )
        tk.Label(
            frame,
            text=message,
            bg=bg,
            fg=fg,
            font=("Segoe UI", 10, "bold"),
        ).pack()
        frame.place(relx=0.98, rely=0.96, anchor=tk.SE)
        frame.lift()
        self._active = frame
        self._after_id = self.root.after(duration_ms, self.dismiss)

    def dismiss(self) -> None:
        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
        if self._active is not None:
            try:
                self._active.destroy()
            except tk.TclError:
                pass
            self._active = None


def make_scrollable_frame(parent: tk.Widget, bg: str = BG_DARK) -> tuple[tk.Frame, tk.Frame]:
    wrapper = tk.Frame(parent, bg=bg)
    canvas = tk.Canvas(wrapper, bg=bg, highlightthickness=0)
    scrollbar = ttk.Scrollbar(wrapper, orient=tk.VERTICAL, command=canvas.yview)
    inner = tk.Frame(canvas, bg=bg)

    window_id = canvas.create_window((0, 0), window=inner, anchor=tk.NW)
    canvas.configure(yscrollcommand=scrollbar.set)

    def on_inner_configure(_event: tk.Event) -> None:
        canvas.configure(scrollregion=canvas.bbox("all"))

    def on_canvas_configure(event: tk.Event) -> None:
        canvas.itemconfigure(window_id, width=event.width)

    inner.bind("<Configure>", on_inner_configure)
    canvas.bind("<Configure>", on_canvas_configure)

    def on_mousewheel(event: tk.Event) -> None:
        if canvas.winfo_exists():
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    canvas.bind("<Enter>", lambda _: canvas.bind_all("<MouseWheel>", on_mousewheel))
    canvas.bind("<Leave>", lambda _: canvas.unbind_all("<MouseWheel>"))

    canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    return wrapper, inner
