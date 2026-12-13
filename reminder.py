"""Windows desktop notifications for scheduled reminders and completed AI tasks."""

from __future__ import annotations

import argparse
from pathlib import Path
import tkinter as tk
from tkinter import font as tkfont


ROOT = Path(__file__).resolve().parent
IMAGE = ROOT / "图片库" / "dragon-girl-original-crayon.png"
INK = "#283034"
PURPLE = "#7767be"
GREEN = "#2f9d72"
RED = "#d55c5c"


def play_notification_sound(success: bool) -> None:
    """Play the standard Windows notification sound when available."""
    try:
        import winsound

        winsound.MessageBeep(
            winsound.MB_ICONASTERISK if success else winsound.MB_ICONEXCLAMATION
        )
    except (ImportError, RuntimeError):
        # The popup remains useful on non-Windows Python installations and in tests.
        pass


def working_area(window: tk.Tk) -> tuple[int, int, int, int]:
    """Return the primary monitor's usable area, excluding the taskbar."""
    try:
        import ctypes
        from ctypes import wintypes

        area = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(
            0x0030, 0, ctypes.byref(area), 0
        ):
            return area.left, area.top, area.right, area.bottom
    except (AttributeError, OSError):
        pass

    return 0, 0, window.winfo_screenwidth(), window.winfo_screenheight()


def make_window(
    title: str,
    message: str,
    status: str,
    duration: int,
    sound: bool,
) -> tuple[tk.Tk, tk.Label]:
    window = tk.Tk()
    window.withdraw()
    window.title(title)
    window.configure(bg="#e7e2f2")
    window.overrideredirect(True)
    window.attributes("-topmost", True)

    accent = GREEN if status == "success" else RED if status == "failed" else PURPLE
    card = tk.Frame(window, bg="white", padx=20, pady=16, highlightthickness=1,
                    highlightbackground="#ddd9e8")
    card.pack(fill="both", expand=True, padx=1, pady=1)
    card.columnconfigure(1, weight=1)

    close = tk.Button(
        card, text="×", command=window.destroy, bg="white", fg="#677176",
        activebackground="white", activeforeground=INK, relief="flat", bd=0,
        cursor="hand2", font=("Microsoft YaHei UI", 15), padx=2,
    )
    close.grid(row=0, column=1, sticky="ne")

    image = tk.PhotoImage(file=str(IMAGE))
    image = image.subsample(max(1, (max(image.width(), image.height()) + 175) // 176))
    picture = tk.Label(card, image=image, bg="white")
    picture.image = image
    picture.grid(row=0, column=0, rowspan=5, padx=(0, 18), sticky="n")

    text = tk.Frame(card, bg="white")
    text.grid(row=1, column=1, sticky="w")
    tk.Label(
        text, text=title, bg="white", fg=INK,
        font=("Microsoft YaHei UI", 16, "bold"),
    ).pack(anchor="w")
    message_label = tk.Label(
        text, text=message, bg="white", fg=INK, justify="left", wraplength=270,
        font=("Microsoft YaHei UI", 11),
    )
    message_label.pack(anchor="w", pady=(12, 0))
    tk.Label(
        card,
        text="已完成" if status == "success" else "执行失败" if status == "failed" else "每日提醒",
        bg="white", fg=accent, font=("Microsoft YaHei UI", 10, "bold"),
    ).grid(row=2, column=1, sticky="w", pady=12)
    tk.Button(
        card, text="知道了", command=window.destroy, bg=accent, fg="white",
        activebackground=accent, activeforeground="white", relief="flat", bd=0,
        padx=22, pady=7, cursor="hand2", font=("Microsoft YaHei UI", 10, "bold"),
    ).grid(row=3, column=1, sticky="e")

    window.bind("<Escape>", lambda event: window.destroy())
    window.update_idletasks()
    width, height = window.winfo_reqwidth(), window.winfo_reqheight()
    left, top, right, bottom = working_area(window)
    x = max(left, right - width - 24)
    y = max(top, bottom - height - 24)
    window.geometry(f"{width}x{height}+{x}+{y}")

    if sound:
        play_notification_sound(status != "failed")
    if duration > 0:
        window.after(duration * 1000, window.destroy)
    return window, message_label


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate the hidden UI")
    parser.add_argument("--complete", action="store_true", help="Show an AI task completion popup")
    parser.add_argument("--title", default=None, help="Popup title")
    parser.add_argument("--message", default=None, help="Popup body")
    parser.add_argument("--failed", action="store_true", help="Use the failure style and sound")
    parser.add_argument("--duration", type=int, default=8, help="Seconds before the popup closes; 0 keeps it open")
    parser.add_argument("--silent", action="store_true", help="Do not play a Windows notification sound")
    args = parser.parse_args()

    if args.duration < 0:
        parser.error("--duration must be zero or a positive number")

    is_completion = args.complete or args.title is not None or args.message is not None
    if is_completion:
        title = args.title or ("AI 任务失败" if args.failed else "AI 任务完成")
        message = args.message or (
            "任务执行失败，请检查 DSH 中的错误信息。"
            if args.failed else "任务已完成，可以回来查看结果了。"
        )
        status = "failed" if args.failed else "success"
    else:
        title = "每日签到提醒"
        message = "记得领取星驰和 OpenMinds\n的每日签到奖励。"
        status = "reminder"

    window, message_label = make_window(
        title, message, status, args.duration, not args.silent and not args.check
    )
    if args.check:
        try:
            window.update_idletasks()
            font = tkfont.Font(font=message_label.cget("font"))
            assert all(
                font.measure(line) <= message_label.winfo_reqwidth()
                for line in message_label.cget("text").splitlines()
            ), "Reminder text is clipped"
            assert IMAGE.is_file(), f"Reminder image is missing: {IMAGE}"
            print("Hidden UI check passed; geometry:", window.geometry())
            print("Image loaded:", IMAGE.name)
        finally:
            window.destroy()
        return

    window.deiconify()
    window.mainloop()


if __name__ == "__main__":
    main()
