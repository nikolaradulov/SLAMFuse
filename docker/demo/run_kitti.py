#!/usr/bin/env python3
"""Fig. 2 of the SLAMFuse paper: ATE RMSE of LiDAR and stereo SLAM on KITTI, measured by the framework.

Three readings of the same run are printed:
  last row      ATE_RMSE of the last row that slambench writes (used for PASS/FAIL);
  visualize.py  as scripts/visualize.py reads the file: rows with nan are skipped and reading stops at the length of
                the ground truth. The raw drives have a few frames more than the odometry ground truth, and in those
                rows the framework goes on aligning against the last ground-truth pose;
  paired        every pose against the ground truth nearest in time, after a similarity alignment. The framework takes
                the first ground truth at or after the pose, so a pose stamped 1 us late (right camera of KITTI) is
                compared with the next ground-truth pose. --left-times gives both cameras the left times.
"""
import argparse
import io
import math
import os
import shutil
import statistics
import sys
import zipfile

import numpy as np

from common import DATA, OUT, fetch, last_value, read_table, run

BUCKET = "https://s3.eu-central-1.amazonaws.com/avg-kitti/"
POSES = os.path.join(DATA, "KITTI", "data_odometry_poses.zip")
# odometry sequence -> (raw drive, trajectory length printed in Fig. 2)
SEQS = {"04": ("2011_09_30_drive_0016", 393), "05": ("2011_09_30_drive_0018", 2205),
        "06": ("2011_09_30_drive_0020", 1232), "07": ("2011_09_30_drive_0027", 694),
        "10": ("2011_09_30_drive_0034", 919)}
# bar heights of Fig. 2 (ATE RMSE / trajectory length), digitised from the figure of the arXiv PDF
FIG2 = {"loam": {"04": .00100, "05": .00087, "06": .00070, "07": .00087, "10": .00193},
        "floam": {"04": .00055, "05": .00144, "06": .00068, "07": .00098, "10": .00166},
        "legoloam": {"04": .00129, "05": .00113, "06": .00090, "07": .00131, "10": .00347},
        "orbslam3": {"04": .00044, "05": .00266, "06": .00252, "07": .00085, "10": .00188}}
ARGS = {"loam": ["-configs", "/deps/loam/configs/configs.yaml"],
        "loam-mt": ["-configs", "/deps/loam/configs/multi-thread.yaml"],
        "floam": [], "legoloam": ["-configs", "/deps/legoloam/configs/HDL-64E.yaml"],
        "orbslam3": ["-m", "stereo"]}
READINGS = ("last row", "visualize.py", "paired")


def visualize_value(rows, gt_length):
    """ATE RMSE as extract_result_from_file in scripts/visualize.py reads it."""
    ate = float("nan")
    for row in rows:
        numbers = [float(row.get(key) or "nan") for key in ("ATE_RMSE", "MaxATE", "RPE_RMSE")]
        if any(math.isnan(x) for x in numbers):
            continue
        ate = numbers[0]
        if int(row["Frame Number"]) >= gt_length:
            break
    return ate


def paired_value(rows, times, truth):
    """ATE RMSE against the ground truth nearest in time, after a similarity (Umeyama) alignment."""
    stamps = np.array([float(row["Timestamp"]) for row in rows])
    if len(stamps) < 3:
        return float("nan")
    index = np.abs(stamps[:, None] - times[None]).argmin(1)
    keep = index < len(truth)
    est = np.array([[float(row[axis]) for axis in "XYZ"] for row in rows])[keep]
    ref = truth[index[keep]]
    est0, ref0 = est - est.mean(0), ref - ref.mean(0)
    left, values, right = np.linalg.svd(ref0.T @ est0 / len(est0))
    sign = np.diag([1.0, 1.0, np.sign(np.linalg.det(left) * np.linalg.det(right))])
    scale = np.trace(np.diag(values) @ sign) / (est0 ** 2).sum(1).mean()
    error = scale * (left @ sign @ right @ est0.T).T - ref0
    return float(np.sqrt((error ** 2).sum(1).mean()))


def ground_truth(seq):
    fetch(BUCKET + "data_odometry_poses.zip", POSES)
    with zipfile.ZipFile(POSES) as zf:
        return np.loadtxt(io.BytesIO(zf.read("dataset/poses/%s.txt" % seq)))[:, [3, 7, 11]]


def archive_of(seq):
    drive = SEQS[seq][0]
    archive = os.path.join(DATA, "KITTI", drive + "_sync.zip")
    fetch(BUCKET + "raw_data/%s/%s_sync.zip" % (drive, drive), archive)
    return archive


