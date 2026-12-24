"""Adds sprite support for objects declared in objlst INI sections (art=/mapasm=/frame=/pal=)."""
from pathlib import Path
import shutil

sprites = [p for p in Path("source").rglob("Sprites") if p.is_dir() and p.parent.name == "SonLVL.Core"]
if len(sprites) != 1:
    raise SystemExit(f"Esperava uma pasta SonLVL.Core/Sprites; encontrei {len(sprites)}")
sprites = sprites[0]


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new in text:
        print(f"{label}: ja aplicado")
        return
    if text.count(old) != 1:
        print(f"  AVISO trecho nao unico ({label}) — pulado")
        return
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    print(f"{label}: aplicado")


shutil.copy("patches/SpriteIniDefinitionReader.cs", sprites / "SpriteIniDefinitionReader.cs")

replace_once(
    sprites / "SpriteXmlDefinitionReader.cs",
    "            if (!definition.XmlExists || definition.XmlPath is null)",
    "            if (definition.XmlPath is null) continue; // definido por INI: tratado por SpriteIniDefinitionReader\n"
    "            if (!definition.XmlExists)",
    "XML reader ignora definicoes INI")

replace_once(
    sprites / "SpriteProjectRenderer.cs",
    "foreach (SpriteXmlDefinition definition in SpriteXmlDefinitionReader.Read(project))",
    "foreach (SpriteXmlDefinition definition in SpriteXmlDefinitionReader.Read(project).Concat(SpriteIniDefinitionReader.Read(project)))",
    "renderer inclui definicoes INI")
