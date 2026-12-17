# Sense

Sense is the perception layer: it turns files of any modality into something a language model can read, see
and hear, and gives the model tools to look closer. It consists of four plugins (all in the `sense` and `omni`
presets) plus the generic tools of `base_tools`.

| plugin | what it adds | runs in |
|---|---|---|
| `cards` | format cards for every input file, appended to the first message | tool interpreter |
| `engine` | `series_*` analysis tools and `sense_verify_*` checks for numeric data | omni-agent process |
| `perceive` | perception cards and overview images at turn start; `perceive`, `look`, `listen`, `transcribe` | tool interpreter (+ model endpoint for listen/transcribe) |
| `experts` | `audio_events`, `diarize`, `ocr`, `track` | experts interpreter |

The *tool interpreter* (`--python`, default: the interpreter running omni-agent) runs `run_python` and the
card and perception workers; install `omni-agent-harness[perception]` into it. The *experts interpreter*
(`--experts-python` or `$OMNI_AGENT_EXPERTS_PYTHON`) is a separate environment created by
`scripts/setup_experts.sh`. Every worker is a standalone script started with `python -I`, so a missing
library only affects the files that need it.

In a conversation (`omni-agent chat`, `Agent.conversation`), later turns get cards and perception only for the
files added since the previous turn, and their overview images are attached to that turn's question.
`omni-agent open FILE ...` prints the cards and writes the overview images of files without calling a model.

## Format cards (`cards`)

At turn start, `cards_worker.py` dumps the structure and metadata actually present in each file in `inputs/`,
identified by content (magic numbers, container family) rather than by suffix: HDF5 (incl. NetCDF4, MAT v7.3,
SNIRF), NetCDF3, DICOM, GRIB, FCS, ZIP containers (NPZ, XLSX, ...), SQLite, XML, JSON, delimited text with
per-column statistics, and binary files (size, printable prefix, sample-count hints). EDF, NIfTI, FITS,
miniSEED, MAT, NPY and PLY have dedicated readers. Nothing is interpreted: information that is not listed is
not declared in the file.

## Series engine (`engine`)

| tool | purpose |
|---|---|
| `series_open` | open a 1-D series (CSV/TXT column, NPY, miniSEED, EDF, MAT variable, raw binary with dtype); returns a handle and a card with sampling rate and its source |
| `series_overview` | statistics and a min/max envelope plot |
| `series_spectrum` | Welch spectrum, or envelope spectrum with `envelope_band` |
| `series_window_stats` | rms / mean / std / max / min / ptp over fixed windows |
| `series_peaks` | peak detection with interval statistics, rates and shape clusters |
| `series_onsets` | STA/LTA onset detection |
| `sense_verify_timebase` | check the sampling rate implied by a time column against declared values |
| `sense_verify_layout` | enumerate dtype, byte order and channel interleaving of a headerless binary file |

Long signals stay behind handles; plots and full tables are written to `work/`.

## Perception adapter (`perceive`)

At turn start every perceptual file in `inputs/` (up to `max_auto_files`) is opened by `perceive_worker.py`:

| kind | extensions | card | overview images |
|---|---|---|---|
| video | mp4 mov avi mkv webm m4v mpg wmv flv 3gp ogv mts | container and stream metadata, exact decoded frame count | contact sheet, motion-energy plot |
| audio | wav mp3 flac ogg m4a aac opus aif wma au | codec, duration, levels, onsets, pitch, spectral peaks | waveform + spectrogram |
| 3D | ply obj stl off glb gltf pcd xyz pts las laz | vertices, faces, extent, area/volume, unit hint | orthographic views |
| volume | nii nii.gz nrrd mha mhd mgz, DICOM series | shape, spacing, orientation, intensity range, label counts | orthogonal slices |
| image | png jpg tif bmp gif webp jp2 pgm ppm | size, mode, bit depth, EXIF | the image (scaled) |
| PDF | pdf | pages, text | rendered pages |

The cards are appended to the first message and the overview images (up to `max_auto_images`) are attached to
it, so the model sees the content at step one. Tools:

| tool | purpose |
|---|---|
| `perceive` | open any file, including files the agent generated |
| `look` | video frames at `at` times or densely in a `range`, zoomed `region`; audio `range`; volume `axis` + `index`, `window`; 3D `region`, `view`; image `region`; PDF `pages` |
| `listen` | an audio model (`audio_model`, default `gpt-audio`) answers a question about a clip of up to 600 s |
| `transcribe` | speech to text with segment and word timestamps (`transcribe_model`, default `whisper-1`) |

`listen` and `transcribe` call the same OpenAI-compatible endpoint as the main model and need ffmpeg. Their
results are marked as expert output.

## Perception experts (`experts`)

| tool | model | output |
|---|---|---|
| `audio_events` | AST fine-tuned on AudioSet (527 classes) | clip-level labels, per-class time segments, dominant-label sequence |
| `diarize` | webrtcvad + ECAPA speaker embeddings + clustering | speaker-count estimates from several methods and whether they agree, per-speaker duration, first time, median F0, turns |
| `ocr` | tesseract | full text and word boxes of an image or a video frame |
| `track` | YOLOv8n + ByteTrack (80 COCO classes) | unique tracks per class, time spans, peak simultaneous count, line crossings |

Models are read from `$OMNI_AGENT_CACHE` (default `~/.cache/omni-agent`) with Hugging Face offline mode, and the
expert processes run single-threaded (`OMP_NUM_THREADS=1`), which avoids OpenMP crashes and keeps parallel
calls predictable. Each call has a time limit of `experts.timeout_s` (600 s). Every expert result ends with a
note on how it can be wrong and how to check it.

## Prompts

The `sense` preset uses the prompts `system`, `disclose`, `sense_engine`, `sense_perceive` and `sense_experts`
from `omni_agent/prompts/<lang>/`. They describe when to use each tool and ask the model to verify perceptual
claims against the data.
