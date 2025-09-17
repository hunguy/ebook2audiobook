import modal
import subprocess
from pathlib import Path

app = modal.App("ebook2audiobook-run")
image = (
    modal.Image.debian_slim()
    .apt_install(
        "git",
        "curl",
        "wget",
        "ffmpeg",
        "nodejs",
        "espeak-ng",
        "sox",
        "calibre",
        "libegl1-mesa",
        "libgl1-mesa-glx",
        "build-essential",
        "python3-dev"
    )
    .run_commands("curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y")
    .run_commands("git clone -b modal https://github.com/hunguy/ebook2audiobook /tmp/repo")
    .run_commands("uv sync /tmp/repo")
    .run_commands("source /tmp/repo/venv/bin/activate")
)
# Persisted volume for input and output
volume = modal.Volume.from_name("ebook2audio-data", create_if_missing=True)

@app.function(image=image, volumes={"/data": volume})
def convert(ebook_filename: str) -> str:
    work_dir = Path("/data")
    audiobooks_dir = work_dir / "audiobooks"
    audiobooks_dir.mkdir(parents=True, exist_ok=True)

    
    repo_dir = work_dir / "ebook2audiobook"

    # Run the ebook2audiobook script in headless mode
    cmd = [
        "python", "app.py",
        "--headless",
        "--ebook", f"{work_dir / ebook_filename}",
        "--output_dir", str(audiobooks_dir),
        "--output_format", "m4b",
        "--tts_engine", "XTTSv2",
        "--device", "gpu"
    ]

    process = subprocess.Popen(cmd, cwd=repo_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in process.stdout:
        print(line, end='', flush=True)
    process.wait()

    if process.returncode != 0:
        raise RuntimeError("ebook2audiobook script failed")

    files = list(audiobooks_dir.glob("*.m4b"))
    if not files:
        raise RuntimeError("No m4b file generated")

    return str(files[0])

@app.local_entrypoint()
def main(ebook_filename: str):
    path = convert.remote(ebook_filename)
    print("Download your audiobook with:")
    print(f"modal volume get ebook2audio-data {path} ./")
