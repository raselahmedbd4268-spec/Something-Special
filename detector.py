import subprocess
import time
import numpy as np


class BoundaryDetector:
    def __init__(self, stream_url: str, threshold_rms: float = 0.22, cooldown: int = 25):
        self.stream_url = stream_url
        self.threshold_rms = threshold_rms
        self.cooldown = cooldown
        self.running = False
        self.proc: subprocess.Popen | None = None

    def listen(self, on_trigger):
        self.running = True
        cmd = [
            "ffmpeg",
            "-reconnect", "1",
            "-reconnect_streamed", "1",
            "-reconnect_delay_max", "5",
            "-i", self.stream_url,
            "-vn",
            "-ac", "1",
            "-ar", "16000",
            "-f", "s16le",
            "pipe:1",
        ]
        self.proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )

        chunk_size = 16000 * 2  # প্রতি ১ সেকেন্ডের অডিও চাংক
        last_trigger = 0.0
        history = []

        try:
            while self.running and self.proc and self.proc.stdout:
                raw = self.proc.stdout.read(chunk_size)
                if not raw:
                    break

                samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                if len(samples) == 0:
                    continue

                rms = float(np.sqrt(np.mean(samples ** 2)))
                history.append(rms)
                if len(history) > 15:
                    history.pop(0)

                avg_rms = sum(history) / len(history)
                now = time.time()

                # সাধারণ সাউন্ডের তুলনায় হঠাৎ বড় স্পাইক হলে ট্রিগার
                if (
                    len(history) >= 5
                    and rms > self.threshold_rms
                    and rms > (avg_rms * 1.65)
                    and (now - last_trigger) > self.cooldown
                ):
                    last_trigger = now
                    # বাউন্ডারি হিট করার পর রিপ্লেসহ সেগমেন্ট জমার জন্য ৬ সেকেন্ড অপেক্ষা
                    time.sleep(6)
                    on_trigger("4-6_Boundary")
        finally:
            self.stop()

    def stop(self):
        self.running = False
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
