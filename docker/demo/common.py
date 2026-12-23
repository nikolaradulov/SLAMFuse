"""Helpers shared by the SLAMFuse demos: downloads, slambench runs and log parsing."""
import os
import shutil
import subprocess
import urllib.request

DATA = os.environ.get("DATA_DIR", "/data")
OUT = os.environ.get("OUT_DIR", os.path.join(DATA, "results"))


def fetch(url, path):
    """Download url to path unless the file is already there."""
    if os.path.exists(path):
        return
    if not url.startswith("https://"):
        raise ValueError("only https downloads: " + url)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    print("[demo] downloading", url, flush=True)
    part = path + ".part"
    with urllib.request.urlopen(url) as src, open(part, "wb") as dst:  # nosec B310 - https only
        shutil.copyfileobj(src, dst, 1 << 20)
    os.replace(part, path)


def run(cmd, log, timeout=None):
    """Run cmd with its output in the file log; return the exit code (-1 on timeout)."""
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log, "w", encoding="utf-8") as out:
        out.write(" ".join(cmd) + "\n")
        out.flush()
        try:
            return subprocess.run(cmd, stdout=out, stderr=subprocess.STDOUT, timeout=timeout, check=False).returncode
        except subprocess.TimeoutExpired:
            return -1


def read_table(path):
    """Rows of the slambench log file as dictionaries (the table starts at 'Frame Number')."""
    header, rows = None, []
    if not os.path.exists(path):
        return rows
    with open(path, encoding="utf-8", errors="replace") as lines:
        for line in lines:
            parts = line.rstrip("\n").split("\t")
            if parts[0] == "Frame Number":
                header = parts
            elif header and parts[0].isdigit():
                rows.append(dict(zip(header, parts)))
    return rows


def last_value(rows, key):
    """Last value of a column that is a number (rows after the end of the ground truth are nan)."""
    for row in reversed(rows):
        value = float(row.get(key) or "nan")
        if value == value:
            return value
    return float("nan")
