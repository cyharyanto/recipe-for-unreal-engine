#!/usr/bin/env python3
"""Keeps a trace of the graphics card and the memory, so that a crash can be explained afterwards.

  monitor.py [--project FOLDER]            record until Ctrl+C
  monitor.py report [--project FOLDER]     the peaks of the last recording, how it ended, and its last seconds

film.py records every render and every close view by itself. A renderer or a long build of your own needs a recording of its own:
start this beside it, or use CardWatch around it. Each reading is on the disk before the next one is taken, so the
last seconds outlive a blue screen. A recording that has no "end" stopped together with the computer or the tool.
For an NVIDIA card the readings come from nvidia-smi. For any other card Windows tells its memory and load, and heat and power
stay empty. The recordings stay in the project under Saved/Monitor.
"""

import csv
import datetime
import os
import pathlib
import subprocess
import sys
import threading
import time

from command_line import take_project
from memory import describe_shortage

READINGS = [
    "card_mb",
    "card_total_mb",
    "load_percent",
    "celsius",
    "watts",
    "clock_mhz",
    "free_memory_mb",
    "editors",
    "editors_mb",
    "locked",
    "memory_mb",
    "promised_mb",
    "promise_limit_mb",
    "editors_promised_mb",
]
COLUMNS = ["time", "event", *READINGS, "note"]
NEARLY_FULL = 0.92  # of the card's memory: beyond this a render may fail, and with some drivers take the computer along
HOT = 88  # degrees Celsius
SILENT = 8  # seconds: when a card does not even answer a question for this long, it has probably hung
STILL = 15  # seconds without a reading: after this a recording with no end counts as cut off
KEEP = 40  # recordings in one project

LOOP = r"""
$q = 'memory.used,memory.total,utilization.gpu,temperature.gpu,power.draw,clocks.gr'
$nvidia = [bool](Get-Command nvidia-smi.exe -ErrorAction SilentlyContinue)
$class = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0*'
$total = [int]((Get-ItemProperty $class -ErrorAction SilentlyContinue | Measure-Object 'HardwareInformation.qwMemorySize' -Maximum).Maximum / 1MB)
while ($true) {
  $c = if ($nvidia) { try { (& nvidia-smi.exe --query-gpu=$q --format=csv,noheader,nounits 2>$null | Select-Object -First 1) } catch { $null } } else {
    $u = (Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory | Measure-Object DedicatedUsage -Maximum).Maximum / 1MB
    $l = (Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine -Filter "Name LIKE '%engtype_3D'" | Measure-Object UtilizationPercentage -Sum).Sum
    "$([int]$u),$total,$([Math]::Min(100, [int]$l)),,,"
  }
  if (-not $c) { $c = ',,,,,' }
  $o = Get-CimInstance Win32_OperatingSystem
  $m = [int]($o.FreePhysicalMemory / 1024)
  $r = "$([int]($o.TotalVisibleMemorySize / 1024)),$([int](($o.TotalVirtualMemorySize - $o.FreeVirtualMemory) / 1024)),$([int]($o.TotalVirtualMemorySize / 1024))"
  $e = @(Get-Process UnrealEditor* -ErrorAction SilentlyContinue)
  $w = [int](($e | Measure-Object WorkingSet64 -Sum).Sum / 1MB)
  $p = [int](($e | Measure-Object PagedMemorySize64 -Sum).Sum / 1MB)
  $k = @(Get-Process LogonUI -ErrorAction SilentlyContinue).Count  # it runs while the screen is locked
  [Console]::Out.WriteLine("$c,$m,$($e.Count),$w,$k,$r,$p"); [Console]::Out.Flush()
  Start-Sleep -Milliseconds 1000
}
"""


def start_readings():
    """A running program that prints one line of readings about every second and a half."""
    return subprocess.Popen(
        ["powershell.exe", "-NoProfile", "-Command", LOOP],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        text=True,
    )


