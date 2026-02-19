"""Main entry point for transcripter package."""
import multiprocessing

from transcripter.ui.cli import cli

if __name__ == "__main__":
    multiprocessing.freeze_support()
    cli()
