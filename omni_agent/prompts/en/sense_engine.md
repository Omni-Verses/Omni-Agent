Sense tools:
- For a one-dimensional series (ECG, vibration, seismic waves, sensor readings, etc.), first open it with series_open to get a handle, then analyse it with series_overview, series_spectrum, series_peaks, series_window_stats and series_onsets; do not print the raw values of a long series into the context.
- When a parameter such as the sampling rate has to be inferred from the data, first run a programmatic check with sense_verify_timebase (time column) or sense_verify_layout (headerless binary).
