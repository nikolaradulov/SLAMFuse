---
venue: IROS
year: 2024
repo: nikolaradulov__slamfuse
url: https://github.com/nikolaradulov/slamfuse
commit: 0f2378a
paper: A Framework for Reproducible Benchmarking and Performance Diagnosis of SLAM Systems
languages: C++, Python, Shell
ros: none
upstream_docker: "Dockerfile works (unchanged, 41 min with 3 jobs; it builds branch SLAMBench-conteinarisation)"
replication_files: docker/Dockerfile.demo, docker/demo/common.py, docker/demo/run_kitti.py, docker/demo/run_fuzz.py, docker/ate_pairing.patch
base_image: slamfuse/main (built from the upstream Dockerfile, FROM ubuntu:20.04)
gpu_required: "no"
data: "downloaded: KITTI raw drives 0016 (1.1 GB), 0027 (4.4 GB) and 0020 (4.5 GB) plus odometry poses from the public KITTI bucket that the repository's makefile uses (no account); TUM fr1_xyz (0.45 GB)"
demo: "slambench runs LOAM, F-LOAM, LeGO-LOAM and stereo ORB-SLAM3 on KITTI 04 and compares ATE RMSE with Fig. 2; second script: brightness and contrast fuzzing of ORB-SLAM3 on TUM fr1_xyz (Fig. 4 and 5)"
run_command: "docker build -t slamfuse/main . && docker build -f docker/Dockerfile.demo -t slamfuse/demo . && mkdir -p data && docker run --rm --user $(id -u) -v $PWD/data:/data slamfuse/demo"
result: partial
result_detail: "Fuzzing (Fig. 4, ORB-SLAM3, fr1_xyz) reproduced: mean ATE +0.071/+0.066 m at brightness -255/+255 (paper about 0.09), 0.000 at -100/+100. KITTI accuracy (Fig. 2) not: 2 of 8 cells of KITTI 04 and 07 within max(25 %, 0.10 m) in the framework log, 5 of 8 read as the authors' script reads it, 6 of 8 with correct time pairing; KITTI 06 (one run) 0 of 4"
fixes: "algorithm images merged into one image (same commits and flags, shared Eigen/FLANN/PCL/OpenCV/Pangolin); GTSAM tests and unstable part not built; fuzzing built from branch image_filter with nikolaradulov/orbslam3-slambench, nlohmann-json3-dev added, fixed 30 s wait per run removed; no upstream file edited"
image_size: 10.7 GB (upstream image 7.1 GB)
build_minutes: 58
work_minutes: 195
date: "2026-12-22"
---

## Summary

SLAMFuse extends SLAMBench 3 with LiDAR sensors, Docker volumes per algorithm and dataset, and a fuzzing mechanism
that perturbs the images of chosen frames. The upstream Dockerfile builds unchanged, and four of the paper's algorithms
(LOAM, F-LOAM, LeGO-LOAM, ORB-SLAM3) run in the framework on KITTI.

- **Fuzzing (Fig. 4 and 5, ORB-SLAM3 on TUM fr1_xyz): reproduced.** Brightness of -100 or +100 changes the mean ATE by
  0.0000 m, -255 and +255 raise it by 0.071 m and 0.066 m (paper: about 0.09 m). Contrast -255 raises it by 0.068 m,
  contrast +255 does not (0.0001 m), the asymmetry that the paper reports.
- **KITTI accuracy (Fig. 2): the criterion fails.** The ATE RMSE in the last row of the framework's log is within the
  tolerance for 2 of 8 cells (KITTI 04 and 07). Two time-stamp effects in the published code explain KITTI 04: read as
  the authors' `scripts/visualize.py` reads the log, 5 of 8 cells agree; with poses paired to the nearest ground truth
  in time, 6 of 8. On KITTI 07, LOAM (0.80 m against 0.60 m) and ORB-SLAM3 (1.2-1.5 m against 0.59 m) stay worse than
  the paper. On KITTI 06, an extra sequence with one run, no cell agrees: the LiDAR methods have 4.3-6.1 m (paper
  0.8-1.1 m) and ORB-SLAM3 1.6 m (paper 3.1 m). The cause is not known.

Table III, Table IV, Table V, KISS-ICP, LSD-SLAM, ElasticFusion and the UZH-FPV diagnosis were not reproduced
(reasons in Limitations).

## Repository

- `framework/` (C++ library, `slambench`, `dataset-generator`), `docker/algorithms/<name>/Dockerfile` (one image and
  one volume per algorithm), `scripts/algorithm-vol.sh`, `starter.py` (composes `docker run` lines).
