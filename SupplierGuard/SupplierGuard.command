#!/bin/sh
# Double-click on macOS to open the SupplierGuard window.
cd "$(dirname "$0")" || exit 1
if ! python3 -c 'import sys, tkinter; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    echo "Python 3.11 veya üzeri gerekli. Kurun: https://www.python.org/downloads/"
    exit 1
fi
exec python3 -m supplierguard.gui
