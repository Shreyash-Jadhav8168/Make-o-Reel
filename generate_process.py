import os
from text_to_audio import text_to_speech_file
import time
import subprocess
from PIL import Image, ImageEnhance

# ─────────────────────────────────────────
# FEATURE 3: Music Integration (shared util)
# Mixes voice + background music into one track
# Called by ALL code paths in create_reel()
# ─────────────────────────────────────────
def mix_audio(voice_path, music_path, output_path):
    """
    Mix ElevenLabs voice (100%) with background music (20%).
    Music is looped/trimmed to match voice duration using -shortest.
    Returns path to the final audio file.
    """
    if not os.path.exists(music_path):
        print("  ℹ️  No background music found, using voice only.")
        return voice_path

    print(f"  🎵 Mixing voice + music → {output_path}")
    cmd = (
        f'ffmpeg -y '
        f'-i "{voice_path}" '
        f'-stream_loop -1 -i "{music_path}" '   # loop music so it never runs short
        f'-filter_complex '
        f'"[0:a]volume=1.0[voice];'
        f'[1:a]volume=0.2[music];'
        f'[voice][music]amix=inputs=2:duration=first:dropout_transition=2[out]" '
        f'-map "[out]" -c:a libmp3lame -q:a 2 "{output_path}"'
    )
    result = subprocess.run(cmd, shell=True)
    if result.returncode != 0:
        print("  ⚠️  Music mix failed, falling back to voice only.")
        return voice_path

    print(f"  ✅ Mixed audio saved: {output_path}")
    return output_path


# ─────────────────────────────────────────
# FEATURE 1: AI-Powered Editing
# Auto-enhances each image before the reel
# ─────────────────────────────────────────
def ai_enhance_images(folder):
    upload_path = f"user-uploads/{folder}"
    enhanced_path = os.path.join(upload_path, "enhanced")
    os.makedirs(enhanced_path, exist_ok=True)

    supported = (".jpg", ".jpeg", ".png", ".webp")
    images = [f for f in os.listdir(upload_path) if f.lower().endswith(supported)]

    enhanced_files = []
    for img_name in images:
        img_path = os.path.join(upload_path, img_name)
        img = Image.open(img_path).convert("RGB")

        # Auto brightness
        img = ImageEnhance.Brightness(img).enhance(1.1)
        # Auto contrast
        img = ImageEnhance.Contrast(img).enhance(1.2)
        # Auto sharpness
        img = ImageEnhance.Sharpness(img).enhance(1.5)
        # Auto color saturation
        img = ImageEnhance.Color(img).enhance(1.2)

        out_name = os.path.splitext(img_name)[0] + "_enhanced.jpg"
        out_path = os.path.join(enhanced_path, out_name)
        img.save(out_path, "JPEG", quality=95)
        enhanced_files.append(out_name)
        print(f"  ✅ Enhanced: {img_name} → {out_name}")

    # Rewrite input.txt to point to enhanced images
    with open(os.path.join(upload_path, "input.txt"), "w", encoding="utf-8") as f:
        for fl in enhanced_files:
            f.write(f"file 'enhanced/{fl}'\n")
            f.write("duration 2\n")  # 2s per image

    print(f"✅ AI Enhancement done for {folder}")


