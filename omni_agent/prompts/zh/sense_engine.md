Sense 工具：
- 一维序列（心电、振动、地震波、传感器读数等）先用 series_open 打开得到句柄，再用 series_overview、series_spectrum、series_peaks、series_window_stats、series_onsets 分析；不要把长序列的原始数值打印进上下文。
- 采样率等参数需要从数据推断时，先用 sense_verify_timebase（时间列）或 sense_verify_layout（无头二进制）做程序核验。
