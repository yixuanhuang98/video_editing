import subprocess

def make_side_by_side(
    sim_path="sim_shelf.mp4",
    real_path="real_shelf.mp4",
    output_path="output_piecewise_speed_shelf.mp4",
    # Sim segments and speeds multipliers
    sim_segments=[(0.06, 3.81), (3.81, 6.91), (6.91, 11.27), (11.27, 16.16), (16.16, 21.69)],
    sim_speeds=[1.0, 1.0, 1.0, 1.0, 1.0],
    # Real segments and speeds multipliers
    real_segments=[(6.15, 15.85), (15.85, 19.7), (21.1, 24.45), (24.45, 34.7), (34.7, 38.5)],
    real_speeds=None,
    # Output video dimensions
    output_height=480,
    output_width=640,
):
    """
    Create a side-by-side video with piecewise speed adjustments.
    
    Args:
        sim_path: Path to simulation video
        real_path: Path to real video
        output_path: Path for output video
        sim_segments: List of (start, end) tuples for sim video segments in seconds
        sim_speeds: List of speed multipliers for each sim segment
        real_segments: List of (start, end) tuples for real video segments in seconds
        real_speeds: List of speed multipliers for each real segment
        output_height, output_width: Dimensions for output video
    
    Speed parameter: 1.0 = normal speed, 2.0 = 2x faster, 0.5 = 0.5x slower
    
    Example:
        make_side_by_side(
            sim_segments=[(0, 3), (3, 8), (8, 10)],
            sim_speeds=[2.0, 1.0, 0.5],
            real_segments=[(2, 6), (6, 10)],
            real_speeds=[3.0, 1.5]
        )
    """
    # Convert speed multipliers to setpts values (inverse relationship)
    if real_speeds is None:
        real_speeds = []
        for i in range(len(sim_segments)):
            sim_duration = sim_segments[i][1] - sim_segments[i][0]
            real_duration = real_segments[i][1] - real_segments[i][0]
            real_speeds.append(real_duration / sim_duration)

    sim_pts = [1.0 / speed for speed in sim_speeds]
    real_pts = [1.0 / speed for speed in real_speeds]

    # Build filter_complex dynamically
    filter_parts = []
    
    # Process sim video segments
    for i, (start, end) in enumerate(sim_segments):
        filter_parts.append(
            f"[0:v]trim=start={start}:end={end},setpts=PTS-STARTPTS,setpts={sim_pts[i]}*PTS[sim{i}]"
        )
    
    # Concat sim segments
    sim_inputs = "".join(f"[sim{i}]" for i in range(len(sim_segments)))
    filter_parts.append(
        f"{sim_inputs}concat=n={len(sim_segments)}:v=1:a=0[sim_full]"
    )
    filter_parts.append("[sim_full]setpts=PTS-STARTPTS[sim_final]")
    
    # Process real video segments
    for i, (start, end) in enumerate(real_segments):
        filter_parts.append(
            f"[1:v]trim=start={start}:end={end},setpts=PTS-STARTPTS,setpts={real_pts[i]}*PTS[real{i}]"
        )
    
    # Concat real segments
    real_inputs = "".join(f"[real{i}]" for i in range(len(real_segments)))
    filter_parts.append(
        f"{real_inputs}concat=n={len(real_segments)}:v=1:a=0[real_full]"
    )
    filter_parts.append(
        f"[real_full]scale=-2:{output_height},crop={output_width}:{output_height}[real_final]"
    )
    
    # Stack side by side
    filter_parts.append("[sim_final][real_final]hstack=2[stacked]")
    
    # Add text overlays
    # Calculate positions (total width = output_width * 2)
    total_width = output_width * 2
    title_y = 30  # Near top
    footnote_y = output_height - 40  # Near bottom
    
    # Build drawtext filters with centered text
    # Left title: "Plan Generated in Sim" - centered in left half
    text_filters = (
        f"[stacked]drawtext=text='Plan Generated in Sim':fontsize=24:fontcolor=white:"
        f"x=({output_width}-text_w)/2:y={title_y}:box=1:boxcolor=black@0.5:boxborderw=5:"
        f"fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf[titled1];"
        
        # Right title: "Executed in Real" - centered in right half
        f"[titled1]drawtext=text='Executed in Real':fontsize=24:fontcolor=white:"
        f"x={output_width}+({output_width}-text_w)/2:y={title_y}:box=1:boxcolor=black@0.5:boxborderw=5:"
        f"fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf[titled2];"
        
        # Bottom footnote: "Speeds edited to show sim-real correspondence" - centered at bottom
        f"[titled2]drawtext=text='Speeds edited to show sim-real correspondence':"
        f"fontsize=18:fontcolor=white:x=({total_width}-text_w)/2:y={footnote_y}:box=1:"
        f"boxcolor=black@0.5:boxborderw=5:"
        f"fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf[outv]"
    )
    
    filter_complex = ";\n".join(filter_parts) + ";\n" + text_filters

    cmd = [
        "ffmpeg",
        "-i", sim_path,
        "-i", real_path,
        "-filter_complex", filter_complex,
        "-map", "[outv]",
        "-c:v", "libx264",
        "-crf", "18",
        "-preset", "fast",
        output_path,
    ]

    print("Running command:\n", " ".join(cmd))
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    make_side_by_side()
