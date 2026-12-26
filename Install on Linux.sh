#!/bin/bash
# Right-click and choose "Run as a Program", or run it in a terminal.
exec /bin/bash "$(dirname "$0")/install.sh" "$@"
