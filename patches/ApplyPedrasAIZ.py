#!/usr/bin/env python3
"""Pedras da Angel Island: o tamanho é (subtipo >> 4) & 7, como em Obj_AIZLRZEMZRock.
Rodar depois de ApplyMolasVariacoes.py."""
from pathlib import Path

main = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent / "MainPage.cs"
old = "                    if (byNumber.Count > 0) subtypeFrames[pair.Key] = byNumber;"
new = """                    if (project.GameVersion.Equals("S3K", StringComparison.OrdinalIgnoreCase)
                        && pair.Key == 0x05 && byNumber.Count > 0 && project.Levels.Count > 0
                        && project.Levels[0].Name.Contains("Angel Island", StringComparison.OrdinalIgnoreCase))
                    {
                        var rocks = new Dictionary<byte, int>();
                        for (int value = 0; value < 256; value++)
                            if (byNumber.TryGetValue((byte)((value >> 4) & 7), out int picture))
                                rocks[(byte)value] = picture;
                        byNumber = rocks;
                    }
""" + old
text = main.read_text(encoding="utf-8-sig")
if text.count(old) != 1:
    raise SystemExit(f"MainPage.cs: esperava 1 trecho, achei {text.count(old)}")
main.write_text(text.replace(old, new), encoding="utf-8")
print("Tamanhos das pedras da Angel Island aplicados.")
