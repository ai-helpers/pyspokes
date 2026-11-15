"""
Benchmark spoke discovery in the working tree against a base git ref (main by default).

Each version of the package is timed in its own subprocess, with the whole ``src/pyspokes``
tree of that version on the import path, so the two sides never share modules.
Recommended to use a big enough virtual environment to get meaningful results.
"""

import argparse
import io
import json
import logging
import os
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE_DIR = "src/pyspokes"


def run_worker(src_dir: Path, label: str, warmups: int, repetitions: int) -> None:
    """Time spoke discovery for the pyspokes package found in ``src_dir`` and print the result as JSON."""
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(f"[{label}] %(levelname)s: %(message)s"))
    logger = logging.getLogger("pyspokes")
    logger.handlers = [handler]
    logger.propagate = False

    import pyspokes

    loaded_from = Path(pyspokes.__file__).resolve()
    if not loaded_from.is_relative_to(src_dir.resolve()):
        raise RuntimeError(f"Expected pyspokes from {src_dir}, but it was imported from {loaded_from}")

    try:
        from pyspokes.loading.discovery import find_spoke_files
    except ImportError:
        # The base ref may predate the move of the discovery module into ``pyspokes.loading``, or its rename.
        try:
            from pyspokes.discovery import find_spoke_files  # type: ignore[import-not-found,no-redef]
        except ImportError:
            from pyspokes.plugin_discovery import find_spoke_files  # type: ignore[import-not-found,no-redef]

    for _ in range(warmups):
        find_spoke_files()

    samples = []
    candidate_count = None
    for _ in range(repetitions):
        start = time.perf_counter()
        candidates = find_spoke_files()
        samples.append((time.perf_counter() - start) * 1000)
        if candidate_count is None:
            candidate_count = len(candidates)
        elif candidate_count != len(candidates):
            raise RuntimeError("Candidate count changed during benchmark")

    print(
        json.dumps(
            {
                "median": statistics.median(samples),
                "mean": statistics.mean(samples),
                "min": min(samples),
                "max": max(samples),
                "candidates": candidate_count,
            }
        )
    )


def benchmark(src_dir: Path, label: str, warmups: int, repetitions: int) -> dict:
    """Run the benchmark for one version of the package in a dedicated subprocess."""
    env = {**os.environ, "PYTHONPATH": str(src_dir)}
    output = subprocess.check_output(
        [
            sys.executable,
            str(Path(__file__).resolve()),
            "--worker-src",
            str(src_dir),
            "--label",
            label,
            "--warmups",
            str(warmups),
            "--repetitions",
            str(repetitions),
        ],
        env=env,
        text=True,
    )
    return json.loads(output.strip().splitlines()[-1])


def extract_package(ref: str, destination: Path) -> Path:
    """Extract ``src/pyspokes`` as it exists at a git ref and return the extracted ``src`` directory."""
    archive = subprocess.check_output(["git", "archive", ref, PACKAGE_DIR], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(destination, filter="data")
    return destination / "src"


def main() -> None:
    """Run the working-tree versus base-ref benchmark."""
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument("--base", default="main", help="Git ref to compare the working tree against (default: main)")
    arguments.add_argument("--warmups", type=int, default=5)
    arguments.add_argument("--repetitions", type=int, default=30)
    arguments.add_argument("--worker-src", type=Path, help=argparse.SUPPRESS)
    arguments.add_argument("--label", default="", help=argparse.SUPPRESS)
    options = arguments.parse_args()

    if options.worker_src is not None:
        run_worker(options.worker_src, options.label, options.warmups, options.repetitions)
        return

    with tempfile.TemporaryDirectory() as temporary_directory:
        base_src = extract_package(options.base, Path(temporary_directory))
        results = [
            ("working tree", benchmark(ROOT / "src", "working tree", options.warmups, options.repetitions)),
            (options.base, benchmark(base_src, options.base, options.warmups, options.repetitions)),
        ]

    for label, result in results:
        print(
            f"{label}: median={result['median']:.3f} ms, mean={result['mean']:.3f} ms, "
            f"min={result['min']:.3f} ms, max={result['max']:.3f} ms, candidates={result['candidates']}"
        )

    print(f"ratio (working tree / {options.base}): {results[0][1]['median'] / results[1][1]['median']:.2f}x")


if __name__ == "__main__":
    main()
