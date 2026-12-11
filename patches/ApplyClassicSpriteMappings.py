from pathlib import Path

root = Path("source/SonLVL-Android-Port")
if not root.exists():
    raise SystemExit("Pasta extraida do SonLVL nao encontrada")

destination = root / "SonLVL.Core/Formats/GenesisClassicSpriteMappingCodec.cs"
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(Path("patches/GenesisClassicSpriteMappingCodec.cs").read_text(encoding="utf-8"), encoding="utf-8")
print("Leitores nativos de mappings Sonic 1 e Sonic 2 instalados.")

tests = root / "SonLVL.Core.Tests/Program.cs"
text = tests.read_text(encoding="utf-8")
marker = "PASS: Sonic 1 and Sonic 2 native sprite mapping readers."
if marker not in text:
    text += r'''

const string sonic1Map = """
Map_obj08:
byte_100: dc.b 2
        dc.b $F0, $0F, 0, $6E, $F8
        dc.b $00, $04, $08, $10, $08
""";
var s1Frame = GenesisClassicSpriteMappingCodec.ReadSonic1Asm(sonic1Map, "byte_100");
if (s1Frame.Pieces.Count != 2 || s1Frame.Pieces[0].Y != -16 ||
    s1Frame.Pieces[0].WidthTiles != 4 || s1Frame.Pieces[0].HeightTiles != 4 ||
    s1Frame.Pieces[0].TileIndex != 0x06E || s1Frame.Pieces[0].X != -8)
    throw new Exception("Sonic 1 five-byte mapping decode");

const string sonic2Map = """
word_36D46: spriteHeader
        spritePiece -$10, -$14, 4, 4, $10, 0, 0, 1, 0
        spritePiece -$10, $C, 4, 1, $20, 0, 0, 0, 0
word_36D46_End
""";
var s2Frame = GenesisClassicSpriteMappingCodec.ReadSonic2Asm(sonic2Map, "word_36D46");
if (s2Frame.Pieces.Count != 2 || s2Frame.Pieces[0].Y != -20 ||
    s2Frame.Pieces[0].WidthTiles != 4 || s2Frame.Pieces[0].HeightTiles != 4 ||
    s2Frame.Pieces[0].TileIndex != 0x10 || s2Frame.Pieces[0].Palette != 1 ||
    s2Frame.Pieces[1].Y != 12)
    throw new Exception("Sonic 2 spritePiece macro decode");
Console.WriteLine("PASS: Sonic 1 and Sonic 2 native sprite mapping readers.");
'''
    tests.write_text(text, encoding="utf-8")
    print("Testes de regressão Sonic 1/Sonic 2 adicionados.")
else:
    print("Testes Sonic 1/Sonic 2 já existem.")
