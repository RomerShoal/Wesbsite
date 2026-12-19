# Captain's Gear clip robot
Add video links to `links.txt`. GitHub Actions downloads each, cuts the first 14 seconds,
removes audio, makes it vertical 1080x1920, and saves `clips/<id>.mp4`, a thumbnail and the
original caption (for writing the voiceover script). Failures are listed in `clips/failed.txt`.
