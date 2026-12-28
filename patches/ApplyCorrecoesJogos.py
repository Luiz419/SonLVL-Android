#!/usr/bin/env python3
"""Correções: objetos do S2, sprite do Sonic no S3K, tamanho dos objetos no S1,
monitor 1-Up do S3K e aviso do que entra na ROM. Rodar depois de ApplyRomBuildMulti.py."""
from pathlib import Path
import re

root = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent.parent
main = root / "SonLVL.Mobile" / "MainPage.cs"
canvas = root / "SonLVL.Mobile" / "Editor" / "PixelCanvasDrawable.cs"
renderer = root / "SonLVL.Core" / "Sprites" / "SpriteProjectRenderer.cs"

def sub(path, pattern, new):
    text = path.read_text(encoding="utf-8-sig")
    text, n = re.subn(pattern, lambda m: new, text)
    if n != 1:
        raise SystemExit(f"{path.name}: esperava 1 trecho, achei {n}: {pattern[:60]}")
    path.write_text(text, encoding="utf-8")

# 1. S2 era lido com o leitor do S1: o bit 15 (respawn) virava "de cabeça para baixo".
sub(main, r"var decodedObjects = await Task\.Run\(\(\) => isS3K\n.*\n.*ReadSonic1\(objectBytes, byteOrder\)\);",
    """var decodedObjects = await Task.Run(() => s2Objects
                        ? ObjectLayoutCodec.ReadSonic2(objectBytes, byteOrder)
                        : isS3K && !s1Objects
                            ? ObjectLayoutCodec.ReadSonic3K(objectBytes, byteOrder)
                            : ObjectLayoutCodec.ReadSonic1(objectBytes, byteOrder));""")

# 2. No S3K o DPLC dos personagens usa o formato do S2 (o dos objetos é outro).
sub(renderer, r"SpriteEngineFormat dplcFormat = ParseFormat\(mapping\.DplcVersion\);",
    """SpriteEngineFormat dplcFormat = ParseFormat(mapping.DplcVersion);
                        if (playerStart && dplcFormat == SpriteEngineFormat.S3K) dplcFormat = SpriteEngineFormat.S2;""")

# 3. S1: o mínimo de 5 unidades inflava anéis e monitores para uns 53 px de fase.
for dim in ("Width", "Height"):
    sub(canvas, rf'float sprite{dim} = workspace\.ObjectLayoutFormat == "S1" \? [^;]+;',
        f"float sprite{dim} = Math.Max(0.1f, (float)sprite.{dim} * ObjectScale);")

# 4. Monitor S3K: o subtipo 1 (1-Up) usa o frame 2, como em Monitor.cs.
sub(main, r"if \(byNumber\.Count > 0\) subtypeFrames\[pair\.Key\] = byNumber;",
    """if (project.GameVersion.Equals("S3K", StringComparison.OrdinalIgnoreCase)
                        && pair.Key == 0x01 && byNumber.TryGetValue(2, out int oneUp))
                        byNumber[1] = oneUp;
                    if (byNumber.Count > 0) subtypeFrames[pair.Key] = byNumber;""")

# 5. Antes de compilar, mostra quais arquivos foram salvos pelo editor.
sub(main, r'bool confirm = await DisplayAlert\(title,\n\s*\$"Saída: \{profile\.Rom\}\\nA compilação roda no telefone e pode demorar\. Mantenha o app aberto\.",\n\s*"Compilar", "Cancelar"\);',
    r'''string[] edited = Directory.EnumerateFiles(root, "*.bak", SearchOption.AllDirectories)
                .Select(p => Path.GetRelativePath(root, p)[..^4]).ToArray();
            string changes = edited.Length == 0
                ? "Nenhum arquivo foi salvo pelo editor nesta cópia."
                : $"Salvos pelo editor ({edited.Length}):\n" + string.Join("\n", edited.Take(8));
            if (profile.Name == "Sonic 3")
                changes += "\n\nAtenção: o Sonic 3 sozinho usa os objetos e anéis *-S3.bin. Edite com o SonLVL - S3.ini.";
            bool confirm = await DisplayAlert(title, $"Saída: {profile.Rom}\n\n{changes}",
                "Compilar", "Cancelar");''')
print("Correções de S1, S2 e S3K aplicadas.")
