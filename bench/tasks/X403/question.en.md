The same patient in the ward was connected at the same time to bedside monitor ECG (monitor_ecg.csv) and to a separate finger pulse oximeter (oximeter_pleth.csv, which records the pulse volume waveform). The two devices keep time independently: the file headers contain each device's wall-clock time at power-on, and t_s is the number of seconds since each device was powered on; the oximeter's t_s is converted from the sample index assuming a nominal 100 Hz. Neither device's clock has been calibrated, and the oximeter was started later.

(1) According to the oximeter's own t_s, how many seconds did it record in total?
(2) There is one premature abnormal heartbeat in the ECG. At what second in the ECG (monitor_ecg's t_s) is its R wave?
(3) This abnormal heartbeat appears in the oximeter waveform as a "dropped beat" (the pulse that should have appeared does not appear). At what second in the oximeter (oximeter_pleth's t_s) is the first pulse peak after the dropped beat?
(4) Using the monitor's clock as the reference, how many seconds per hour is the oximeter's clock fast or slow? (slow is recorded as positive, fast as negative)
