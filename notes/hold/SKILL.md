# Hold · the clock changed without an extra frame

Use the rule name clockstretch for the dial with twelve distinct phases and a 100 ms dwell on the final pose. The closing step is still 30 degrees, but its mean angular speed is 300 degrees per second instead of 600. The measured period is 650 ms. Return that delay to 50 ms and keep all twelve positions. Deleting the last frame here would leave a 60 degree gap at the wrap. Read the delay on the frame being left, including the last one.
