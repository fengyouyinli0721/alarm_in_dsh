"""Deterministic animation regressions plus an opt-in real Tk smoke test."""

import heapq
import os
import re
import statistics
import time
import tkinter as tk
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import reminder


class FakeWindow:
    """A single-threaded virtual Tk event loop; no windows, sleep or screenshots."""

    def __init__(self):
        self.now = 0.0
        self.x, self.y = 908, 592
        self.frames = []
        self.alphas = []
        self.preparation = []
        self.bindings = {}
        self.queue = []
        self.cancelled = set()
        self.serial = 0
        self.destroyed = False

    def update_idletasks(self):
        pass

    def winfo_width(self):
        return 356

    def winfo_height(self):
        return 144

    def winfo_x(self):
        return self.x

    def winfo_y(self):
        return self.y

    def geometry(self, value):
        match = re.fullmatch(r"\d+x\d+([+-]\d+)([+-]\d+)", value)
        self.x, self.y = map(int, match.groups())
        self.frames.append((self.now, self.x))

    def attributes(self, name, value):
        self.alphas.append((self.now, value))

    def bind(self, name, callback, add=None):
        self.bindings[name] = callback

    def deiconify(self):
        self.preparation.append(("map", self.alphas[-1][1]))

    def update(self):
        self.preparation.append(("paint", self.alphas[-1][1]))

    def after(self, delay, callback):
        self.serial += 1
        heapq.heappush(self.queue, (self.now + delay / 1000, self.serial, callback))
        return self.serial

    def after_cancel(self, identifier):
        self.cancelled.add(identifier)

    def event_generate(self, name):
        self.bindings[name](SimpleNamespace(widget=self))

    def destroy(self):
        self.destroyed = True
        self.event_generate("<Destroy>")

    def advance(self, until):
        while self.queue and self.queue[0][0] <= until:
            due, identifier, callback = heapq.heappop(self.queue)
            if identifier not in self.cancelled:
                self.now = max(self.now, due)
                callback()
        self.now = until


