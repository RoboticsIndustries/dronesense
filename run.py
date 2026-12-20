"""Run the simulated detector.

  python run.py            live radar window (matplotlib)
  python run.py --text     print the threat list in the terminal
  python run.py --seconds 60 --seed 3
"""
import argparse, math, time
import numpy as np
from dronesense.sim import demo_scene
from dronesense.detect import detect
from dronesense.track import Tracker, alert_pattern

DT = 0.25  # seconds per sweep


def compass(rad):
    dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return dirs[int((math.degrees(rad) + 22.5) // 45) % 8]


def text_mode(scene, tracker, seconds, realtime):
    steps = int(seconds / DT)
    for i in range(steps):
        scene.step(DT)
        tracks = tracker.update(scene.t, detect(scene.measure()))
        if i % 4 == 0:
            print(f"\n t={scene.t:5.1f}s  alert: {alert_pattern(tracks)}")
            for tr in tracks:
                print(f"   {tr.channel:<3} {tr.status:<11} threat {tr.threat:3d}  "
                      f"{tr.power:6.1f} dBm  ~{tr.range_m:5.0f} m  {compass(tr.bearing):<2} "
                      f"({math.degrees(tr.bearing):3.0f} deg)  {tr.closing_db_s:+.2f} dB/s")
            if realtime:
                time.sleep(DT * 4)


def plot_mode(scene, tracker, seconds):
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation

    fig = plt.figure(figsize=(10, 6), facecolor="#0b1219")
    ax = fig.add_axes([0.03, 0.08, 0.55, 0.85], projection="polar", facecolor="#0f1c27")
    side = fig.add_axes([0.62, 0.08, 0.36, 0.85]); side.axis("off")
    ax.set_theta_zero_location("N"); ax.set_theta_direction(-1)
    ax.set_rmax(2500); ax.tick_params(colors="#9fb0bd"); ax.grid(color="#2a3b49")
    colors = {"DIVING": "#ff3b30", "APPROACHING": "#ff7a1a", "LOITERING": "#ffd60a", "LEAVING": "#5ac8fa"}

    def frame(_):
        scene.step(DT)
        tracks = tracker.update(scene.t, detect(scene.measure()))
        ax.clear(); ax.set_theta_zero_location("N"); ax.set_theta_direction(-1)
        ax.set_rmax(2500); ax.set_facecolor("#0f1c27"); ax.grid(color="#2a3b49")
        ax.tick_params(colors="#9fb0bd")
        ax.plot(0, 0, "o", color="white", ms=8)
        for d in scene.drones:  # ground truth (faint)
            if d.alive:
                ax.plot(d.bearing, d.dist, "x", color="#ffffff55", ms=6)
        for tr in tracks:
            c = colors[tr.status]
            ax.plot(tr.bearing, min(tr.range_m, 2500), "o", color=c, ms=6 + tr.threat / 8)
            ax.text(tr.bearing, min(tr.range_m, 2500) + 120, tr.channel, color=c, fontsize=9)
        ax.set_title(f"t = {scene.t:4.1f} s   (x = true position)", color="white", fontsize=10)
        side.clear(); side.axis("off")
        side.text(0, 0.97, "THREAT LIST", color="white", fontsize=13, weight="bold")
        side.text(0, 0.91, f"alert: {alert_pattern(tracks)}", color="#ff7a1a", fontsize=10)
        for i, tr in enumerate(tracks):
            y = 0.82 - i * 0.11
            side.text(0, y, f"{tr.channel}  {tr.status}", color=colors[tr.status], fontsize=11, weight="bold")
            side.text(0, y - 0.045, f"threat {tr.threat}  ~{tr.range_m:.0f} m  {compass(tr.bearing)}  "
                      f"{tr.closing_db_s:+.2f} dB/s", color="#cfd8de", fontsize=9)

    anim = FuncAnimation(fig, frame, frames=int(seconds / DT), interval=DT * 1000, repeat=False)
    plt.show()
    return anim


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", action="store_true")
    ap.add_argument("--seconds", type=float, default=90)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--fast", action="store_true", help="text mode without waiting")
    a = ap.parse_args()
    scene, tracker = demo_scene(a.seed), Tracker()
    if a.text:
        text_mode(scene, tracker, a.seconds, realtime=not a.fast)
    else:
        plot_mode(scene, tracker, a.seconds)
