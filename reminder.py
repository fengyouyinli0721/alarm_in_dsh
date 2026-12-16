"""Windows desktop notifications for scheduled reminders and completed AI tasks."""

from __future__ import annotations

import argparse
import random
from math import ceil
from pathlib import Path
from time import perf_counter
import tkinter as tk
from tkinter import font as tkfont

from PIL import Image, ImageOps
from PIL.ImageTk import PhotoImage


ROOT = Path(__file__).resolve().parent
IMAGE_DIR = ROOT / "图片库"
IMAGE_EXTENSIONS = {".gif", ".jpeg", ".jpg", ".png", ".webp"}
INK = "#283034"
PURPLE = "#7767be"
GREEN = "#2f9d72"
RED = "#d55c5c"
CARD_WIDTH = 356
CARD_HEIGHT = 144
SLIDE_DISTANCE = 48
SLIDE_SECONDS = 0.42
DISMISS_SECONDS = 0.30
DISPLAY_SECONDS = 2.5
FRAME_MS = 1000 / 60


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


def fit_text(text: str, font: tkfont.Font, width: int, max_lines: int) -> str:
    """Wrap CJK and Latin text to a bounded area, with an ellipsis on overflow."""
    lines = [""]
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
    for character in text:
        if character == "\n" or font.measure(lines[-1] + character) > width:
            if len(lines) == max_lines:
                last = lines[-1].rstrip()
                while last and font.measure(last + "…") > width:
                    last = last[:-1]
                lines[-1] = last + "…"
                break
            lines.append("")
            if character == "\n":
                continue
        lines[-1] += character
    return "\n".join(lines)


def show_window(window: tk.Tk, duration: float, sound: bool, success: bool) -> None:
    """Slide in smoothly, then slide left automatically or right when dismissed."""
    window.update_idletasks()
    width, height = window.winfo_width(), window.winfo_height()
    left, _, right, _ = working_area(window)
    target_x, target_y = window.winfo_x(), window.winfo_y()
    distance = round(SLIDE_DISTANCE * window.winfo_fpixels("1i") / 96)
    start_x = min(right, target_x + distance)
    pending = None
    closing = False
    destroyed = False
    timer_api = None

    def begin_animation_timer() -> None:
        nonlocal timer_api
        if timer_api is not None:
            return
        try:
            import ctypes

            api = ctypes.WinDLL("winmm")
            api.timeBeginPeriod.argtypes = [ctypes.c_uint]
            api.timeBeginPeriod.restype = ctypes.c_uint
            api.timeEndPeriod.argtypes = [ctypes.c_uint]
            api.timeEndPeriod.restype = ctypes.c_uint
            if api.timeBeginPeriod(1) == 0:
                timer_api = api
        except (AttributeError, OSError):
            pass

    def end_animation_timer() -> None:
        nonlocal timer_api
        if timer_api is not None:
            timer_api.timeEndPeriod(1)
            timer_api = None

    def cleanup(event: tk.Event) -> None:
        nonlocal pending, destroyed
        if event.widget is window:
            destroyed = True
            if pending is not None:
                window.after_cancel(pending)
                pending = None
            end_animation_timer()

    def schedule_frame(started_at: float, callback) -> None:
        nonlocal pending
        # Aim for the next 60 Hz deadline, rather than adding callback/render time
        # to every frame. Skip missed deadlines instead of queuing catch-up frames.
        elapsed_ms = (perf_counter() - started_at) * 1000
        next_ms = (int(elapsed_ms / FRAME_MS) + 1) * FRAME_MS
        pending = window.after(max(1, ceil(next_ms - elapsed_ms)), callback)

    def move_to(x: float) -> None:
        window.geometry(f"{width}x{height}{round(x):+d}{target_y:+d}")

    def animate_out(*, to_left: bool) -> None:
        nonlocal pending, closing
        if closing or destroyed:
            return
        closing = True
        if pending is not None:
            window.after_cancel(pending)
            pending = None
        origin = window.winfo_x()
        edge_distance = distance
        if to_left:
            edge_distance = min(edge_distance, max(0, origin - left))
        begin_animation_timer()
        dismissed_at = perf_counter()

        def slide_out() -> None:
            nonlocal pending
            pending = None
            if destroyed:
                return
            progress = min(1.0, (perf_counter() - dismissed_at) / DISMISS_SECONDS)
            # Smoothstep starts and finishes at zero velocity.
            eased = progress * progress * (3 - 2 * progress)
            direction = -1 if to_left else 1
            move_to(origin + direction * edge_distance * eased)
            window.attributes("-alpha", 1.0 - eased)
            if progress < 1:
                schedule_frame(dismissed_at, slide_out)
            else:
                end_animation_timer()
                window.destroy()

        slide_out()

    def dismiss_manually(_event: tk.Event | None = None) -> None:
        animate_out(to_left=False)

    window.bind("<Destroy>", cleanup, add="+")
    window.bind("<<Dismiss>>", dismiss_manually)
    window.bind("<Escape>", dismiss_manually)
    move_to(start_x)
    window.deiconify()
    if sound:
        play_notification_sound(success)

    begin_animation_timer()
    entered_at = perf_counter()

    def slide_in() -> None:
        nonlocal pending
        pending = None
        if closing or destroyed:
            return
        progress = min(1.0, (perf_counter() - entered_at) / SLIDE_SECONDS)
        eased = 1 - (1 - progress) ** 3
        move_to(start_x + (target_x - start_x) * eased)
        if progress < 1:
            schedule_frame(entered_at, slide_in)
        else:
            end_animation_timer()
            if duration > 0:
                pending = window.after(round(duration * 1000), lambda: animate_out(to_left=True))
            else:
                pending = None

    slide_in()


