"""
ygo_auto_update.py  --  runs the updater with nobody at the keyboard (GitHub runs this every month).

  python program/ygo_auto_update.py cards            -> new cards + Forbidden Lists ("Check for new cards")
  python program/ygo_auto_update.py staples          -> every format's staples      ("Check Staples")
  python program/ygo_auto_update.py cards --force    -> run it even if it already worked this month

The real work is done by ygo_update.py and ygo_formats_update.py, the same code the offline page's buttons use.
This file only adds a memory: program/data/auto_update_status.json holds the last month each job worked, e.g.
    {"cards": "2027-01", "banlists": "2027-01", "staples": "2027-01"}
GitHub starts this on the 1st to the 7th of each month. A job that already worked this month is skipped, so days
2 to 7 only do something if an earlier day failed.

The program ends with 0 if everything worked and 1 if something failed (that is how GitHub knows).
"""
import json                                                 # reads and writes the status file
import sys                                                  # the words typed after the file name, and the exit number
import time                                                 # today's month

import ygo_formats_update as F                              # the Forbidden List and staples updaters
import ygo_paths as P                                       # where program/data is
import ygo_update as U                                      # the card updater

STATUS_FILE = P.DATA / "auto_update_status.json"            # the memory: which month each job last worked
CARDS, STATS = P.DATA / "cards.csv", P.DATA / "Stats.csv"   # the two files the card updater rebuilds


def this_month() -> str:                                    # function: the month we are in
    """The current month as text, e.g. '2027-01' (UTC, the clock GitHub's computers use)."""
    return time.strftime("%Y-%m", time.gmtime())            # %Y = year, %m = month


def load_status() -> dict:                                  # function: read the memory
    """{job: month it last worked}. Empty if the file isn't there yet."""
    return json.loads(STATUS_FILE.read_text(encoding="utf-8")) if STATUS_FILE.is_file() else {}  # no file yet = nothing done


def mark_done(job: str) -> None:                            # function: remember that a job worked
    """Write down that `job` worked this month."""
    status = load_status()                                  # what we already know
    status[job] = this_month()                              # this job: done this month
    STATUS_FILE.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")  # save it, one job per line


def is_done(job: str, force: bool) -> bool:                 # function: can this job be skipped?
    """True if `job` already worked this month (always False with --force)."""
    done = not force and load_status().get(job) == this_month()  # worked this month, and not told to repeat it?
    if done:                                                # yes:
        print(f"{job}: already updated this month, skipped", flush=True)  # say so in GitHub's log
    return done                                             # hand back the answer


def do_cards(force: bool) -> bool:                          # function: the cards and the Forbidden Lists
    """Update the cards, then the Forbidden Lists. Returns True if both are up to date."""
    if not is_done("cards", force):                         # the cards still need doing:
        lines = []                                          # a copy of the updater's log, so we can look through it

        def log(line) -> None:                              # inner function: show a line AND keep it
            """Print one log line straight away, and remember it."""
            print(line, flush=True)                         # flush = show it now, don't wait
            lines.append(str(line))                         # keep it for the check below

        if not U.run_update(CARDS, STATS, log=log):         # run the full card update; did it fail?
            return False                                    # yes: stop here (the old files are untouched)
        mark_done("cards")                                  # it worked: remember that
        # The card update also rebuilds the Forbidden Lists, but it carries on if they fail and only mentions it in
        # the log. So we look for that message.
        if not any("banlists not updated" in line for line in lines):  # no such message:
            mark_done("banlists")                           # the Forbidden Lists worked too
            return True                                     # everything is done
        force = True                                        # they failed: make the next lines try them once more
    if not is_done("banlists", force):                      # the Forbidden Lists still need doing:
        if not F.refresh_banlists(CARDS, log=log_now):      # refresh only them; did it fail?
            return False                                    # yes: tell GitHub
        mark_done("banlists")                               # it worked: remember that
    return True                                             # both are up to date


def do_staples(force: bool) -> bool:                        # function: every format's staples
    """Run Check Staples. Returns True if the staples are up to date."""
    if not is_done("staples", force):                       # they still need doing:
        if not F.refresh_staples(log=log_now):              # run it; did it fail?
            return False                                    # yes: tell GitHub
        mark_done("staples")                                # it worked: remember that
    return True                                             # up to date


def log_now(line) -> None:                                  # function: show a log line straight away
    """Print one log line without waiting, so GitHub's page shows the progress live."""
    print(line, flush=True)                                 # flush = show it now


JOBS = {"cards": do_cards, "staples": do_staples}           # the word typed -> the function that does it


if __name__ == "__main__":                                  # only when this file is run directly
    words = [w for w in sys.argv[1:] if w != "--force"]     # the job name (everything typed except --force)
    if len(words) != 1 or words[0] not in JOBS:             # no job, or one we don't know:
        sys.exit("Usage: python program/ygo_auto_update.py cards|staples [--force]")  # explain, and stop as 'failed'
    worked = JOBS[words[0]]("--force" in sys.argv)          # run the job
    print(f"{words[0]}: {'up to date' if worked else 'FAILED'}", flush=True)  # the summary line
    sys.exit(0 if worked else 1)                            # 0 = worked, 1 = failed
