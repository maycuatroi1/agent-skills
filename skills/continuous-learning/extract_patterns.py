#!/usr/bin/env python3
# Retired: continuous-learning no longer extracts patterns. The hub Curator is the only
# learning loop, and corrections go through `evo-agents hub rule`. Arguments are ignored.
import sys


def main():
    print("continuous-learning is retired; use the hub Curator and `evo-agents hub rule`.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