- The root `Dockerfile` clones and builds branch `SLAMBench-conteinarisation`; the default branch is `SLAMFuse`.
- Issue 30 (open): the fuzzing mechanism is only on branch `image_filter`. Issue 33: algorithms must increase
  `lib->frame_counter` for it; `nikolaradulov/orbslam3-slambench` does, `yuhaozhang7/orbslam3-slamfuse` does not.
  Issue 31: fuzzing breaks the LiDAR algorithms. Issue 35 (open): a script to reproduce a paper experiment is planned.
  Issue 32: no Docker support for the GPU algorithms (ElasticFusion).
- The algorithms are in `yuhaozhang7/{loam,floam,legoloam,orbslam3}-slamfuse`, branch `slamfuse`.

## Steps

1. Read the README, the issues (open and closed), all five branches and the paper (arXiv 2410.04242). The README's
   `chmod 777` of the Docker socket and `docker system prune` were not run. `starter.py` and `algorithm-vol.sh` create
   containers and volumes with generic names, so they were read but not used; the demo calls the same binaries.
2. Reference values: Fig. 2 has no table, so its bars were measured in the embedded 2669 x 843 image (one pixel is
   about 0.01 m on the two sequences) and multiplied by the trajectory length printed under each group.
3. **Pass criteria, written before the first SLAM run and not changed:**
   - A (Fig. 2): final ATE RMSE of the framework, median of at least 2 runs, within max(25 %, 0.10 m) of the paper for
     at least 6 of 8 cells (4 algorithms, KITTI 04 and 07).
   - B (Fig. 4, ORB-SLAM3, fr1_xyz): 5 repeats per value, mean ATE minus the unperturbed mean ATE below 0.01 m in size
     at -100 and +100, and above 0.03 m (or failure) at -255 and +255.
   - LOAM with the authors' sequential config (`configs.yaml`), because the paper says the algorithms run sequentially;
     ORB-SLAM3 with `-m stereo` (`auto` would also choose stereo: the KITTI `.slam` file has no IMU by default).
4. Built the upstream Dockerfile unchanged. It uses `make -j$(nproc - 2)`; the build was limited to 5 visible CPUs
   (3 jobs) and a quota of 3 CPUs. It succeeded in 41 min.
5. Wrote `docker/Dockerfile.demo` on top of it (17 min). All four algorithms, branch `image_filter` and its ORB-SLAM3
   compiled at the first attempt.
6. First run on KITTI 04: 0 of 4 cells. Two causes were found in the published code:
   - *Frames after the ground truth.* Raw drive 0016 has 279 frames, the odometry ground truth 271. The framework goes
     on aligning against the last ground-truth pose: LOAM has 0.319 m at frame 271 and 0.542 m at frame 279.
     `scripts/visualize.py` skips rows with nan (lines 60-61) and, when it gets the ground truth (`-gt`), stops at its
     length (lines 76-77), so numbers read that way do not have this error.
   - *Pairing by time stamp.* `ATEMetric.cpp:85` takes the first ground-truth pose at or after the estimated pose. An
     ORB-SLAM3 pose carries the time of the last image received, and the right image of KITTI is stamped later
     than the left one, mostly by about 1 us, in 164 of 279 frames (drive 0016) and 464 of 1106 (0027); those poses are
     compared with the next ground-truth pose, about 1.4 m further on. Test: with the left image times for both cameras (`--left-times`), read as `visualize.py`
     does, ORB-SLAM3 goes from 1.13-1.15 m to 0.162 and 0.174 m (Fig. 2: 0.17 m). `KITTI.cpp:228` has a commented-out line
     that reads the left times for every camera. Did the authors use it for the paper? Not confirmed.
   The demo now prints three readings; the criterion still uses the last row.
