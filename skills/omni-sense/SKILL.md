---
name: omni-sense
description: Open and analyse non-text files with the Omni-Agent Sense tools (sense_open, look, series_*, sense_verify_*, listen, transcribe, audio_events, diarize, ocr, track, omni_ask). Use when a task asks about the content of a signal or sensor log, audio, video, 3D mesh or point cloud, medical volume or DICOM series, scientific container (HDF5, NetCDF, FITS, EDF, miniSEED, MAT, raw binary), image or scanned document, or before writing code that parses such a file.
---

# Omni-Agent Sense

The tools come from the `omni-agent` MCP server (`omni-agent mcp`). They read files on this machine; pass
absolute paths. Views and plots are written under the server's work directory, and image results come back as
images you can look at.

## Workflow

1. **Open before you parse.** Call `sense_open` on the file or directory first. It returns a format card
   (container, fields, shapes, units, sampling rate, byte order, orientation, missing-value markers, statistics
   of the actual values) and, for video, audio, 3D, volume, image and PDF files, a perception card with overview
   images. Read the card before writing any parsing code, and reuse what it reports.
2. **Check the metadata that changes the numbers.** Most wrong answers on such files come from a value that was
   assumed: the sampling rate or time base, physical units and scale factors (ADC gain, CT
   rescale slope and intercept), axis order and orientation, byte order and data type, coordinate reference
   system and nodata value, channel names. If the card does not declare a value, say so and do not invent one.
   - `sense_verify_timebase` derives the sampling rate from a time column and checks that the step is regular.
   - `sense_verify_layout` ranks data types, byte orders and channel interleavings for a headerless binary file.
3. **Compute on the data.** For one-dimensional numeric data, open a handle with `series_open` (CSV/TXT
   columns, npy, miniSEED, EDF, a MAT variable, raw binary) and then use `series_overview`,
   `series_window_stats`, `series_peaks`, `series_onsets` and `series_spectrum` on the handle. For anything else,
   write code that uses the structure the card reported.
4. **Look closer when the overview is not enough.** `look` takes frames at given times or a dense range of a
   video, zooms into a region, a time range of audio, a slice of a volume (`axis`, `index`, `window`), a crop or
   viewpoint of a 3D file, or pages of a PDF. `perceive` opens any file, including files you generated.
5. **Treat expert outputs as evidence to check.**
   - `listen` (an audio model answers a question about a clip) and `transcribe` (speech with timestamps) need a
     model API key in the server's environment.
   - `audio_events`, `diarize`, `ocr` and `track` need the experts environment (`OMNI_AGENT_EXPERTS_PYTHON`).
   - Check counts, times and labels from these tools against the spectrogram, the frames or a `series_*`
     detection before you report them.
6. **A second, independent answer.** `omni_ask` runs a complete Omni-Agent on a question and a list of files and
   returns its answer and run directory. It is slow and spends model tokens; preset `sense` is the default, and
   `omni` runs three agents (about three times the cost). Use it to compare with your own result when the task
   is hard or the answer matters.

## Reporting

Say which values were read from the file's metadata, which were measured from the data, and which could not
be determined from the files.

## Setup

If the tools are missing, the Python package is not installed or `omni-agent` is not on the `PATH` of Claude
Code:

```bash
pip install "omni-agent[mcp,perception] @ git+https://github.com/Omni-Verses/Omni-Agent.git"
omni-agent doctor
```

Set `OMNI_AGENT_BIN` to the absolute path of the `omni-agent` executable if it is installed in an environment
that is not on the `PATH`.
