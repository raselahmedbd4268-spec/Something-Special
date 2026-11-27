import os
import glob
import time
import shutil
import subprocess


class StreamRecorder:
    def __init__(self, stream_url: str, work_dir: str = "temp"):
        self.stream_url = stream_url
        self.work_dir = work_dir
        self.seg_dir = os.path.join(work_dir, "segments")
        self.proc: subprocess.Popen | None = None

    def start(self):
        os.makedirs(self.seg_dir, exist_ok=True)
        # প্রতি ৫ সেকেন্ডের ৮টি রোলিং সেগমেন্ট (~৪০ সেকেন্ডের বাফার)
        out_pattern = os.path.join(self.seg_dir, "seg_%02d.mp4")
        cmd = [
            "ffmpeg",
            "-y",
            "-reconnect", "1",
            "-reconnect_streamed", "1",
            "-reconnect_delay_max", "5",
            "-i", self.stream_url,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "24",
            "-c:a", "aac",
            "-b:a", "128k",
            "-f", "segment",
            "-segment_time", "5",
            "-segment_wrap", "8",
            "-reset_timestamps", "1",
            out_pattern,
        ]
        self.proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def save_recent_clip(self, label: str = "boundary") -> str | None:
        files = sorted(
            glob.glob(os.path.join(self.seg_dir, "seg_*.mp4")),
            key=os.path.getmtime,
        )
        # সর্বশেষ ৪টি কমপ্লিট সেগমেন্ট (~২০ সেকেন্ডের ক্লিপ)
        if len(files) < 2:
            return None

        selected = files[-5:-1] if len(files) >= 5 else files[:-1]
        if not selected:
            return None

        ts = int(time.time())
        list_file = os.path.join(self.work_dir, f"concat_{ts}.txt")
        out_mp4 = os.path.join(self.work_dir, f"{label}_{ts}.mp4")

        with open(list_file, "w", encoding="utf-8") as f:
            for seg in selected:
                f.write(f"file '{os.path.abspath(seg)}'\n")

        cmd = [
            "ffmpeg",
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", list_file,
            "-c", "copy",
            out_mp4,
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        if os.path.exists(list_file):
            os.remove(list_file)

        return out_mp4 if os.path.exists(out_mp4) else None

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if os.path.exists(self.work_dir):
            shutil.rmtree(self.work_dir, ignore_errors=True)
