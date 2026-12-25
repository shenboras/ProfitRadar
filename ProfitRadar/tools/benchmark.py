"""Repeatable, synthetic standard CSV and advertising benchmarks."""

from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
import tracemalloc

from profitradar.reports import _calculate as calculate, examples


def benchmark() -> None:
    count = 30000
    with TemporaryDirectory() as folder:
        path = Path(folder) / "orders.csv"
        header, *rows = examples("standard")["orders"].read_text().splitlines()
        with path.open("w") as stream:
            print(header, file=stream)
            for i in range(count):
                print(i, rows[i % len(rows)].split(",", 1)[1], sep=",", file=stream)
        for mode in ("standard", "ads"):
            times = []
            for _ in range(5):
                start = perf_counter()
                result = calculate(mode, {"orders": path})
                times.append(perf_counter() - start)
                assert result.reports[0].contribution == 6700 * (count // 6)
                del result
            tracemalloc.start()
            result = calculate(mode, {"orders": path})
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            print(f"{mode}: {count} rows, {median(times):.4f} s, {peak / 1048576:.2f} MiB")


def benchmark_excel() -> None:
    from openpyxl import load_workbook

    from profitradar.document import sections
    from profitradar.excel import write_excel

    data = sections(calculate("standard", examples("standard")), "standard", "tr")
    data[0].rows *= 500
    times = []
    with TemporaryDirectory() as folder:
        path = Path(folder) / "report.xlsx"
        for _ in range(3):
            start = perf_counter()
            write_excel(path, data)
            times.append(perf_counter() - start)
        book = load_workbook(path, read_only=True)
        assert book.active.max_row == 3012
        book.close()
    print(f"xlsx: 3000 rows, {median(times):.4f} s")


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser()
    parser.add_argument("--excel", action="store_true")
    if parser.parse_args().excel:
        benchmark_excel()
    else:
        benchmark()