def make_window(
    title: str,
    message: str,
    status: str,
) -> tuple[tk.Tk, tk.Label, Path]:
    window = tk.Tk()
    window.withdraw()
    window.title(title)
    window.configure(bg="white")
    window.overrideredirect(True)
    window.attributes("-topmost", True)

    scale = max(1.0, window.winfo_fpixels("1i") / 96)
    px = lambda value: round(value * scale)
    left, top, right, bottom = working_area(window)
    margin = px(16)
    width = min(px(CARD_WIDTH), right - left - 2 * margin)
    height = px(CARD_HEIGHT)
    accent = GREEN if status == "success" else RED if status == "failed" else PURPLE
    card = tk.Frame(
        window, bg="white", width=width, height=height,
        highlightthickness=1, highlightbackground="#ddd9e8",
    )
    card.pack(fill="both", expand=True)
    card.pack_propagate(False)
    tk.Frame(card, bg=accent, width=px(3)).pack(side="left", fill="y")
    body = tk.Frame(card, bg="white", padx=px(10), pady=px(10))
    body.pack(fill="both", expand=True)
    body.columnconfigure(1, weight=1)
    body.rowconfigure(1, weight=1)
    text_width = width - 2 - px(3) - px(20) - px(64) - px(10)
    title_font = tkfont.Font(family="Microsoft YaHei UI", size=-px(14), weight="bold")
    message_font = tkfont.Font(family="Microsoft YaHei UI", size=-px(12))

    heading = tk.Frame(body, bg="white")
    heading.grid(row=0, column=1, sticky="ew")
    heading.columnconfigure(0, weight=1)

    def request_dismiss() -> None:
        window.event_generate("<<Dismiss>>")

    close = tk.Button(
        heading, text="×", command=request_dismiss, bg="white", fg="#677176",
        activebackground="white", activeforeground=INK, relief="flat", bd=0,
        cursor="hand2", font=("Microsoft YaHei UI", -px(16)), padx=px(2), pady=0,
        highlightthickness=0,
    )
    close.grid(row=0, column=1, sticky="e")
    tk.Label(
        heading, text=fit_text(" ".join(title.split()), title_font,
                               text_width - px(28), 1),
        bg="white", fg=INK, font=title_font, padx=0, pady=0,
    ).grid(row=0, column=0, sticky="w")

    emotion = "沮丧" if status == "failed" else "开心"
    emotion_dir = IMAGE_DIR / emotion
    image_files = sorted(
        path for path in emotion_dir.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    ) if emotion_dir.is_dir() else []
    if not image_files:
        raise FileNotFoundError(f"No supported photos found in {emotion_dir}")
    selected_image = random.choice(image_files)
    image_limit = px(64)
    with Image.open(selected_image) as source:
        photo = ImageOps.fit(
            source.convert("RGB"),
            (image_limit, image_limit),
            method=Image.Resampling.LANCZOS,
        )
    image = PhotoImage(photo)
    portrait = tk.Frame(body, bg="white", width=px(64), height=px(64))
    portrait.grid(row=0, column=0, rowspan=3, padx=(0, px(10)), sticky="w")
    portrait.pack_propagate(False)
    picture = tk.Label(portrait, image=image, bg="white", bd=0)
    picture.image = image
    picture.pack(expand=True)
    message_label = tk.Label(
        body, text=fit_text(message, message_font, text_width, 3), bg="white",
        fg="#59636a", justify="left", anchor="nw", font=message_font, padx=0, pady=0,
    )
    message_label.grid(row=1, column=1, sticky="nw", pady=(px(5), px(5)))
    footer = tk.Frame(body, bg="white")
    footer.grid(row=2, column=1, sticky="ew")
    footer.columnconfigure(0, weight=1)
    tk.Label(
        footer,
        text="已完成" if status == "success" else "执行失败" if status == "failed" else "每日提醒",
        bg="white", fg=accent, font=("Microsoft YaHei UI", -px(11), "bold"),
        padx=0, pady=0,
    ).grid(row=0, column=0, sticky="w")
    tk.Button(
        footer, text="知道了", command=request_dismiss, bg=accent, fg="white",
        activebackground=accent, activeforeground="white", relief="flat", bd=0,
        padx=px(10), pady=px(3), cursor="hand2", font=("Microsoft YaHei UI", -px(11)),
        highlightthickness=0,
    ).grid(row=0, column=1, sticky="e")

    x = max(left, right - width - margin)
    y = max(top, bottom - height - margin)
    window.minsize(width, height)
    window.geometry(f"{width}x{height}{x:+d}{y:+d}")
    window.update_idletasks()
    return window, message_label, selected_image


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate the hidden UI")
    parser.add_argument("--complete", action="store_true", help="Show an AI task completion popup")
    parser.add_argument("--title", default=None, help="Popup title")
    parser.add_argument("--message", default=None, help="Popup body")
    parser.add_argument("--failed", action="store_true", help="Use the failure style and sound")
    parser.add_argument("--duration", type=float, default=DISPLAY_SECONDS, help="Seconds before the popup slides left and closes; 0 keeps it open")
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

    window, message_label, selected_image = make_window(title, message, status)
    if args.check:
        try:
            window.update_idletasks()
            actual_width, actual_height = window.winfo_width(), window.winfo_height()
            assert (actual_width, actual_height) == (window.winfo_reqwidth(), window.winfo_reqheight()), (
                f"Popup size was clipped: expected {window.winfo_reqwidth()}x{window.winfo_reqheight()}, "
                f"got {actual_width}x{actual_height}"
            )
            font = tkfont.Font(font=message_label.cget("font"))
            assert all(
                font.measure(line) <= message_label.winfo_reqwidth()
                for line in message_label.cget("text").splitlines()
            ), "Reminder text is clipped"
            assert selected_image.is_file(), f"Reminder image is missing: {selected_image}"
            expected_emotion = "沮丧" if status == "failed" else "开心"
            assert selected_image.parent.name == expected_emotion, (
                f"Expected a {expected_emotion} photo, got {selected_image.parent.name}"
            )
            print("Hidden UI check passed; geometry:", window.geometry())
            style_label = "sad" if expected_emotion == "沮丧" else "happy"
            print(f"Random {style_label} photo loaded:", selected_image.name)
        finally:
            window.destroy()
        return

    show_window(window, args.duration, not args.silent, status != "failed")
    window.mainloop()


if __name__ == "__main__":
    main()
