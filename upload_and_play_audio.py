"""Upload and play your own .wav file on FreeWili device."""

import pathlib
import subprocess
import sys
import time
from freewili import FreeWili

def upload_audio_file(audio_path):
    """Upload audio file to FreeWili using fwi-serial."""
    print(f"\n📤 Uploading {audio_path.name}...")
    
    venv_path = pathlib.Path(r"C:\Users\IntrepidCS Demo\Desktop\spartahack\venv\Scripts\fwi-serial.exe")
    
    if not venv_path.exists():
        print(f"❌ fwi-serial not found at {venv_path}")
        return False
    
    try:
        result = subprocess.run(
            [str(venv_path), "-s", str(audio_path)],
            capture_output=True,
            text=True,
            timeout=120
        )
        
        if result.returncode == 0:
            print(f"✅ Uploaded successfully!")
            return True
        else:
            if 'PermissionError' in result.stdout or 'Access is denied' in result.stdout:
                print("❌ COM port is in use! Close any FreeWili apps and try again.")
            else:
                print(f"❌ Upload failed: {result.stdout}")
            return False
            
    except Exception as e:
        print(f"❌ Upload error: {e}")
        return False


def play_audio_on_device(audio_filename):
    """Play audio file on FreeWili device."""
    print(f"\n🔊 Playing {audio_filename} on FreeWili...")
    
    try:
        # Find device
        print("   Connecting to FreeWili...")
        result = FreeWili.find_first()
        
        if result.is_err():
            print(f"❌ No FreeWili found: {result.unwrap_err()}")
            return False
        
        device = result.unwrap()
        print(f"✅ Connected: {device.unique_id}")
        
        # Open connection
        open_result = device.open()
        if open_result.is_err():
            print(f"❌ Failed to open: {open_result.unwrap_err()}")
            return False
        
        # Play audio
        print(f"   Playing audio...")
        result = device.play_audio_file(audio_filename)
        
        if result.is_ok():
            print(f"✅ Audio is playing on FreeWili!")
            print(f"   {result.unwrap()}")
        else:
            print(f"⚠️  Play result: {result.unwrap_err()}")
            print("   (Audio may still be playing)")
        
        # Close connection
        device.close()
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def main():
    print("=" * 60)
    print("FreeWili Audio Upload & Play Tool")
    print("=" * 60)
    
    # Get audio file path
    if len(sys.argv) > 1:
        audio_path = pathlib.Path(sys.argv[1])
    else:
        # Default path - update this to your audio file
        audio_path = pathlib.Path(r"99_luftballons_teto.wav")
    
    # Check if file exists
    if not audio_path.exists():
        print(f"❌ Audio file not found: {audio_path}")
        print(f"\nUsage: python {sys.argv[0]} <path_to_wav_file>")
        print(f"Example: python {sys.argv[0]} C:\\path\\to\\sound.wav")
        sys.exit(1)
    
    print(f"🎵 Audio file: {audio_path}")
    print(f"   Size: {audio_path.stat().st_size:,} bytes")
    
    # Step 1: Upload
    if not upload_audio_file(audio_path):
        sys.exit(1)
    
    # Wait for device to be ready
    time.sleep(2)
    
    # Step 2: Play
    audio_filename = audio_path.name
    if not play_audio_on_device(audio_filename):
        sys.exit(1)
    
    print("\n✅ All done! Your audio should be playing on the FreeWili.")


if __name__ == "__main__":
    main()
