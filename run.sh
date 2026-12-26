#!/bin/bash
# Run with:  bash run.sh
cd "$(dirname "$0")" || exit 1
if command -v pkg >/dev/null; then
    command -v ffmpeg >/dev/null || pkg install -y ffmpeg
    command -v node >/dev/null || pkg install -y nodejs
    python -c "import psutil" 2>/dev/null || pkg install -y python-psutil
fi
for pair in requests:requests httpx:httpx Crypto:pycryptodome protobuf_decoder:protobuf-decoder \
    google.protobuf:protobuf jwt:PyJWT urllib3:urllib3 aiohttp:aiohttp cfonts:python-cfonts \
    google_play_scraper:google-play-scraper pytz:pytz yt_dlp:yt-dlp psutil:psutil; do
    python -c "import ${pair%%:*}" 2>/dev/null || pip install "${pair##*:}" || exit 1
done
python main.py
