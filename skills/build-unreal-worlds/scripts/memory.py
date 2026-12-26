"""Says in time when the computer's memory runs out. Everything is in MB.

Windows promises programs more memory than they use, up to a limit: the memory chips and the paging file together. When that is
reached, any program may crash. An editor that has worked for many hours can hold most of it.
"""

NEARLY_ALL = 0.92  # of what Windows can promise: beyond this a long job may not come to its end
SLOW = 0.03  # of the memory chips: with less than this free, everything waits for the disk


def describe_shortage(total, free, limit, promised, editor):
    """One warning with its cure, or an empty string when there is enough. Numbers that nobody could read are None."""
    if limit and promised and promised > NEARLY_ALL * limit:
        what = f"Windows has promised {promised / 1024:.0f} of the {limit / 1024:.0f} GB of memory that it can give, and beyond that programs crash."
    elif total and free is not None and free < SLOW * total:
        what = f"Only {free / 1024:.1f} of {total / 1024:.0f} GB of memory are free, so everything gets slow."
    else:
        return ""
    held = f" The editor holds {editor / 1024:.0f} GB." if editor else ""
    return f"{what}{held} Before the next long job, save and restart this project's editor: ue.py quit, then ue.py launch."