def left_camera_times(seq):
    """Seconds of the day of the left images, which are the times of the ground-truth poses in the .slam file."""
    drive = SEQS[seq][0]
    with zipfile.ZipFile(archive_of(seq)) as zf:
        text = zf.read("%s/%s_sync/image_00/timestamps.txt" % (drive[:10], drive)).decode()
    clock = [line.split()[1].split(":") for line in text.splitlines() if line.strip()]
    return np.array([3600 * int(h) + 60 * int(m) + float(s) for h, m, s in clock])


def make_slam(seq, left_times):
    """Build the .slam file as framework/makefiles/dataset-utils.makefile does."""
    drive = SEQS[seq][0]
    suffix = "_lefttimes" if left_times else ""
    slam = os.path.join(DATA, "KITTI", drive + "_sync" + suffix + ".slam")
    if os.path.exists(slam):
        return slam
    archive = archive_of(seq)
    folder = os.path.join(DATA, "KITTI", drive + "_sync.dir")
    shutil.rmtree(folder, ignore_errors=True)
    with zipfile.ZipFile(archive) as zf:
        zf.extractall(folder)
    inner = os.path.join(folder, drive[:10], drive + "_sync")
    for name in os.listdir(inner):
        os.rename(os.path.join(inner, name), os.path.join(folder, name))
    os.makedirs(os.path.join(folder, "poses"))
    with zipfile.ZipFile(POSES) as zf, open(os.path.join(folder, "poses", seq + ".txt"), "wb") as out:
        out.write(zf.read("dataset/poses/%s.txt" % seq))
    if left_times:
        shutil.copy(os.path.join(folder, "image_00", "timestamps.txt"),
                    os.path.join(folder, "image_01", "timestamps.txt"))
    code = run(["/slamfuse/build/bin/dataset-generator", "-d", "kitti", "-i", folder, "-o", slam + ".part"],
               os.path.join(OUT, "make_kitti%s%s.log" % (seq, suffix)))
    if code != 0:
        sys.exit("[demo] dataset-generator failed, see " + OUT)
    os.rename(slam + ".part", slam)
    shutil.rmtree(folder)
    return slam


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seqs", nargs="+", default=["04"], choices=sorted(SEQS))
    parser.add_argument("--algorithms", nargs="+", default=["loam", "floam", "legoloam", "orbslam3"],
                        choices=sorted(ARGS))
    parser.add_argument("--runs", type=int, default=2)
    parser.add_argument("--left-times", action="store_true")
    parser.add_argument("--evaluate-only", action="store_true", help="read the logs of earlier runs again")
    opt = parser.parse_args()

    good = [0, 0, 0]
    total = 0
    lines = []
    for seq in opt.seqs:
        truth = ground_truth(seq)
        times = left_camera_times(seq)
        slam = "" if opt.evaluate_only else make_slam(seq, opt.left_times)
        for alg in opt.algorithms:
            name = alg.split("-")[0]
            values = []
            for i in range(1, opt.runs + 1):
                stem = os.path.join(OUT, "kitti%s_%s%s_%d" % (seq, alg, "_lefttimes" if opt.left_times else "", i))
                code = "not run" if opt.evaluate_only else run(["/slamfuse/build/bin/slambench", "-i", slam, "-load",
                            "/deps/%s/lib/lib%s-original-library.so" % (name, name), "-o", stem + ".txt"]
                    + ARGS[alg], stem + ".log", timeout=3600)
                rows = read_table(stem + ".txt")
                values.append((last_value(rows, "ATE_RMSE"), visualize_value(rows, len(truth)),
                               paired_value(rows, times, truth)))
                print("[demo] KITTI%s %-13s run %d: exit %s, %d frames, ATE RMSE" % (seq, alg, i, code, len(rows)),
                      ", ".join("%s %.3f m" % pair for pair in zip(READINGS, values[-1])), flush=True)
            paper = FIG2[name][seq] * SEQS[seq][1]
            text = "[demo] KITTI%s %-13s Fig. 2: %.3f m" % (seq, alg, paper)
            for k, reading in enumerate(READINGS):
                ate = statistics.median(v[k] for v in values)
                within = abs(ate - paper) <= max(0.25 * paper, 0.10)
                good[k] += within
                text += " | %s %.3f %s" % (reading, ate, "ok" if within else "OUTSIDE")
            lines.append(text)
            total += 1
    print("\n".join(lines))
    print("[demo] within max(25 %, 0.10 m) of Fig. 2:",
          ", ".join("%s %d of %d" % (r, g, total) for r, g in zip(READINGS, good)))
    passed = good[0] >= 0.75 * total
    print("[demo] RESULT: %s (3 of 4 needed, last row)" % ("PASS" if passed else "FAIL"))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
