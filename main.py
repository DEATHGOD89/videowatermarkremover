#!/usr/bin/env python3
import os
import sys
import traceback


def _is_headless():
    if sys.platform == 'linux' and not os.environ.get('DISPLAY'):
        return True
    try:
        import tkinter
        tkinter.Tk().destroy()
        return False
    except Exception:
        return True


def _pause():
    try:
        input("\nPress Enter to exit...")
    except EOFError:
        pass


if __name__ == '__main__':
    try:
        if '--cli' in sys.argv or len(sys.argv) > 1:
            from src.cli.commands import cli
            sys.argv = [a for a in sys.argv if a != '--cli']
            cli()
        else:
            if _is_headless():
                from src.cli.commands import create_parser
                parser = create_parser()
                parser.print_help()
                sys.exit(0)
            from src.gui.app import launch_gui
            launch_gui()
    except Exception:
        traceback.print_exc()
        _pause()
        sys.exit(1)
