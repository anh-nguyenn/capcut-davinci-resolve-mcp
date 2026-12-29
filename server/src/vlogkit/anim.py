"""Write animations from PIL frames: ProRes 4444 with transparency (.mov) or opaque H.264 (.mp4)."""
import subprocess


def writer(path, fps, alpha=True, size=(1920, 1080), crf=16):
    if alpha:
        codec = ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-qscale:v", "11", "-vendor", "apl0"]
    else:
        codec = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(crf), "-preset", "medium", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba" if alpha else "rgb24", "-s", f"{size[0]}x{size[1]}",
                             "-r", fps, "-i", "-"] + codec + [path], stdin=subprocess.PIPE)


def write(path, frames, fps, alpha=True, size=(1920, 1080)):
    """frames: iterable of PIL images of `size`. Returns the number of frames written."""
    p = writer(path, fps, alpha, size); n = 0
    for im in frames:
        if im.size != size:
            im = im.resize(size)
        p.stdin.write(im.convert("RGBA" if alpha else "RGB").tobytes()); n += 1
    p.stdin.close(); p.wait(); return n