7. KITTI 07 (2 runs), fuzzing (25 runs), then diagnostics: contrast, ORB-SLAM3 with 2000 features and 10 Hz (the
   wrapper's defaults are 1000 and 40 Hz), LOAM with the library's default multi-thread config, KITTI 06 (1 run).
8. The third reading first paired pose i with ground truth i. ORB-SLAM3 can start one frame late in the log, so it
   was changed to the nearest left-image time and all logs were read again (`eval_final.log`). No count changed.

## Result

KITTI, ATE RMSE in m (`run2_kitti04.log`, `run2_kitti07.log`, `eval_final.log`; median of 2 runs):

| Sequence | Algorithm | Paper, Fig. 2 | Last row (criterion A) | Read as `visualize.py` | Paired by nearest time |
| --- | --- | --- | --- | --- | --- |
| 04 | LOAM | 0.39 | 0.542 (outside) | 0.319 | 0.313 |
| 04 | F-LOAM | 0.22 | 0.531 (outside) | 0.286 | 0.279 |
| 04 | LeGO-LOAM | 0.51 | 0.645 (outside) | 0.466 | 0.462 |
| 04 | ORB-SLAM3 | 0.17 | 1.327 (outside) | 1.140 (outside) | 0.158 |
| 07 | LOAM | 0.60 | 0.800 (outside) | 0.800 (outside) | 0.799 (outside) |
| 07 | F-LOAM | 0.68 | 0.825 | 0.825 | 0.825 |
| 07 | LeGO-LOAM | 0.91 | 0.925 | 0.924 | 0.924 |
| 07 | ORB-SLAM3 | 0.59 | 1.391 (outside) | 1.392 (outside) | 1.343 (outside) |
| | **within** | | **2 of 8: FAIL** | 5 of 8 | 6 of 8 |

LOAM and F-LOAM gave the same values in both runs; LeGO-LOAM differed by 0.01 m on KITTI 04. ORB-SLAM3 varied:
1.504 and 1.278 m on KITTI 07.

KITTI 06, extra sequence outside the criterion, one run (`run_kitti06.log`), last row of the log:

| Algorithm | Paper, Fig. 2 | Ours |
| --- | --- | --- |
| LOAM | 0.86 | 4.258 (outside) |
| F-LOAM | 0.84 | 6.067 (outside) |
| LeGO-LOAM | 1.11 | 5.684 (outside) |
| ORB-SLAM3 | 3.11 | 1.601 (outside, better than the paper) |

The other two readings give the same verdicts. The three LiDAR trajectories are accurate over 100 frames (0.04-0.22 m
RMSE after alignment) and drift sideways over the whole sequence; F-LOAM and LeGO-LOAM agree with each other within
0.6 m. Is it a systematic error of the raw scans or a setting that the authors changed? Not confirmed.

Diagnostics on KITTI 07: ORB-SLAM3 with 2000 features and 10 Hz gave 1.368 and 1.248 m in the last row, so these settings do not explain the gap. LOAM
with `multi-thread.yaml` 0.997 m (one run; it aborted at exit, code -6, after writing all rows).

Fuzzing (`run_fuzz.log`, `run_contrast.log`): ORB-SLAM3 RGB-D on fr1_xyz, three random 31-frame windows (93 of 798
frames), 5 repeats (contrast: 3).

| Perturbation | Mean ATE per run (m) | Difference from unperturbed | Paper |
| --- | --- | --- | --- |
| none | 0.0080-0.0083 | | |
| brightness -255 | 0.052, 0.076, 0.118, 0.108, 0.042 | +0.0709 | about 0.09 |
| brightness -100 | 0.0079-0.0086 | +0.0000 | about 0 |
| brightness +100 | 0.0079-0.0084 | -0.0000 | about 0 |
| brightness +255 | 0.032, 0.076, 0.117, 0.112, 0.033 | +0.0657 | about 0.09 |
| contrast -255 | 0.034 to 0.117 (3 runs) | +0.0676 | about 0.09 |
| contrast +255 | 0.0080-0.0087 | +0.0001 | about 0 |

The image metrics that the run writes show the perturbation: exactly the 93 chosen frames have brightness 0 at -255
(checked in runs 1 and 5).

The size of the increase depends on the run: a last check of the final image with a single repeat at -255
(`final_check.log`, same first window set) gave +0.025 m, below the 0.03 m limit that applies to the mean of 5.

```
[demo] brightness -255: MeanATE - baseline = +0.0709 m (Fig. 4: 0.09) ok
[demo] brightness -100: MeanATE - baseline = +0.0000 m (Fig. 4: 0.00) ok
[demo] brightness +100: MeanATE - baseline = -0.0000 m (Fig. 4: 0.00) ok
[demo] brightness +255: MeanATE - baseline = +0.0657 m (Fig. 4: 0.09) ok
[demo] RESULT: PASS
```

The default demo (KITTI 04) ends with `[demo] RESULT: FAIL (3 of 4 needed, last row)`; this is the honest outcome of
criterion A.

## Evaluation patch (not applied in the image)

`docker/ate_pairing.patch` changes the framework in two places: `ATEMetric.cpp` compares each pose with the ground truth
nearest in time (instead of the next one), and both the metric and the alignment (`associate` in
`TrajectoryAlignmentMethod.cpp`) ignore poses more than 20 ms after the last ground-truth pose. It was applied to
`/slamfuse` in a container of the demo image, `slambench` was rebuilt, and the four algorithms ran again on KITTI 04
(2 runs, last row of the log, median):

| Algorithm | Paper, Fig. 2 | Published code | With the patch |
| --- | --- | --- | --- |
| LOAM | 0.39 | 0.542 | 0.319 |
| F-LOAM | 0.22 | 0.531 | 0.286 |
| LeGO-LOAM | 0.51 | 0.645 | 0.471 |
| ORB-SLAM3 | 0.17 | 1.327 | 0.168 (0.203 and 0.133) |

All four are then within the tolerance. This run was made after the results above and does not change criterion A.
KITTI 06 and 07 were not run with the patch. `RPEMetric.cpp:83` pairs the poses in the same way as `ATEMetric.cpp` and was not changed.

To repeat it, in a container of the demo image started with `--user 0` and this repository mounted at `/repo`:

```bash
cd /slamfuse && patch -p1 < /repo/docker/ate_pairing.patch && make -C build -j3 slambench
python3 /demo/run_kitti.py
```

## How to reproduce

```bash
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/nikolaradulov__slamfuse.git
cd nikolaradulov__slamfuse
docker build -t slamfuse/main .
docker build -f docker/Dockerfile.demo --build-arg JOBS=3 -t slamfuse/demo .
mkdir -p <data>
R="docker run --rm --user $(id -u) -v <data>:/data slamfuse/demo python3"
$R /demo/run_kitti.py                                        # KITTI 04, downloads 1.1 GB, about 8 min
$R /demo/run_kitti.py --left-times --algorithms orbslam3     # same time stamps for both cameras
$R /demo/run_kitti.py --seqs 07                              # downloads 4.4 GB, about 35 min
$R /demo/run_kitti.py --seqs 06 --runs 1                     # downloads 4.5 GB, about 20 min
$R /demo/run_fuzz.py                                         # Fig. 4, downloads 0.45 GB, about 25 min
$R /demo/run_fuzz.py --filter contrast --values -255 255     # Fig. 5
```

No GPU is needed.

## Limitations / notes

- Not run: Table III (Docker overhead: needs the algorithms on the bare host, and this host was shared, so timings
  would say little); Table IV (the Google Drive links of the synchronised Newer College and DARPA archives in
  `dataset-utils.makefile` return 404 on 2026-12-22; issue 37 reports a failed download in October 2024); Table V and Fig. 6; LSD-SLAM and ElasticFusion (no Docker file for ElasticFusion, issue 32); Fig. 7
  and 8; the KITTI sequences not listed above; fr1_desk; the other steps of the perturbation range.
- KISS-ICP is in Fig. 2 but has no Dockerfile in the repository and is not mentioned there. A SLAMBench wrapper from
  September 2023 exists in `nikolaradulov/kiss-icp-slambench`; it was not built.
- LeGO-LOAM ends every run with a segmentation fault during the clean-up (exit -11), after all rows are written.
- The paper does not give the ORB-SLAM3 or LOAM settings of Fig. 2, nor the evaluation of trajectory rows. Whether
  other settings explain KITTI 06 and 07 is open.
- ORB-SLAM3 is compiled with `-march=native`; build the image on the machine that runs it.
- The perturbation windows are random in the paper; here they come from a fixed seed (1).
- All containers ran with `--cpus=3` and builds with 3 jobs, on a host shared with other replications; run times are
  only indicative.

## Reviewer note (2026-12-22)

- All KITTI and fuzzing values agree with the run logs. The criteria were written before the first SLAM run; the later findings are added below them in the same file, and the pass limits did not change. `ATEMetric.cpp` advances to the first ground-truth pose at or after each estimated pose, as described.
- `partial`: the fuzzing result is reproduced for one algorithm and one sequence, with a large spread between runs (0.03 to 0.12 m at -255). The accuracy figure is not reproduced on KITTI 06 and only in part on 07. The paper values are bar heights read from a figure.
- The time-pairing effect is well supported: with the left image times for both cameras ORB-SLAM3 goes from about 1.14 m to 0.16-0.17 m on KITTI 04, the value of the figure. It does not explain KITTI 07.
- Tables III, IV and V and the other algorithms were not run.