class AnimationTests(unittest.TestCase):
    def setUp(self):
        self.window = FakeWindow()
        self.api = Mock()
        self.api.timeBeginPeriod.return_value = 0
        self.api.timeEndPeriod.return_value = 0
        for stub in (
            patch.object(reminder, "perf_counter", lambda: self.window.now),
            patch.object(reminder, "working_area", return_value=(0, 0, 1280, 760)),
            patch("ctypes.WinDLL", return_value=self.api, create=True),
        ):
            stub.start()
            self.addCleanup(stub.stop)

    def start(self, duration=reminder.DISPLAY_SECONDS):
        reminder.show_window(self.window, duration, sound=False, success=True)

    def test_first_frame_is_prepared_invisibly_and_fits_inside_screen(self):
        self.start()
        self.assertEqual(self.window.preparation, [("map", 0), ("paint", 0)])
        self.assertEqual(self.window.alphas[-1][1], 1)
        self.assertEqual(self.window.x + self.window.winfo_width(), 1280)
        self.window.advance(0.5)
        incoming = [x for _, x in self.window.frames]
        self.assertGreater(incoming[0], incoming[-1])
        self.assertTrue(all(a >= b for a, b in zip(incoming, incoming[1:])))

    def test_two_point_five_second_dwell_then_rightward_fade(self):
        self.assertEqual(reminder.DISPLAY_SECONDS, 2.5)
        self.start()
        self.window.advance(0.5)
        self.assertEqual(self.window.x, 908)
        self.assertEqual(self.api.timeEndPeriod.call_count, 1)
        hold_frames = len(self.window.frames)
        self.window.advance(2.9)
        self.assertEqual(len(self.window.frames), hold_frames, "No frames during dwell")
        self.assertFalse(self.window.destroyed)
        self.window.advance(3.1)
        self.assertGreater(self.window.x, 908)
        self.assertLess(self.window.alphas[-1][1], 1)
        self.window.advance(3.4)
        self.assertTrue(self.window.destroyed)
        outgoing = [x for _, x in self.window.frames[hold_frames:]]
        self.assertTrue(all(a <= b for a, b in zip(outgoing, outgoing[1:])))
        self.assertEqual(self.window.x, 1280)
        self.assertEqual(self.window.alphas[-1][1], 0)
        self.assertEqual(self.api.timeBeginPeriod.call_count, 2)
        self.assertEqual(self.api.timeEndPeriod.call_count, 2)

    def test_manual_close_interrupts_entrance_and_only_runs_once(self):
        self.start()
        self.window.advance(0.08)
        origin = self.window.x
        self.window.event_generate("<<Dismiss>>")
        self.window.event_generate("<<Dismiss>>")
        self.window.advance(0.5)
        self.assertTrue(self.window.destroyed)
        self.assertGreater(self.window.x, origin)
        self.assertEqual(self.window.x, 1280)
        self.assertEqual(self.api.timeBeginPeriod.call_count, 1)
        self.assertEqual(self.api.timeEndPeriod.call_count, 1)
        frame_count = len(self.window.frames)
        self.window.advance(10)
        self.assertEqual(len(self.window.frames), frame_count)

    def test_escape_cancels_dwell_and_moves_right(self):
        self.start()
        self.window.advance(1)
        self.window.event_generate("<Escape>")
        self.window.advance(2)
        self.assertEqual(self.window.x, 1280)
        self.assertTrue(self.window.destroyed)
        self.assertEqual(self.api.timeEndPeriod.call_count, 2)

    def test_zero_duration_stays_until_manually_closed(self):
        self.start(0)
        self.window.advance(30)
        self.assertFalse(self.window.destroyed)
        self.assertEqual(self.api.timeEndPeriod.call_count, 1)
        self.window.event_generate("<<Dismiss>>")
        self.window.advance(31)
        self.assertTrue(self.window.destroyed)

    def test_custom_duration_is_honored(self):
        self.start(1)
        self.window.advance(1.4)
        self.assertEqual(self.window.x, 908)
        self.assertFalse(self.window.destroyed)
        self.window.advance(2)
        self.assertTrue(self.window.destroyed)

    def test_external_destroy_releases_timer_and_cancels_frame(self):
        self.start()
        self.window.advance(0.1)
        self.window.destroy()
        frame_count = len(self.window.frames)
        self.window.advance(10)
        self.assertEqual(len(self.window.frames), frame_count)
        self.assertEqual(self.api.timeEndPeriod.call_count, 1)

    def test_timer_unavailable_still_closes(self):
        with patch("ctypes.WinDLL", side_effect=OSError, create=True):
            self.start(1)
            self.window.advance(2)
        self.assertTrue(self.window.destroyed)
        self.api.timeEndPeriod.assert_not_called()

    def test_late_frame_skips_backlog(self):
        self.start(0)
        self.window.now = 0.2
        self.window.advance(0.2)
        self.assertEqual(len(self.window.frames), 3)
        self.window.advance(0.5)
        self.assertEqual(self.window.x, 908)
        self.assertFalse(self.window.destroyed)


