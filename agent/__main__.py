"""Work the queue with the UnderCover Agent: uv run -m agent [--limit 5] [CLM-1001]"""

import argparse
import sys
import uuid

from agent.claim import run
from agent.queue import work_queue


def main(args: list[str]) -> None:
    """Work the claim named on the command line, or the queue, up to a limit."""
    parser = argparse.ArgumentParser(prog="agent")
    parser.add_argument("claim_id", nargs="?", help="work only this claim")
    parser.add_argument("--limit", type=int, default=0, help="work at most this many")
    options = parser.parse_args(args)
    if options.claim_id:
        print(run(options.claim_id, str(uuid.uuid4())))
    else:
        work_queue(options.limit)


if __name__ == "__main__":
    main(sys.argv[1:])
