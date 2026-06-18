import os
import sys
import urllib.request
import subprocess
from pathlib import Path

def download_and_install():
    url = "https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer/releases/download/2022-01-04/gtk3-runtime-3.24.31-2022-01-04-ts-win64.exe"
    project_root = Path(__file__).parent.parent.resolve()
    dest_path = project_root / "gtk3-runtime-installer.exe"
    install_dir = project_root / "gtk3"

    if (install_dir / "bin").exists():
        print(f"GTK3 is already installed locally at {install_dir}")
        return True

    print(f"Downloading GTK3 installer from {url} to {dest_path}...")
    try:
        # Download with custom header to avoid blocks
        req = urllib.request.Request(
            url, 
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        )
        with urllib.request.urlopen(req) as response, open(dest_path, 'wb') as out_file:
            data = response.read()
            out_file.write(data)
        print("Download complete.")
    except Exception as e:
        print(f"Error downloading installer: {e}")
        return False

    print(f"Installing GTK3 silently to {install_dir}...")
    try:
        # Run silent installer. In NSIS /D specifies the installation directory.
        # Note: /D must be the last parameter and must not contain quotes.
        # So we pass it as a single argument like /D=c:\path\to\install
        cmd = [str(dest_path), "/S", f"/D={install_dir}"]
        print(f"Running command: {' '.join(cmd)}")
        
        # Start the process. NSIS installer might return immediately or we can wait.
        # Since it runs in background, we wait for it to finish.
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        print("Installation process finished.")
    except subprocess.CalledProcessError as e:
        print(f"Error executing installer: {e.stderr if e.stderr else str(e)}")
        # Try system fallback if local fails
        print("Trying system-wide fallback...")
        try:
            subprocess.run([str(dest_path), "/S"], check=True)
            print("System-wide fallback successful.")
        except Exception as fallback_err:
            print(f"System fallback failed: {fallback_err}")
            return False
    finally:
        # Clean up installer
        if dest_path.exists():
            try:
                dest_path.unlink()
                print("Installer cleaned up.")
            except Exception as e:
                print(f"Failed to clean up installer file: {e}")

    if (install_dir / "bin").exists():
        print(f"GTK3 successfully installed locally at {install_dir}!")
        return True
    else:
        # Check system installation path as fallback
        system_dir = Path("C:/Program Files/GTK3-Runtime Win64")
        if (system_dir / "bin").exists():
            print(f"GTK3 successfully installed system-wide at {system_dir}!")
            return True
        print("Failed to find GTK3 bin folder in local or system path.")
        return False

if __name__ == "__main__":
    download_and_install()
