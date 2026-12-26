"""Music system: /sc search, /play N streaming, /stop (ported from A_TCP_OB56)."""
import asyncio
import json
import os
import re
import shutil
import sys
import tempfile

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_TRACK = os.path.join(BASE_DIR, "s1.mp3")
SILENCE_TAIL = [b"\xf8\xff\xfe"] * 25


def _ffmpeg_executable():
    return shutil.which("ffmpeg") or "ffmpeg"


def _yt_dlp_command():
    exe = shutil.which("yt-dlp")
    return [exe] if exe else [sys.executable, "-m", "yt_dlp"]


def clean_title(raw, max_len=28):
    s = re.sub(r"[\"'`\[\]]+", "", str(raw or "Unknown"))
    s = re.sub(r"\([^)]*(?:official|lyric|audio|video|hd|4k|full\s*song)[^)]*\)", "", s, flags=re.I)
    s = re.sub(r"\s+", " ", s.split("|")[0]).strip(" -/,.")
    return s[:max_len].rstrip() or "Track"


class VoiceEngine:
    def __init__(self):
        self.uid = None
        self.region_prefix = "BD"
        self.voice_region_id = None
        self._voice_ip = self._voice_port = None
        self._udp = None
        self._udp_task = None
        self._session_task = None
        self._volume = 100
        self._current_url = ""
        self._current_ogg = None
        self._stopped_frame = 0
        self._track_total_frames = 0
        self._track_current_frame = 0
        self._track_title = ""
        self._track_channel = ""
        self._search_results = []
        self._reply = None

    def configure(self, uid=None, region_prefix="BD", voice_region_id=None, **kwargs):
        self.uid = int(uid) if uid else self.uid
        self.region_prefix = str(region_prefix or "BD").upper()
        if voice_region_id is not None:
            self.voice_region_id = str(voice_region_id)

    def is_ready(self):
        return self._udp is not None

    def reset(self):
        self.stop_song()
        if self._session_task and not self._session_task.done():
            self._session_task.cancel()
        self.voice_region_id = None

    async def _say(self, text):
        if self._reply:
            await self._reply(f"[B][C]{text}")

    async def handle(self, text):
        return False

    def stop_song(self):
        if self._udp_task and not self._udp_task.done():
            self._udp_task.cancel()
        if self._udp:
            self._udp.queue.clear()
            self._udp.queue.extend(SILENCE_TAIL)

    async def search(self, query):
        proc = await asyncio.create_subprocess_exec(
            *_yt_dlp_command(), f"ytsearch5:{query}", "--dump-json", "--flat-playlist",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        try:
            out, err = await asyncio.wait_for(proc.communicate(), 45)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            return []
        results = []
        for line in out.decode("utf-8", "ignore").splitlines():
            try:
                d = json.loads(line)
                dur = int(d.get("duration") or 0)
                results.append({
                    "title": d.get("title", "Unknown"),
                    "url": f"https://www.youtube.com/watch?v={d['id']}",
                    "duration": "%d:%02d" % divmod(dur, 60) if dur else "?"})
            except (ValueError, KeyError):
                pass
        if not results:
            print("[YT SEARCH]", err.decode(errors="ignore")[-400:])
        self._search_results = results
        return results

    def play_song(self, source, title):
        """source = YouTube URL or local file. The newest song replaces the old one."""
        self.stop_song()
        self._udp_task = asyncio.create_task(self._stream(source, title))

    async def _stream(self, source, title):
        for _ in range(250):  # wait up to 25 s for the voice connection
            if self.is_ready():
                break
            await asyncio.sleep(0.1)
        udp = self._udp
        if udp is None:
            await self._say("[FF0000]Voice not connected! Invite bot again.")
            return
        procs = []
        try:
            local = os.path.exists(source)
            read_fd = write_fd = None
            if not local:
                read_fd, write_fd = os.pipe()
            try:
                if not local:
                    node = ["--js-runtimes", "node"] if shutil.which("node") else []
                    procs.append(await asyncio.create_subprocess_exec(
                        *_yt_dlp_command(), *node, "-q", "--no-playlist",
                        "-f", "bestaudio[ext=webm]/bestaudio/best", "-o", "-", source,
                        stdout=write_fd))
                ffmpeg = await asyncio.create_subprocess_exec(
                    _ffmpeg_executable(), "-loglevel", "error",
                    "-i", source if local else "pipe:0", "-vn", "-ac", "1", "-ar", "48000",
                    "-af", f"volume={self._volume / 100}",
                    "-c:a", "libopus", "-application", "voip", "-frame_duration", "20",
                    "-b:a", "24k", "-cutoff", "8000", "-page_duration", "200000",
                    "-flush_packets", "1", "-f", "ogg", "pipe:1",
                    stdin=read_fd, stdout=asyncio.subprocess.PIPE)
                procs.append(ffmpeg)
            finally:
                if not local:
                    os.close(read_fd)
                    os.close(write_fd)

            buf, packet, frames, skip, started = b"", b"", [], 2, False
            udp.queue.clear()
            while self._udp is udp:
                chunk = await asyncio.wait_for(ffmpeg.stdout.read(4096), 45)
                buf += chunk
                while len(buf) >= 27 and len(buf) >= 27 + buf[26]:
                    table = buf[27:27 + buf[26]]
                    pos = 27 + len(table)
                    if len(buf) < pos + sum(table):
                        break
                    for size in table:
                        packet += buf[pos:pos + size]
                        pos += size
                        if size < 255:
                            if skip:
                                skip -= 1
                            else:
                                frames.append(packet)
                            packet = b""
                    buf = buf[pos:]
                if frames and (started or len(frames) >= 50 or not chunk):
                    udp.queue.extend(frames)
                    frames = []
                    if not started:
                        started = True
                        await self._say(f"[00FF00]Now playing: [00FFFF]{title}")
                if not chunk:
                    break
            if started:
                udp.queue.extend(SILENCE_TAIL)
            else:
                await self._say("[FF0000]Download failed! Try another song.")
            while udp.queue and self._udp is udp:
                await asyncio.sleep(0.2)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"[PLAY ERROR] {e!r}")
            await self._say("[FF0000]Playback error! Please try again.")
        finally:
            for p in procs:
                if p.returncode is None:
                    p.kill()
                    await p.wait()
