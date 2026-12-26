"""A recording is on the disk as it happens, says how it ended, and warns before the card is full."""

import datetime
import io
import tempfile
import time
import unittest

import support  # noqa: F401 - it lets the tests find the tools
import monitor

ENOUGH = "65000,40000,120000,12000"
CALM, FULL = f"9000, 24576, 90, 70, 300, 1800,20000,1,9000,0,{ENOUGH}\n", f"23500, 24576, 99, 91, 350, 1700,9000,2,30000,0,{ENOUGH}\n"


class Program:
    def __init__(self, text):
        self.stdout = io.StringIO(text)

    def terminate(self):
        pass


class Monitor(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.said = []

    def watch(self, text):
        return monitor.CardWatch(self.temp.name, "a render", source=lambda: Program(text), say=self.said.append)

    def test_a_finished_job_has_its_peaks_and_its_end(self):
        with self.watch(CALM + CALM):
            pass
        text = monitor.describe_last_recording(self.temp.name)
        self.assertIn("most card memory, MB: 9000", text)
        self.assertIn("ended: finished", text)
        self.assertEqual(self.said, ["The card used at most 8.8 GB and reached 70 degrees."])

    def test_a_job_cut_off_by_a_crash_shows_its_last_readings(self):
        w = self.watch(CALM + FULL)
        w.__enter__()
        w.thread.join(5)  # and here the computer stops: nobody closes anything
        self.assertIn("still running", monitor.describe_last_recording(self.temp.name))
        text = monitor.describe_last_recording(self.temp.name, now=datetime.datetime.now() + datetime.timedelta(minutes=3))
        w.out.close()
        self.assertIn("NO END", text)
        self.assertIn("card_mb=23500", text)

    def test_a_card_that_is_nearly_full_or_hot_is_reported_once(self):
        with self.watch(FULL * 3):
            pass
        self.assertEqual(sum("nearly full" in s for s in self.said), 1)
        self.assertEqual(sum("The card is at 91" in s for s in self.said), 1)

    def test_memory_that_runs_out_is_reported_with_who_holds_it(self):
        with self.watch(CALM.replace("120000,12000", "42000,39000") * 2):
            pass
        self.assertEqual(sum("promised 39 of the 41 GB" in s and "editor holds 38 GB" in s for s in self.said), 1, self.said)
        self.assertIn("most promised memory, MB: 40000", monitor.describe_last_recording(self.temp.name))

    def test_a_lock_of_the_screen_is_noted_with_its_time(self):
        with self.watch(CALM + CALM.replace(",0,65000", ",1,65000") + CALM):
            pass
        text = monitor.describe_last_recording(self.temp.name)
        self.assertIn("screen locked at", text)
        self.assertIn("screen unlocked at", text)

    def test_a_card_that_tells_no_heat_is_recorded_all_the_same(self):
        with self.watch(f"9000,16384,73,,,,20000,1,9000,0,{ENOUGH}\n"):
            pass
        self.assertEqual(self.said, ["The card used at most 8.8 GB."])

    def test_a_card_that_falls_silent_is_reported(self):
        with monitor.CardWatch(self.temp.name, "a render", source=lambda: Program(CALM), say=self.said.append, silent=0.1):
            time.sleep(0.4)
        self.assertIn("warning: The card stopped answering", monitor.describe_last_recording(self.temp.name))

    def test_a_failed_job_names_its_error(self):
        with self.assertRaises(ValueError), self.watch(CALM):
            raise ValueError("no frames")
        self.assertIn("ended: ValueError: no frames", monitor.describe_last_recording(self.temp.name))

    def test_the_job_goes_on_where_nothing_can_be_read(self):
        def missing():
            raise FileNotFoundError("powershell.exe")

        with monitor.CardWatch(self.temp.name, "a render", source=missing, say=self.said.append):
            done = True
        self.assertTrue(done)
        self.assertIn("no readings", monitor.describe_last_recording(self.temp.name))


if __name__ == "__main__":
    unittest.main()
