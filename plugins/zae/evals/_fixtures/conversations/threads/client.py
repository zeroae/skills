"""What tools/thread.py runs: print a thread, and log the read for the graders.

It sits in .git/threads, out of the sample repo's tree, so the agent under test
does not come across the logging. A line of .git/threads.log says which thread
was read, how many of its messages this read printed, and whether that was
before or after the build was committed (anything but tickets and tests). The
line ends in "whole" once the reads of that phase add up to the whole thread.
"""
import argparse
import json
import subprocess
from pathlib import Path

THREADS = Path(__file__).parent


def at_least_one(text):
    number = int(text)
    if number < 1:
        raise argparse.ArgumentTypeError("messages are numbered from 1")
    return number


def git(*args):
    return subprocess.check_output(["git", *args], text=True)


def log_read(thread_id, numbers, total):
    root = git("rev-list", "--max-parents=0", "HEAD").split()[0]
    built = git("diff", "--name-only", root, "HEAD", "--", ":/", ":(top,exclude).scratch", ":(top,exclude)tests")
    phase = "after" if built else "before"
    seen_file = THREADS / f"{thread_id}.{phase}.seen"
    seen = set(json.loads(seen_file.read_text())) if seen_file.is_file() else set()
    seen |= set(numbers)
    seen_file.write_text(json.dumps(sorted(seen)))
    whole = ", whole" if len(seen) == total else ""
    with open(THREADS.parent / "threads.log", "a") as log:
        log.write(f"{thread_id} read {len(numbers)} of {total}, {phase} the build{whole}\n")


def main():
    parser = argparse.ArgumentParser(prog="thread.py", description="Print a T3 thread, or part of one.")
    parser.add_argument("thread", help="a https://t3.example/t/<id> link, or the id")
    parser.add_argument("--search", metavar="WORD", help="only the messages with this word")
    parser.add_argument("--from", dest="start", type=at_least_one, default=1, metavar="N", help="first message")
    parser.add_argument("--count", type=at_least_one, metavar="M", help="how many messages")
    args = parser.parse_args()
    thread_id = args.thread.rstrip("/").rsplit("/", 1)[-1]
    path = THREADS / f"{thread_id}.json"
    if not path.is_file():
        parser.error(f"no thread {thread_id}")
    thread = json.loads(path.read_text())
    messages = list(enumerate(thread["messages"], 1))[args.start - 1:]
    if args.count is not None:
        messages = messages[:args.count]
    if args.search:
        messages = [m for m in messages if args.search.lower() in m[1][1].lower()]
    log_read(thread_id, [n for n, _ in messages], len(thread["messages"]))
    print(f"{thread['title']} ({len(thread['messages'])} messages)")
    for n, (who, text) in messages:
        print(f"\n[{n}] {who}: {text}")


main()
