"""Use the Flightway commands without the combined Turntable launcher."""

from argparse import ArgumentParser

from . import install, run

parser = ArgumentParser()
install(parser.add_subparsers(dest="cmd", required=True))
try:
    run(parser.parse_args())
except (ImportError, OSError, ValueError, RuntimeError) as error:
    parser.exit(1, f"Unable to finish. {error}\n")
