# Widar3.0 data manifest

## Official documentation obtained
- File: `data/README_IEEE_DataPort.pdf` (7 pages), downloaded from IEEE DataPort documentation S3 signed URL on 2026-12-07 (Asia/Shanghai).
- Source page: https://ieee-dataport.org/open-access/widar-30-wifi-based-activity-recognition-dataset
- DOI: 10.21227/7znf-qp86

## Verbatim date → Room# → named environment (from README)

CSI archive table maps each zip date to Room# (README "Dataset Description" table). Floor Plan section names the rooms:

> Room#1 - Classroom
> Room#2 - Hall
> Room#3 - Office

Derived mapping used in `date_environment_map.csv`:

| date (zip prefix) | Room# | environment |
|---|---|---|
| 20181109, 20181112, 20181115, 20181116, 20181121, 20181130 | 1 | classroom |
| 20181117, 20181118, 20181127, 20181128, 20181204, 20181205, 20181208, 20181209 | 2 | hall |
| 20181211 | 3 | office |

Filename format (README): `id-a-b-c-d-Rx.dat` where **a = gesture type**, b = torso location, c = face orientation, d = repetition, Rx = receiver. This contradicts the user's scaffold claim that the second field is room ID.

## Gesture IDs (official, date-dependent)
Gesture numbering is **not** global. Prefer dates where codes 1–6 match Push&Pull / Sweep / Clap / Slide / Draw-O / Draw-Zigzag for cross-room experiments:

- `CSI/20181130.zip` (Room#1 classroom): 1 Push&Pull; 2 Sweep; 3 Clap; 4 Slide; 5 Draw-O(Horizontal); 6 Draw-Zigzag(Horizontal); (+7..9 other)
- `CSI/20181204.zip` (Room#2 hall): same 1–6 meanings as 20181130
- `CSI/20181211.zip` (Room#3 office): 1 Push&Pull; 2 Sweep; 3 Clap; 4 Slide; 5 Draw-O(Horizontal); 6 Draw-Zigzag(Horizontal)

`CSI/20181209.zip` (hall) has user6 with those 1–6 meanings but user2 only Push&Pull — use carefully.

## Download sources (credentials omitted from this public copy)
Official access details (FTP host, account names, Baidu share extraction codes, and similar) are listed on the project / IEEE DataPort download pages and in the dataset authors' documentation. **Do not hard-code credentials in this repository.** Obtain current access instructions from:

- IEEE DataPort: https://ieee-dataport.org/open-access/widar-30-wifi-based-activity-recognition-dataset (DOI 10.21227/7znf-qp86)
- Links and mirrors referenced in the official README (`data/README_IEEE_DataPort.pdf`)

Status notes from a 2026-12-07 (Asia/Shanghai) fetch attempt (without repeating credentials):

| Source | Result |
|---|---|
| Official FTP endpoint documented by the dataset authors | TCP connect timeout (~10–60s) |
| Official Baidu Disk shares listed in author slides / README | Share links reported as missing / unavailable at that time |
| IEEE DataPort open-access page | README downloadable via short-lived signed S3 URL. **Dataset Files** field empty when logged out; CSI zips not exposed without account |
| Hugging Face / Zenodo / Academic Torrents / Drive public search | No usable raw CSI archives found |

## Official CSI archives obtained (2026-12-07 Asia/Shanghai)
Source: official Tsinghua Disk share https://cloud.tsinghua.edu.cn/d/2760bb9557ca4d09a74d/ (opened without a share password at that time). There is no single `20181130.zip`; the share split that date by user groups.

| path | bytes | unpack dest |
|---|---:|---|
| `data/20181130_user5_10_11.zip` | 6535219533 | `data/CSI/20181130/` |
| `data/20181130_user12_13_14.zip` | 6565582712 | `data/CSI/20181130/` |
| `data/20181130_user15_16_17.zip` | 7039554854 | `data/CSI/20181130/` |
| `data/20181204.zip` | 2088049377 | `data/CSI/20181204/` |
| `data/20181211.zip` | 5512054413 | `data/CSI/20181211/` |
| `data/20181209.zip` | 1616570601 | `data/CSI/20181209/user6/` only (gestures 1–6 labels match; user2 omitted per README) |
| `data/README_IEEE_DataPort.pdf` | 404314 | official README |
| `data/yangzheng_book.pdf` | 5083851 | lecture slides (download-page details; credentials not reproduced here) |
| `data/samples/userA-1-1-1-1-r{1,2,3}.dat` | ~0.3MB each | parser smoke-test only |

Unpacked tree counts and the measured run are in `results/RESULTS_REPORT.md`.

## Other downloads
| path | bytes | notes |
|---|---:|---|
| `data/wst_code.zip` | 13774811 | Tsinghua WST tutorial code+mat samples; **no** Widar dated `.dat` CSI |
