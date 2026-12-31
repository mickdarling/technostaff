"""The warnings that the C programs have to compile without."""
import shutil
import subprocess

STRICT = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Wsign-conversion", "-Werror"]
if (cc := shutil.which("cc")) and "clang" in subprocess.run([cc, "--version"], capture_output=True, text=True).stdout:
    STRICT.append("-Wenum-float-conversion")  # newer versions, such as GitHub's, have it in -Wconversion. gcc has none
