"""macOS GUI entry point with a local release verification mode."""

import sys

from profitradar.gui import main

if __name__ == "__main__":
    if sys.argv[1:] == ["--self-check"]:
        from profitradar.selfcheck import check_package
        check_package()
    else:
        main()
