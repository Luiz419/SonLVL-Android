#!/usr/bin/env python3
"""Anéis do Sonic 2, arte das molas do S3K e nomes dos objetos.
Rodar por último (depois de ApplySonic1LayoutTruncation.py)."""
from pathlib import Path

root = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent.parent
core = root / "SonLVL.Core"

def sub(path, old, new):
    text = path.read_text(encoding="utf-8-sig")
    if text.count(old) != 1:
        raise SystemExit(f"{path.name}: esperava 1 trecho, achei {text.count(old)}: {old[:60]}")
    path.write_text(text.replace(old, new), encoding="utf-8")

# 1. O formato correto dos anéis S2 (registros de 4 bytes + terminador FF FF de 2 bytes)
#    já é gerado por ApplySonic2Regions.py. Não reaplicar a validação antiga por tamanho múltiplo de 4.

# 2. Spring.cs passa: arte, frame vermelho, frame amarelo, deslocamento.
#    -512 pula os tiles de espinho no começo de SpikesSprings.nem.
sub(core / "Sprites" / "SpriteCodeDefinitionReader.cs", "        Match artFirst = Regex.Match(body,",
    r'''        Match spring = Regex.Match(body,
            @"BuildSpritesProperties\(\s*@?""([^""]+\.nem)""\s*,\s*""word_\w+""\s*,\s*""word_\w+""\s*,\s*(-?\d+)[\s\S]*?@?""([^""]+\.asm)""",
            RegexOptions.IgnoreCase);
        if (spring.Success && Resolve(root, codePath, spring.Groups[1].Value, out artPath)
            && Resolve(root, codePath, spring.Groups[3].Value, out mapPath))
        {
            compression = "Nemesis";
            artOffset = int.Parse(spring.Groups[2].Value, System.Globalization.CultureInfo.InvariantCulture);
            if (artOffset == 0) artOffset = -1;
            return true;
        }
        Match artFirst = Regex.Match(body,''')

# 3. Sem "name=" o INI mostrava o codetype inteiro (S3KObjectDefinitions.Common.Spring).
sub(core / "Projects" / "SonLvlProjectReader.cs",
    'string name = section.Get("name") ?? section.Get("codetype") ??',
    'string name = section.Get("name") ?? section.Get("codetype")?.Split(\'.\')[^1] ??')
print("Anéis do S2, molas do S3K e nomes aplicados.")