# ─────────────────────────────────────────
# FEATURE 2: Smart Stitching with crossfade
# Uses ffmpeg xfade filter between clips
# ─────────────────────────────────────────
def create_reel(folder):
    upload_path = f"user-uploads/{folder}"
    output_path = f"static/reels/{folder}.mp4"
    os.makedirs("static/reels", exist_ok=True)

    # Read the enhanced input.txt to get image list
    input_txt = os.path.join(upload_path, "input.txt")
    with open(input_txt, "r") as f:
        lines = f.readlines()

    # Parse image files from input.txt
    image_files = []
    for line in lines:
        line = line.strip()
        if line.startswith("file"):
            # Extract filename between quotes
            fname = line.split("'")[1]
            image_files.append(os.path.join(upload_path, fname))

    audio_path = os.path.join(upload_path, "audio.mp3")
    music_path = os.path.join(upload_path, "music.mp3")
    mixed_audio_path = os.path.join(upload_path, "mixed_audio.mp3")

    # ── Feature 3: Mix voice + music FIRST (applies to ALL paths below) ──
    final_audio = mix_audio(audio_path, music_path, mixed_audio_path)

    if len(image_files) < 2:
        # Single image: simple loop + mixed audio
        print("  ℹ️  Single image detected, using simple render.")
        command = (
            f'ffmpeg -y -f concat -safe 0 -i "{input_txt}" '
            f'-i "{final_audio}" '
            f'-vf "scale=1080:1920:force_original_aspect_ratio=decrease,'
            f'pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black" '
            f'-c:v libx264 -c:a aac -shortest -r 30 -pix_fmt yuv420p "{output_path}"'
        )
        subprocess.run(command, shell=True, check=True)

    else:
        # Smart Stitching: xfade crossfade between all clips
        duration = 2       # seconds per image
        transition = 0.5   # crossfade overlap duration

        # Step 1: Convert each image to a short video clip
        clip_paths = []
        for i, img in enumerate(image_files):
            clip_out = os.path.join(upload_path, f"clip_{i}.mp4")
            cmd = (
                f'ffmpeg -y -loop 1 -i "{img}" -t {duration} '
                f'-vf "scale=1080:1920:force_original_aspect_ratio=decrease,'
                f'pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black,setsar=1" '
                f'-c:v libx264 -pix_fmt yuv420p -r 30 "{clip_out}"'
            )
            subprocess.run(cmd, shell=True, check=True)
            clip_paths.append(clip_out)

        # Step 2: Chain xfade filters across all clips
        n = len(clip_paths)
        inputs = " ".join([f'-i "{p}"' for p in clip_paths])

        if n == 2:
            filter_str = (
                f"[0][1]xfade=transition=fade:duration={transition}"
                f":offset={duration - transition}[out]"
            )
        else:
            filter_parts = []
            filter_parts.append(
                f"[0][1]xfade=transition=fade:duration={transition}"
                f":offset={duration - transition}[v1]"
            )
            for i in range(2, n):
                offset = (duration - transition) * i
                prev = f"v{i-1}"
                curr = f"v{i}" if i < n - 1 else "out"
                filter_parts.append(
                    f"[{prev}][{i}]xfade=transition=fade:duration={transition}"
                    f":offset={offset}[{curr}]"
                )
            filter_str = ";".join(filter_parts)

        stitched = os.path.join(upload_path, "stitched.mp4")
        cmd = (
            f'ffmpeg -y {inputs} '
            f'-filter_complex "{filter_str}" '
            f'-map "[out]" '
            f'-c:v libx264 -pix_fmt yuv420p -r 30 "{stitched}"'
        )
        subprocess.run(cmd, shell=True, check=True)

        # Step 3: Merge stitched video + mixed audio into final reel
        cmd = (
            f'ffmpeg -y -i "{stitched}" -i "{final_audio}" '
            f'-c:v copy -c:a aac -shortest "{output_path}"'
        )
        subprocess.run(cmd, shell=True, check=True)

    print(f"✅ Reel created: {output_path}")


def text_to_audio(folder):
    print(f"🎙️ Generating voice audio for {folder}")
    with open(f"user-uploads/{folder}/desc.txt", "r") as f:
        text = f.read()
    text_to_speech_file(text, folder)


if __name__ == "__main__":
    while True:
        print("\n🔄 Processing new folders...")
        with open("done.txt", "r") as f:
            done_folders = [line.strip() for line in f.readlines()]

        all_folders = os.listdir("user-uploads")

        for folder in all_folders:
            folder_path = os.path.join("user-uploads", folder)
            if not os.path.isdir(folder_path):
                continue
            if folder not in done_folders:
                try:
                    print(f"\n📁 Processing folder: {folder}")
                    ai_enhance_images(folder)   # Feature 1
                    text_to_audio(folder)       # ElevenLabs TTS
                    create_reel(folder)         # Feature 2 + 3
                    with open("done.txt", "a") as f:
                        f.write(folder + "\n")
                    print(f"✅ Done: {folder}")
                except Exception as e:
                    print(f"❌ Error processing {folder}: {e}")

        time.sleep(10)