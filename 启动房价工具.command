#!/bin/zsh
cd "$(dirname "$0")" || exit 1
export PYTHONPATH=src
/usr/bin/arch -arm64 /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 -m house_price_tool.web_main
