import subprocess


def build_chain(index, segments, final_scale, crop=False, pts_multiplier=None):
    """
    Build a filter chain for one input video.

    - index: which input (0 for sim, 1 for real)
    - segments: list of (start, end) in seconds
    - final_scale: (width, height)
    - crop: if True, use scale=-2:height, then crop to width x height
    - pts_multiplier:
        * None  -> no global speed change, just trim + setpts=PTS-STARTPTS
        * float -> additionally apply setpts={pts_multiplier}*PTS
    """
    blocks = []

    if len(segments) == 0:
        raise ValueError(f"No segments provided for index {index}")

    # --- Case 1: single segment, no concat needed ---
    if len(segments) == 1:
        start, end = segments[0]
        tmp_label = f"single{index}"
        line = (
            f"[{index}:v]trim=start={start}:end={end},"
            f"setpts=PTS-STARTPTS"
        )
        if pts_multiplier is not None:
            line += f",setpts={pts_multiplier}*PTS"
        line += f"[{tmp_label}]"
        blocks.append(line)
        src_label = tmp_label

    # --- Case 2: multiple segments, use concat ---
    else:
        labels = []
        for i, (start, end) in enumerate(segments):
            out = f"s{index}_{i}"
            line = (
                f"[{index}:v]trim=start={start}:end={end},"
                f"setpts=PTS-STARTPTS"
            )
            if pts_multiplier is not None:
                line += f",setpts={pts_multiplier}*PTS"
            line += f"[{out}]"
            blocks.append(line)
            labels.append(f"[{out}]")

        concat_out = f"concat{index}"
        blocks.append(
            f"{''.join(labels)}concat=n={len(segments)}:v=1:a=0[{concat_out}]"
        )
        src_label = concat_out

    # --- Final resize (and optional crop) to match target resolution ---
    w, h = final_scale
    final_label = f"v{index}"
    if crop:
        # preserve AR to height, then crop width
        blocks.append(
            f"[{src_label}]scale=-2:{h},crop={w}:{h}[{final_label}]"
        )
    else:
        blocks.append(
            f"[{src_label}]scale={w}:{h}[{final_label}]"
        )

    return "\n".join(blocks)


def stack_auto_speed(
    sim_path,
    real_path,
    out_path,
    sim_segments,
    real_segments,
    final_scale=(640, 480),
):
    """
    - sim_segments: list of (start, end) for sim, normal speed
    - real_segments: list of (start, end) for real, auto speed so total duration
                     matches sim's total duration.
    """
    # Compute total trimmed durations
    sim_dur = sum(end - start for (start, end) in sim_segments)
    real_dur = sum(end - start for (start, end) in real_segments)

    if sim_dur <= 0:
        raise ValueError(f"sim duration must be positive, got {sim_dur}")
    if real_dur <= 0:
        raise ValueError(f"real duration must be positive, got {real_dur}")

    # setpts multiplier (alpha): new_duration = alpha * original_duration
    # We want new_real_duration == sim_dur:
    #   alpha * real_dur = sim_dur   ->   alpha = sim_dur / real_dur
    pts_multiplier = sim_dur / real_dur
    playback_speed = 1.0 / pts_multiplier  # just for logging

    print(f"Sim total trimmed duration:  {sim_dur:.3f} s")
    print(f"Real total trimmed duration: {real_dur:.3f} s")
    print(f"Real playback speed factor:  {playback_speed:.3f}x")
    print(f"Real setpts multiplier:      {pts_multiplier:.6f} * PTS")

    fc = (
        build_chain(0, sim_segments, final_scale, crop=False, pts_multiplier=None)
        + "\n"
        + build_chain(1, real_segments, final_scale, crop=True, pts_multiplier=pts_multiplier)
        + "\n"
        + "[v0][v1]hstack=2[outv]"
    )

    cmd = [
        "ffmpeg",
        "-i", sim_path,
        "-i", real_path,
        "-filter_complex", fc,
        "-map", "[outv]",
        "-c:v", "libx264",
        "-crf", "18",
        "-preset", "medium",
        out_path,
    ]

    print("\n=== filter_complex ===")
    print(fc)
    print("======================\n")

    print("Running command:\n", " ".join(cmd), "\n")
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    # ✅ Test with MULTIPLE segments for both videos

    # Example:
    # sim:  segments [0,3] and [5,9]  -> total = 3 + 4 = 7s
    # real: segments [2,6] and [8,13] -> total = 4 + 5 = 9s
    #
    # => real will be sped up so its final duration == 7s
    #    pts_multiplier = 7/9, playback_speed ≈ 9/7 ≈ 1.2857x

    stack_auto_speed(
        sim_path="sim_ground.mp4",
        real_path="real_ground.mp4",
        out_path="output_auto_speed_multi.mp4",
        sim_segments=[(0, 3), (5, 9)],      # multiple segments
        real_segments=[(2, 6), (8, 13)],    # multiple segments
        final_scale=(640, 480),
    )
