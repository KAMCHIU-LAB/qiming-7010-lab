"""Build one position-independent ARM code section using Apple's Clang."""
import os
import pathlib
import struct
import subprocess
import tempfile

base = pathlib.Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as folder:
    obj = pathlib.Path(folder) / "reaction.o"
    subprocess.run([os.environ.get("CLANG", "clang"), "--target=arm-none-eabi", "-mcpu=cortex-a9",
                    "-marm", "-mfloat-abi=soft", "-O2", "-ffreestanding",
                    "-fno-builtin", "-fno-stack-protector", "-fno-jump-tables",
                    "-Wall", "-Wextra", "-Werror", "-c", str(base / "reaction.c"),
                    "-o", str(obj)], check=True)
    elf = obj.read_bytes()

def section(i):
    return struct.unpack_from("<10I", elf, shoff + i * shsize)

def content(s):
    return elf[s[4]:s[4] + s[5]]

assert elf[:7] == b"\x7fELF\x01\x01\x01" and struct.unpack_from("<H", elf, 18)[0] == 40
shoff, = struct.unpack_from("<I", elf, 32)
shsize, count, names_index = struct.unpack_from("<HHH", elf, 46)
sections = [section(i) for i in range(count)]
names = content(sections[names_index])
code_index, = [i for i, s in enumerate(sections) if names[s[0]:].split(b"\0", 1)[0] == b".text.game"]
assert not any(s[1] in (4, 9) and s[7] == code_index and s[5] for s in sections), "code requires a linker"
code = content(sections[code_index])
assert 0 < len(code) <= 4096
(base / "reaction.bin").write_bytes(code)
print(f"ARM firmware: {len(code)} bytes")