class CardWatch:
    """Records while a job runs:  with CardWatch(project.recordings, "render take1 at 1920"): ..."""

    def __init__(self, folder, job, source=start_readings, say=print, silent=SILENT):
        self.folder, self.job, self.source, self.say = pathlib.Path(folder), job, source, say
        self.warned, self.peak, self.running = set(), {}, None
        self.silent, self.over, self.heard, self.locked = silent, threading.Event(), None, None

    def write_row(self, event, readings=(), note=""):
        row = [datetime.datetime.now().isoformat(timespec="milliseconds"), event, *(list(readings) or [""] * len(READINGS)), note]
        with self.lock:
            if self.out.closed:
                return
            csv.writer(self.out).writerow(row)
            self.out.flush()
            os.fsync(self.out.fileno())  # on the disk now: the next second may be the one that never comes

    def __enter__(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        for old in sorted(self.folder.glob("*.csv"))[: -KEEP + 1]:
            old.unlink()
        self.file = self.folder / f"{datetime.datetime.now():%Y%m%d_%H%M%S_%f}.csv"
        self.lock, self.out = threading.Lock(), open(self.file, "w", newline="", encoding="utf-8")
        csv.writer(self.out).writerow(COLUMNS)
        self.write_row("start", note=self.job)
        try:
            self.running = self.source()
        except OSError as e:  # a trace is a help; the job goes on without it
            self.write_row("no readings", note=str(e))
            self.say("The monitor could not start, so this job leaves no trace of the card.")
            return self
        self.thread = threading.Thread(target=self.record_readings, daemon=True)
        self.thread.start()
        threading.Thread(target=self.warn_when_silent, daemon=True).start()
        return self

    def warn_when_silent(self):
        """Says so when the readings stop while the job still runs."""
        while not self.over.wait(self.silent / 4):
            if self.heard and time.monotonic() - self.heard > self.silent:
                self.warn_once(
                    "silence",
                    "The card stopped answering. Save your work. Unreal's log in Saved/Logs may name the pass, under 'GPU timeout'.",
                )
                return

    def record_readings(self):
        for line in self.running.stdout:
            readings = [x.strip() for x in line.strip().split(",")]
            if len(readings) == len(READINGS):
                self.heard = time.monotonic()
                self.write_row("reading", readings)
                self.note_reading(readings)

    def note_reading(self, readings):
        """Keeps the peaks, notes when the screen is locked, and warns when the card or the memory is nearly full, or the card hot."""
        now = {k: number_or_none(v) for k, v in zip(READINGS, readings)}
        for k, v in now.items():
            if v is not None:
                self.peak[k] = max(v, self.peak.get(k, v))
        locked = bool(now["locked"])
        if locked != self.locked and (locked or self.locked is not None):
            self.write_row("screen", note="locked" if locked else "unlocked")
        self.locked = locked
        if now["card_mb"] and now["card_total_mb"] and now["card_mb"] > NEARLY_FULL * now["card_total_mb"]:
            self.warn_once(
                "memory", f"The card's memory is nearly full: {now['card_mb']:.0f} of {now['card_total_mb']:.0f} MB. Close other editors."
            )
        shortage = describe_shortage(
            now["memory_mb"], now["free_memory_mb"], now["promise_limit_mb"], now["promised_mb"], now["editors_promised_mb"]
        )
        if shortage:
            self.warn_once("main memory", shortage)
        if now["celsius"] and now["celsius"] > HOT:
            self.warn_once("heat", f"The card is at {now['celsius']:.0f} degrees.")

    def warn_once(self, kind, text):
        if kind not in self.warned:
            self.warned.add(kind)
            self.write_row("warning", note=text)
            self.say(text)

    def __exit__(self, kind, error, _):
        self.over.set()
        if self.running:
            self.running.terminate()
            self.thread.join(5)
        self.write_row("end", note=f"{kind.__name__}: {error}" if kind else "finished")
        self.out.close()
        if self.peak.get("card_mb"):
            heat = f" and reached {self.peak['celsius']:.0f} degrees" if "celsius" in self.peak else ""
            self.say(f"The card used at most {self.peak['card_mb'] / 1024:.1f} GB{heat}.")


def number_or_none(text):
    try:
        return float(text)
    except ValueError:
        return None


def describe_last_recording(folder, now=None):
    """The peaks, the warnings and the end as text. For a recording that was cut off, its last readings too."""
    files = sorted(pathlib.Path(folder).glob("*.csv"))
    if not files:
        return "Nothing has been recorded in this project yet."
    with open(files[-1], newline="", encoding="utf-8", errors="replace") as f:
        rows = [r for r in csv.DictReader(line.replace("\0", "") for line in f) if r.get("event")]
    if not rows:
        return f"{files[-1]} is empty."
    readings = [r for r in rows if r["event"] == "reading"]
    out = [f"{rows[0]['note']}, from {rows[0]['time']} to {rows[-1]['time']}"]
    for name, k, best in (
        ("card memory, MB", "card_mb", max),
        ("degrees", "celsius", max),
        ("watts", "watts", max),
        ("free memory, MB", "free_memory_mb", min),
        ("promised memory, MB", "promised_mb", max),
        ("memory of the editors, MB", "editors_promised_mb", max),
    ):
        values = [(number_or_none(r[k]), r["time"][11:19]) for r in readings if number_or_none(r.get(k) or "") is not None]
        if values:
            out.append(f"  {'most' if best is max else 'least'} {name}: {best(values)[0]:.0f} at {best(values)[1]}")
    out += [f"  {r['event']}: {r['note']}" for r in rows if r["event"] in ("warning", "no readings")]
    out += [f"  screen {r['note']} at {r['time'][11:19]}" for r in rows if r["event"] == "screen"]
    ended = rows[-1]["event"] == "end"
    quiet = ((now or datetime.datetime.now()) - datetime.datetime.fromisoformat(rows[-1]["time"])).total_seconds()
    if not ended and quiet < STILL:
        return "\n".join([*out, "  still running", f"  {files[-1]}"])
    out.append(f"  ended: {rows[-1]['note']}" if ended else "  NO END: the computer or the tool stopped here. The last readings:")
    if not ended:
        out += ["    " + " ".join(f"{k}={r.get(k)}" for k in ["time", *READINGS]) for r in readings[-8:]]
    return "\n".join(out + [f"  {files[-1]}"])


def main(arguments):
    if {"-h", "--help"} & set(arguments):
        print(__doc__)
        return
    project, words = take_project(arguments)
    if words == ["report"]:
        print(describe_last_recording(project.recordings))
        return
    if words:
        raise SystemExit(__doc__)
    print("Recording. Ctrl+C ends it.")
    with CardWatch(project.recordings, "by hand"):
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main(sys.argv[1:])
