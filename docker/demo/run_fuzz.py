#!/usr/bin/env python3
"""Fig. 4 (top left) of the SLAMFuse paper: brightness fuzzing of ORB-SLAM3 on TUM fr1_xyz (branch image_filter)."""
import argparse
import json
import os
import random
import shutil
import statistics
import sys
import tarfile

from common import DATA, OUT, fetch, last_value, read_table, run

NAME = "rgbd_dataset_freiburg1_xyz"
URL = "https://cvg.cit.tum.de/rgbd/dataset/freiburg1/%s.tgz" % NAME
FRAMES = 790  # RGB-D pairs that ORB-SLAM3 tracks in this sequence


def make_slam():
    slam = os.path.join(DATA, "TUM", NAME + ".slam")
    if os.path.exists(slam):
        return slam
    archive = os.path.join(DATA, "TUM", NAME + ".tgz")
    fetch(URL, archive)
    folder = os.path.join(DATA, "TUM", NAME + ".dir")
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    with tarfile.open(archive) as tar:
        for member in tar.getmembers():
            if member.name.startswith(("/", "..")) or not (member.isfile() or member.isdir()):
                sys.exit("[demo] unexpected archive member " + member.name)
        tar.extractall(folder)  # nosec B202 - members checked above
    code = run(["/slamfuse/build/bin/dataset-generator", "-d", "tum", "-i", os.path.join(folder, NAME),
                "-o", slam + ".part", "-grey", "true", "-rgb", "true", "-gt", "true", "-depth", "true",
                "-acc", "true"], os.path.join(OUT, "make_fr1xyz.log"))
    if code != 0:
        sys.exit("[demo] dataset-generator failed, see " + OUT)
    os.rename(slam + ".part", slam)
    shutil.rmtree(folder)
    return slam


def windows(rng, share):
    """Random 31-frame windows (1 s at 30 Hz), as generate_orbslam_pick in scripts/experiment/run_exp.py."""
    picked = []
    while len(picked) < max(1, round(FRAMES * share / 31)):
        num = rng.randint(16, FRAMES - 15)
        if all(abs(num - other) > 31 for other in picked):
            picked.append(num)
    return sorted(frame for num in picked for frame in range(num - 15, num + 16))


def config(path, kind, value, frames):
    settings = {"mean": 0, "standard_deviation": 0, "kernel_size": 0, "brightness": 0, "contrast": 0}
    settings[{"blur": "kernel_size"}.get(kind, kind)] = value
    with open(path, "w", encoding="utf-8") as out:
        json.dump({"frames": [{"id": f, "camera": [kind], "sensor_settings": {"camera": settings}} for f in frames]},
                  out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--filter", default="brightness", choices=["brightness", "contrast", "blur"])
    parser.add_argument("--values", nargs="+", type=int, default=[-255, -100, 100, 255])
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--share", type=float, default=0.10)
    opt = parser.parse_args()
    slam = make_slam()

    def one(tag, conf=None):
        stem = os.path.join(OUT, "fuzz_" + tag)
        cmd = ["/slamfuse_fuzz/build/bin/slambench", "-i", slam, "-load",
               "/deps/orbslam3_fuzz/lib/liborbslam3-original-library.so", "-m", "rgbd", "-o", stem + ".txt",
               "-img", stem + "_img.txt"]
        code = run(cmd + (["-enhance", conf] if conf else []), stem + ".log", timeout=900)
        rows = read_table(stem + ".txt")
        mean = last_value(rows, "MeanATE")
        with open(stem + ".log", encoding="utf-8", errors="replace") as log:
            lost = sum("Tracking failed!" in line for line in log)
        print("[demo] %-22s exit %d, %d frames, %d lost, MeanATE %.4f m, ATE RMSE %.4f m"
              % (tag, code, len(rows), lost, mean, last_value(rows, "ATE_RMSE")), flush=True)
        return mean

    os.makedirs(OUT, exist_ok=True)
    base = statistics.mean([one("base_%d" % i) for i in range(1, opt.runs + 1)])
    rng = random.Random(1)
    sets = [windows(rng, opt.share) for _ in range(opt.runs)]
    checks = []
    for value in opt.values:
        means = []
        for i, frames in enumerate(sets, 1):
            tag = "%s_%d_%d" % (opt.filter, value, i)
            conf = os.path.join(OUT, "fuzz_%s.json" % tag)
            config(conf, opt.filter, value, frames)
            means.append(one(tag, conf))
        diff = statistics.mean(means) - base
        note = ""
        if opt.filter == "brightness" and abs(value) in (100, 255):
            fine = (diff > 0.03 or diff != diff) if abs(value) == 255 else abs(diff) < 0.01
            checks.append(fine)
            note = " (Fig. 4: %s) %s" % ("0.09" if abs(value) == 255 else "0.00", "ok" if fine else "NOT ok")
        print("[demo] %s %+d: MeanATE - baseline = %+.4f m%s" % (opt.filter, value, diff, note), flush=True)
    if not checks:
        print("[demo] no pass criterion for these values (only brightness -255, -100, 100 and 255 have one)")
        return 0
    print("[demo] RESULT: " + ("PASS" if all(checks) else "FAIL"))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