@unittest.skipUnless(os.environ.get("ALARM_TEST_REAL_TK") == "1", "Set ALARM_TEST_REAL_TK=1 for visible, silent smoke tests")
class RealTkTests(unittest.TestCase):
    def test_default_timeout_and_frame_timing(self):
        window, _, _ = reminder.make_window("自动关闭动画检查", "停留 2.5 秒后向右淡出；本次测试无声。", "success")
        left, top, right, bottom = reminder.working_area(window)
        positions, alphas, hold_started, errors = [], [], [], []
        original_geometry, original_attributes, original_after = window.geometry, window.attributes, window.after

        def check_layout(widget):
            self.assertTrue(widget.winfo_viewable(), str(widget))
            self.assertGreater(widget.winfo_width(), 1, str(widget))
            self.assertGreater(widget.winfo_height(), 1, str(widget))
            self.assertEqual(widget.cget("bg"), "white")
            if isinstance(widget, tk.Frame):
                self.assertEqual(int(widget.cget("highlightthickness")), 0)
            for child in widget.winfo_children():
                check_layout(child)

        def geometry(value=None):
            if value is not None:
                positions.append((time.perf_counter(), int(re.fullmatch(r"\d+x\d+([+-]\d+)[+-]\d+", value)[1])))
            return original_geometry(value)

        def attributes(*args):
            if args and args[0] == "-alpha" and len(args) == 2:
                if args[1] > 0 and len(alphas) == 1:
                    self.assertEqual(original_attributes("-alpha"), 0)
                    self.assertGreaterEqual(window.winfo_x(), left)
                    self.assertGreaterEqual(window.winfo_y(), top)
                    self.assertEqual(window.winfo_x() + window.winfo_width(), right)
                    self.assertLessEqual(window.winfo_y() + window.winfo_height(), bottom)
                    check_layout(window)
                alphas.append((time.perf_counter(), args[1]))
            return original_attributes(*args)

        def after(delay, callback=None, *args):
            if delay == 2500:
                hold_started.append(time.perf_counter())
            return original_after(delay, callback, *args)

        window.geometry, window.attributes, window.after = geometry, attributes, after
        window.report_callback_exception = lambda *args: (errors.append(args[1]), window.destroy())
        watchdog = original_after(9000, window.destroy)
        window.bind("<Destroy>", lambda event: window.after_cancel(watchdog) if event.widget is window else None, add="+")
        reminder.show_window(window, reminder.DISPLAY_SECONDS, sound=False, success=True)
        window.mainloop()
        self.assertFalse(errors)
        self.assertEqual(len(hold_started), 1)
        self.assertEqual([value for _, value in alphas[:2]], [0, 1])
        dwell = next(t for t, _ in alphas if t >= hold_started[0]) - hold_started[0]
        self.assertAlmostEqual(dwell, 2.5, delta=0.2)
        self.assertEqual(positions[-1][1], right)
        self.assertEqual(alphas[-1][1], 0)
        intervals = [(b[0] - a[0]) * 1000 for a, b in zip(positions, positions[1:]) if 0.001 < b[0] - a[0] < 0.1]
        print(f"\nMeasured dwell: {dwell:.3f}s; frame median {statistics.median(intervals):.1f}ms; p95 {sorted(intervals)[int((len(intervals)-1)*.95)]:.1f}ms")

    def test_both_buttons_work_during_entrance(self):
        for label in ("×", "知道了"):
            with self.subTest(button=label):
                window, _, _ = reminder.make_window("手动关闭动画检查", "点击确认或关闭时向右淡出。", "success")
                gone, errors, positions, origin, alphas = [], [], [], [], []
                right = reminder.working_area(window)[2]
                original_geometry, original_attributes = window.geometry, window.attributes
                def geometry(value=None):
                    if value is not None:
                        positions.append(int(re.fullmatch(r"\d+x\d+([+-]\d+)[+-]\d+", value)[1]))
                    return original_geometry(value)
                def attributes(*args):
                    if args and args[0] == "-alpha" and len(args) == 2:
                        alphas.append(args[1])
                    return original_attributes(*args)
                window.geometry, window.attributes = geometry, attributes
                window.bind("<Destroy>", lambda event, root=window: gone.append(True) if event.widget is root else None, add="+")
                window.report_callback_exception = lambda *args: (errors.append(args[1]), window.destroy())
                buttons = []
                def collect(widget):
                    if isinstance(widget, tk.Button):
                        buttons.append(widget)
                    for child in widget.winfo_children():
                        collect(child)
                collect(window)
                button = next(b for b in buttons if b.cget("text") == label)
                reminder.show_window(window, reminder.DISPLAY_SECONDS, sound=False, success=True)
                def click_twice():
                    origin.append(window.winfo_x())
                    button.invoke()
                    button.invoke()
                window.after(80, click_twice)
                watchdog = window.after(2000, window.destroy)
                window.bind("<Destroy>", lambda event, root=window: root.after_cancel(watchdog) if event.widget is root else None, add="+")
                window.mainloop()
                self.assertTrue(gone)
                self.assertFalse(errors)
                self.assertGreater(positions[-1], origin[0])
                self.assertEqual(positions[-1], right)
                self.assertEqual(alphas[-1], 0)


if __name__ == "__main__":
    unittest.main()
