# Make-o-Reel 🎬

An AI-powered reel generator using Flask, ElevenLabs, and FFmpeg.

## Setup

1. Clone the repo
```bash
   git clone https://github.com/YOUR_USERNAME/make-o-reel.git
   cd make-o-reel
```

2. Install dependencies
```bash
   pip install -r requirements.txt
```

3. Add your API key
```bash
   cp config.example.py config.py
   # Edit config.py and add your ElevenLabs API key
```

4. Create required folders
```bash
   mkdir -p user-uploads static/reels
   touch done.txt
```

5. Run the app
```bash
   # Terminal 1 - Flask server
   python main.py

   # Terminal 2 - Reel processor
   python generate_process.py
```

## Requirements
- Python 3.8+
- FFmpeg installed on your system
- ElevenLabs API key