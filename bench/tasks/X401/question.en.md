I recorded a video with an action camera while walking (walk.mp4, audio was not kept), and at the same time another recorder on my waist logged gyroscope data (gyro_log.csv, t_s is the recorder's own clock, in seconds; w1, w2, w3 are the angular velocities of the three axes, in rad/s, but I don't remember which column is which axis). The recorder was started earlier than the camera and stopped later than the camera, and the two clocks were never synchronized.

(1) What is the approximate sampling rate of the gyroscope data in Hz?
(2) What t_s value in the gyroscope log corresponds to second 0 of the video?
(3) Which of the three columns corresponds to the camera turning left and right (rotation around the vertical axis)? When this column is positive, is the camera turning left or right? (Answer in a format like "w1 positive = left turn")
(4) According to the gyroscope record, by second 20 of the video, how many degrees has the camera's horizontal heading rotated in total relative to second 0 of the video? Count right turns as positive and left turns as negative.
