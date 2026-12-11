from pathlib import Path

root = Path("source/SonLVL-Android-Port")
if not root.exists():
    raise SystemExit("Pasta extraida do SonLVL nao encontrada")

destination = root / "SonLVL.Core/Formats/GenesisSpriteMappingCodec.cs"
destination.parent.mkdir(parents=True, exist_ok=True)
source = Path("patches/GenesisSpriteMappingCodec.cs").read_text(encoding="utf-8")
if destination.exists() and destination.read_text(encoding="utf-8") == source:
    print("Decoder de mappings já aplicado.")
else:
    destination.write_text(source, encoding="utf-8")
    print("Decoder de mappings Sonic 3K instalado:", destination)

tests = root / "SonLVL.Core.Tests/Program.cs"
text = tests.read_text(encoding="utf-8")
marker = "PASS: Sonic 3K ASM sprite mapping frames and tile attributes."
if marker not in text:
    text += r'''

// Explicit Sonic 3K ASM mappings: frame-table indirection and six-byte sprite pieces.
const string elephantMapping = """
Map_BPZElephantBlock_:
        dc.w word_35D5E-Map_BPZElephantBlock_
        dc.w word_35D6C-Map_BPZElephantBlock_
word_35D5E: dc.w 2
        dc.b $F0, $0F, 0, $6E, $FF, $F8
        dc.b $F0, $0F, 0, $7E,   0, $18
word_35D6C: dc.w 1
        dc.b $F0, $0F, 0, $6E, $FF, $F8
""";
var elephantFrame0 = GenesisSpriteMappingCodec.ReadSonic3KAsm(elephantMapping, 0);
var elephantFrame1 = GenesisSpriteMappingCodec.ReadSonic3KAsm(elephantMapping, 1);
if (elephantFrame0.Pieces.Count != 2 || elephantFrame1.Pieces.Count != 1 ||
    elephantFrame0.Pieces[0].TileIndex != 0x06E || elephantFrame0.Pieces[1].X != 0x18 ||
    elephantFrame0.Pieces[0].Y != -16)
    throw new Exception("S3K ASM sprite mapping decode");
Console.WriteLine("PASS: Sonic 3K ASM sprite mapping frames and tile attributes.");
'''
    tests.write_text(text, encoding="utf-8")
    print("Teste de regressão do Elephant Block adicionado.")
else:
    print("Teste de regressão já existe.")
