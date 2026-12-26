"""Command line interface: argument parsing, orchestration and exit codes."""
import argparse
import io
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import NoReturn

from supplierguard import messages, options
from supplierguard.calculation import DEFAULT_THRESHOLDS, ReportRow, Thresholds, calculate_row
from supplierguard.csv_input import read_costs, read_store
from supplierguard.errors import ErrorCode, SupplierGuardError
from supplierguard.mapping import load_mapping
from supplierguard.matching import match_tables, split_unlisted
from supplierguard.report import (
    ensure_output_is_not_input, ensure_outputs_differ, render_report, render_unlisted, write_files)

EXIT_OK = 0
EXIT_FAILURE = 1
EXIT_INVALID = 2
_FAILURE_CODES = frozenset({ErrorCode.INPUT_ACCESS, ErrorCode.OUTPUT_ACCESS,
                            ErrorCode.INTERRUPTED, ErrorCode.INTERNAL_ERROR})


class _HelpFormatter(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None) -> None:
        super().add_usage(usage, actions, groups, messages.USAGE_PREFIX)


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        # argparse messages are English and may echo user input.
        raise SupplierGuardError(ErrorCode.INVALID_ARGUMENTS)


def main(argv: Sequence[str] | None = None) -> int:
    _tolerate_legacy_consoles()
    try:
        _run(_build_parser().parse_args(argv))
        return EXIT_OK
    except SupplierGuardError as caught:
        error = caught
    except KeyboardInterrupt:
        error = SupplierGuardError(ErrorCode.INTERRUPTED)
    except Exception:  # last resort: a traceback could expose customer data
        error = SupplierGuardError(ErrorCode.INTERNAL_ERROR)
    print(messages.format_error(error), file=sys.stderr)
    return EXIT_FAILURE if error.code in _FAILURE_CODES else EXIT_INVALID


def _run(arguments: argparse.Namespace) -> None:
    period = options.parse_period(arguments.previous_date, arguments.current_date,
                                  required=arguments.mapping is not None)
    thresholds = options.parse_thresholds(arguments.cost_up_pct, arguments.low_margin_pct)
    style = options.parse_output_format(arguments.output_format)
    inputs = [arguments.store, arguments.previous, arguments.current]
    if arguments.mapping is not None:
        inputs.append(arguments.mapping)
    ensure_output_is_not_input(arguments.output, inputs)
    if arguments.unlisted_output is not None:
        if arguments.mapping is None:
            raise SupplierGuardError(ErrorCode.UNLISTED_NEEDS_MAPPING, field=options.UNLISTED)
        ensure_output_is_not_input(arguments.unlisted_output, inputs)
        ensure_outputs_differ(arguments.output, arguments.unlisted_output)
    mapping = None if arguments.mapping is None else load_mapping(arguments.mapping)
    supplier_mapping = mapping.supplier if mapping else None
    store = read_store(arguments.store, mapping.store if mapping else None)
    previous = read_costs(arguments.previous, supplier_mapping)
    current = read_costs(arguments.current, supplier_mapping)
    outputs = []
    unlisted = ()
    if arguments.unlisted_output is not None:
        store, unlisted = split_unlisted(store, previous, current)
        outputs.append((arguments.unlisted_output, render_unlisted(unlisted, style)))
    rows = [calculate_row(variant, thresholds)
            for variant in match_tables(store, previous, current)]
    outputs.append((arguments.output, render_report(rows, style)))
    write_files(outputs)
    _print_summary(arguments.output, rows, thresholds, period)
    if store.skipped_rows:
        print(messages.SKIPPED.format(count=store.skipped_rows))
    if arguments.unlisted_output is not None:
        print(messages.UNLISTED.format(count=len(unlisted), path=arguments.unlisted_output))


def _print_summary(output: Path, rows: Sequence[ReportRow], thresholds: Thresholds,
                   period: tuple[date, date] | None) -> None:
    warned = sum(row.status != "OK" for row in rows)
    period_text = (messages.PERIOD_UNKNOWN if period is None else
                   messages.PERIOD.format(previous=period[0], current=period[1]))
    print(messages.SUCCESS.format(
        path=output, total=len(rows), warned=warned, cost_up=thresholds.cost_up_pct,
        low_margin=thresholds.low_margin_pct, period=period_text))


def _build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="supplierguard", description=messages.DESCRIPTION, add_help=False,
                     allow_abbrev=False, formatter_class=_HelpFormatter)
    group = parser.add_argument_group(messages.OPTIONS_TITLE)
    group.add_argument("-h", "--help", action="help", help=messages.HELP_HELP)
    for name, text in (("--store", messages.STORE_HELP), ("--previous", messages.PREVIOUS_HELP),
                       ("--current", messages.CURRENT_HELP), ("--output", messages.OUTPUT_HELP)):
        group.add_argument(name, type=Path, required=True, metavar="CSV", help=text)
    group.add_argument("--mapping", type=Path, metavar="CSV", help=messages.MAPPING_HELP)
    group.add_argument(options.UNLISTED, type=Path, metavar="CSV", help=messages.UNLISTED_HELP)
    group.add_argument(options.OUTPUT_FORMAT, metavar=messages.FORMAT_METAVAR,
                       help=messages.OUTPUT_FORMAT_HELP)
    # Plain strings here: options.py reports precise, stable error codes.
    group.add_argument(options.PREVIOUS_DATE, metavar=messages.DATE_METAVAR,
                       help=messages.PREVIOUS_DATE_HELP)
    group.add_argument(options.CURRENT_DATE, metavar=messages.DATE_METAVAR,
                       help=messages.CURRENT_DATE_HELP)
    group.add_argument(options.COST_UP, metavar=messages.PERCENT_METAVAR,
                       help=messages.COST_UP_HELP.format(default=DEFAULT_THRESHOLDS.cost_up_pct))
    group.add_argument(options.LOW_MARGIN, metavar=messages.PERCENT_METAVAR,
                       help=messages.LOW_MARGIN_HELP.format(
                           default=DEFAULT_THRESHOLDS.low_margin_pct))
    return parser


def _tolerate_legacy_consoles() -> None:
    """Escape Turkish letters a console code page lacks instead of failing."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")
