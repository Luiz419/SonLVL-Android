"""Rótulos ASM sem ':' e locais, LevelArt, deslocamentos negativos e objetos do Sonic 1."""
from pathlib import Path

def one(name):
    found = list(Path("source").rglob(name))
    if len(found) != 1:
        raise SystemExit(f"Esperava um {name}; encontrei {len(found)}")
    return found[0]

def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise SystemExit(f"{path.name}: trecho encontrado {text.count(old)} vezes: {old[:70]!r}")
    path.write_text(text.replace(old, new), encoding="utf-8")

def edit_optional(path, old, new):
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count == 1:
        path.write_text(text.replace(old, new), encoding="utf-8")
        return True
    print(f"  (opcional) {path.name}: trecho '{old[:50]}' encontrado {count} vezes — pulado")
    return False

def _edit_removed(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise SystemExit(f"{path.name}: trecho encontrado {text.count(old)} vezes: {old[:70]!r}")
    path.write_text(text.replace(old, new), encoding="utf-8")

asm = one("SpriteAsmConverter.cs")
renderer = one("SpriteProjectRenderer.cs")
inireader = one("SpriteIniDefinitionReader.cs")
xmlreader = one("SpriteXmlDefinitionReader.cs")
codec = one("ObjectLayoutCodec.cs")
main = one("MainPage.cs")

# ---- Conversor ASM ----
parser = r'''    private static readonly HashSet<string> DataOps = new(StringComparer.OrdinalIgnoreCase)
    {
        "", "equ", "=", "even", "align", "offsettable", "mappingstable",
        "offsettableentry.b", "offsettableentry.w", "offsettableentry.l",
        "mappingstableentry.b", "mappingstableentry.w", "mappingstableentry.l",
        "dc.b", "dc.w", "dc.l", "spriteheader", "spritepiece", "spritepiece2p",
        "dplcheader", "s3kplayerdplcheader", "dplcentry", "s3kplayerdplcentry"
    };

    private static List<SourceLine> ParseLines(string source)
    {
        var result = new List<SourceLine>();
        string global = "";
        string[] sourceLines = source.Replace("\r", "").Split('\n');
        for (int i = 0; i < sourceLines.Length; i++)
        {
            string raw = sourceLines[i];
            if (raw.TrimStart().StartsWith("*", StringComparison.Ordinal)) continue;
            string code = raw.Split(';', 2)[0].TrimEnd();
            if (code.Trim().Length == 0) continue;
            bool firstColumn = !char.IsWhiteSpace(code[0]);
            code = code.Trim();
            string? label = null;
            Match m = Regex.Match(code, @"^([A-Za-z_.$@][\w.$@]*):\s*(.*)$");
            if (m.Success) { label = m.Groups[1].Value; code = m.Groups[2].Value.Trim(); }
            else
            {
                Match assignment = Regex.Match(code, @"^([A-Za-z_.$@][\w.$@]*)\s*=\s*(.+)$");
                if (assignment.Success)
                {
                    result.Add(new(i + 1, assignment.Groups[1].Value, "=", assignment.Groups[2].Value.Trim()));
                    continue;
                }
                // Rótulo sem ':' na primeira coluna, como "Map_obj4B_000E_End".
                string[] first = code.Split(new[] { ' ', '\t' }, 2);
                if (firstColumn && Regex.IsMatch(first[0], @"^[A-Za-z_.$@][\w.$@]*$") && !DataOps.Contains(first[0]))
                {
                    label = first[0];
                    code = first.Length > 1 ? first[1].Trim() : "";
                }
            }
            // Rótulos locais (.stand) pertencem ao último rótulo global.
            if (label is not null)
            {
                if (label[0] is '.' or '@') label = global + label;
                else global = label;
            }
            int split = code.IndexOfAny([' ', '\t']);
            string op = split < 0 ? code : code[..split];
            string args = split < 0 ? "" : code[(split + 1)..].Trim();
            string scope = global;
            args = Regex.Replace(args, @"(?<![\w.$@])[.@][A-Za-z_]\w*", x => scope + x.Value);
            if (args.StartsWith("equ ", StringComparison.OrdinalIgnoreCase)) { label = op; op = "equ"; args = args[4..].Trim(); }
            result.Add(new(i + 1, label, op, args));
        }
        return result;
    }

    // Um rótulo pode apontar para um arquivo de código inteiro: fica só o bloco de dados.
    private static List<SourceLine> CutBlock(IEnumerable<SourceLine> lines, string entry)
    {
        var block = new List<SourceLine>();
        bool data = false;
        foreach (SourceLine line in lines)
        {
            if (!DataOps.Contains(line.Operation)) break;
            if (data && line.Label is not null && !line.Label.StartsWith(entry, StringComparison.OrdinalIgnoreCase)) break;
            block.Add(line);
            if (line.Operation.Length > 0) data = true;
            if (string.Equals(line.Label, entry + "_End", StringComparison.OrdinalIgnoreCase)) break;
        }
        return block;
    }

'''
text = asm.read_text(encoding="utf-8")
a = text.index("    private static List<SourceLine> ParseLines(")
b = text.index("    private static int GetSize(")
asm.write_text(text[:a] + parser + text[b:], encoding="utf-8")
edit(asm, "lines = lines.Skip(start).ToList();", "lines = CutBlock(lines.Skip(start), entryLabel);")
# "-$18": sinal negativo na frente de hexadecimal.
edit(asm, "int minus = value.IndexOf('-', 1);", "int minus = value.LastIndexOf('-');")
edit(asm, "        if (labels.TryGetValue(value, out int label)) return label;\n",
     "        if (labels.TryGetValue(value, out int label)) return label;\n        if (value.StartsWith('-')) return -Eval(value[1..], labels);\n")

# ---- LevelArt e deslocamentos negativos ----
edit(renderer, "byte[] art = await LoadArtAsync(definition.Art, project.GameVersion, defaultArtCompression, cancellationToken);",
     "if (levelArt is null && definition.Art.Any(a => a.Path == \"LevelArt\"))\n                    levelArt = await LoadLevelArtAsync(project, cancellationToken);\n                byte[] art = await LoadArtAsync(definition.Art, project.GameVersion, defaultArtCompression, levelArt, cancellationToken);")
edit(renderer, "        foreach (SpriteXmlDefinition definition in SpriteXmlDefinitionReader",
     "        byte[]? levelArt = null;\n        foreach (SpriteXmlDefinition definition in SpriteXmlDefinitionReader")
edit(renderer, "string? defaultCompression, CancellationToken cancellationToken)\n    {",
     "string? defaultCompression, byte[]? levelArt, CancellationToken cancellationToken)\n    {")
edit(renderer, 'if (!source.Exists) throw new FileNotFoundException("Arquivo de arte não encontrado.", source.Path);\n            byte[] raw = await File.ReadAllBytesAsync(source.Path, cancellationToken);',
     'if (!source.Exists) throw new FileNotFoundException("Arquivo de arte não encontrado.", source.Path);\n            bool fromLevel = source.Path == "LevelArt";\n            byte[] raw = fromLevel ? levelArt! : await File.ReadAllBytesAsync(source.Path, cancellationToken);')
edit(renderer, 'string compression = !string.IsNullOrWhiteSpace(source.Compression)',
     'string compression = fromLevel ? "Uncompressed" : !string.IsNullOrWhiteSpace(source.Compression)')
edit(renderer, "long destination = source.Offset < 0 ? output.Length : source.Offset;",
     "// -1 = anexar; outro valor negativo descarta o começo da arte.\n            if (source.Offset < -1) decoded = decoded.Skip(-source.Offset).ToArray();\n            long destination = source.Offset < 0 ? output.Length : source.Offset;")
edit(renderer, "    private static uint[] NormalizePalette(",
'''    private static async Task<byte[]> LoadLevelArtAsync(SonLvlProject project, CancellationToken cancellationToken)
    {
        var graphics = await LevelGraphicsLoader.LoadAsync(project, project.Levels[0], cancellationToken);
        var data = new byte[graphics.TileCount * 32];
        for (int i = 0; i < data.Length; i++)
        {
            int tile = i / 32, x = tile % 16 * 8 + i % 4 * 2, y = tile / 16 * 8 + i % 32 / 4;
            data[i] = (byte)(graphics.Pixels[x, y] << 4 | graphics.Pixels[x + 1, y]);
        }
        return data;
    }

    private static uint[] NormalizePalette(''')
edit(inireader, 'problems.Add("usa a arte do próprio level (LevelArt), ainda não suportada");\n                continue;',
     'art.Add(new SpriteArtSource("LevelArt", "", offset, true));\n                continue;')
edit(xmlreader, "string path = Resolve(xmlRoot, project.ConfigPath, name);",
     'bool fromLevel = name.Equals("LevelArt", StringComparison.OrdinalIgnoreCase);\n                            string path = fromLevel ? "LevelArt" : Resolve(xmlRoot, project.ConfigPath, name);')
edit(xmlreader, "return new SpriteArtSource(path, compression, offset, path.Length > 0 && File.Exists(path));",
     "return new SpriteArtSource(path, compression, offset, fromLevel || (path.Length > 0 && File.Exists(path)));")

# ---- Objetos do Sonic 1 (somente exibição) ----
edit(codec, "    public static IReadOnlyList<LevelObject> ReadSonic2(",
'''    public static IReadOnlyList<LevelObject> ReadSonic1(byte[] data)
    {
        var list = new List<LevelObject>();
        for (int p = 0; p + 5 < data.Length; p += 6)
        {
            ushort x = ReadU16(data, p, ByteOrder.BigEndian);
            if (x == 0xFFFF) break;
            ushort f = ReadU16(data, p + 2, ByteOrder.BigEndian);
            list.Add(new LevelObject(x, f & 0xFFF, (byte)(data[p + 4] & 0x7F), data[p + 5],
                (f & 0x4000) != 0, (f & 0x8000) != 0, false, false, (data[p + 4] & 0x80) != 0));
        }
        return list;
    }

    public static IReadOnlyList<LevelObject> ReadSonic2(''')
# Declara s1Objects/s2Objects DEPOIS da expressão completa (não no meio do ??).
text = main.read_text(encoding="utf-8")
stmt = '''        string objectFormat = level.Settings.GetValueOrDefault("objectfmt")
            ?? project.Settings.GetValueOrDefault("objectfmt")
            ?? project.GameVersion;'''
decls = ""
if "bool s1Objects" not in text:
    decls += '\n        bool s1Objects = objectFormat.Equals("S1", StringComparison.OrdinalIgnoreCase);'
if "bool s2Objects" not in text:
    decls += '\n        bool s2Objects = objectFormat.Equals("S2", StringComparison.OrdinalIgnoreCase) || objectFormat.Equals("S2NA", StringComparison.OrdinalIgnoreCase);'
if decls and stmt in text:
    text = text.replace(stmt, stmt + decls, 1)
    main.write_text(text, encoding="utf-8")
    print("  s1Objects/s2Objects declarados após objectFormat")
else:
    print("  declaração de s1/s2 pulada (já existe ou âncora ausente)")
edit_optional(main, 'if (s2Objects || objectFormat.Equals("S3K"',
     'if (s1Objects || s2Objects || objectFormat.Equals("S3K"')
edit_optional(main, "(s2Objects ? ObjectLayoutCodec.ReadSonic2(objectBytes, byteOrder) : ObjectLayoutCodec.ReadSonic3K(objectBytes, byteOrder))",
     "(s1Objects ? ObjectLayoutCodec.ReadSonic1(objectBytes) : s2Objects ? ObjectLayoutCodec.ReadSonic2(objectBytes, byteOrder) : ObjectLayoutCodec.ReadSonic3K(objectBytes, byteOrder))")
edit(main, "_workspace.SetObjectSaveTarget(objectAssets.Length == 1 ? writableObjectAsset?.Path : null, byteOrder, objectCompression",
     "_workspace.SetObjectSaveTarget(!s1Objects && objectAssets.Length == 1 ? writableObjectAsset?.Path : null, byteOrder, objectCompression")
text = main.read_text(encoding="utf-8")
import re
call = re.search(r"_workspace\.SetObjectSaveTarget\(!s1Objects[^\n]*\);\n", text).group(0)
text = text.replace(call, call + '            if (s1Objects) status.Add("Objetos do Sonic 1: somente visualização; ainda não são salvos nem exportados.");\n')
main.write_text(text, encoding="utf-8")
edit(main, "if (_workspace.Objects.Count > 0)\n                    AddBytes(archive,",
     'if (_workspace.Objects.Count > 0 && _workspace.ObjectLayoutFormat != "S1")\n                    AddBytes(archive,')
# O formato S1 precisa ficar registrado para não exportar como S3K.
text = main.read_text(encoding="utf-8")
call = re.search(r"_workspace\.SetObjectSaveTarget\(!s1Objects[^\n]*\);", text).group(0)
inner = call[:-2]
if inner.count(",") < 2:
    raise SystemExit("Chamada SetObjectSaveTarget inesperada")
fmt = 's1Objects ? "S1" : s2Objects ? "S2" : "S3K"'
args = call[len("_workspace.SetObjectSaveTarget("):-2]
parts = [p.strip() for p in args.split(",")][:3]
main.write_text(text.replace(call, "_workspace.SetObjectSaveTarget(" + ", ".join(parts) + ", " + fmt + ");"), encoding="utf-8")
print("Correções de sprites aplicadas.")
