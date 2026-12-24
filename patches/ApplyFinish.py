"""Fecha o que ainda separava o editor do SonLVL de PC.

Roda por último. Paleta Mega Drive igual à do PC, paleta da fase mesmo com
caminho quebrado, sprite do Sonic na posição inicial, imagem certa por
subtipo, rótulo que não cobre o sprite e o desenho dos marcadores como
método de instância (senão o projeto não compila).
"""
from pathlib import Path

def one(name):
    found = list(Path("source").rglob(name))
    if len(found) != 1:
        raise SystemExit(f"Esperava um {name}; encontrei {len(found)}")
    return found[0]

def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    if new in text:
        print(f"  {path.name}: já aplicado")
        return
    count = text.count(old)
    if count != 1:
        print(f"  AVISO {path.name}: trecho encontrado {count} vezes — pulado: {old[:70]!r}")
        return
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    print(f"  {path.name}: aplicado")

codec = one("GenesisArtCodec.cs")
loader = one("LevelGraphicsLoader.cs")
renderer = one("SpriteProjectRenderer.cs")
draw = one("PixelCanvasDrawable.cs")
work = one("EditorWorkspace.cs")
main = one("MainPage.cs")

# Curva oficial do SonLVL PC (SonLVLAPI/DataTypes.cs): 0, 0x24, 0x49, 0x6D, 0x92, 0xB6, 0xDB, 0xFF.
# A tabela 00..EE deixa o vermelho puro em EE e os testes de paleta falham.
edit(codec,
     "private static readonly byte[] MegaDriveColorLevels = [0x00, 0x22, 0x44, 0x66, 0x88, 0xAA, 0xCC, 0xEE];",
     "private static readonly byte[] MegaDriveColorLevels = [0, 0x24, 0x49, 0x6D, 0x92, 0xB6, 0xDB, 0xFF];")

edit(loader, '''            if (!asset.Exists) continue;
            byte[] bytes = await File.ReadAllBytesAsync(asset.Path, cancellationToken);
            string[] metadata = asset.ConfigValue.Split(':');
            int source = metadata.Length > 1 && int.TryParse(metadata[1], out int s) ? s : 0;
            int destination = metadata.Length > 2 && int.TryParse(metadata[2], out int d) ? d : 0;
            int bytesPerColor = paletteFormat.Equals("SCDPC", StringComparison.OrdinalIgnoreCase) ? 4 : 2;
            int count = metadata.Length > 3 && int.TryParse(metadata[3], out int c) ? c : bytes.Length / bytesPerColor;
            if (source < 0 || destination < 0 || count < 0 || source + count > bytes.Length / bytesPerColor || destination + count > colors.Length)
                continue;''',
'''            string path = asset.Path;
            if (!File.Exists(path))
            {
                string wanted = Path.GetFileName(asset.ConfigValue.Split(':')[0].Trim().Trim('"'));
                string? found = FindNamedFile(Path.GetDirectoryName(project.ConfigPath) ?? "", wanted);
                if (found is null) continue;
                path = found;
            }
            byte[] bytes = await File.ReadAllBytesAsync(path, cancellationToken);
            string[] metadata = asset.ConfigValue.Split(':');
            int bytesPerColor = paletteFormat.Equals("SCDPC", StringComparison.OrdinalIgnoreCase) ? 4 : 2;
            int source = metadata.Length > 1 && ParsePaletteNumber(metadata[1], out int s) ? s : 0;
            int destination = metadata.Length > 2 && ParsePaletteNumber(metadata[2], out int d) ? d : 0;
            int count = metadata.Length > 3 && ParsePaletteNumber(metadata[3], out int c) ? c : bytes.Length / bytesPerColor;
            int colorCount = Math.Max(0, bytes.Length / bytesPerColor);
            // Alguns INIs contam em bytes (32 = 16 cores). Aceita isso quando a leitura em cores não cabe.
            if (bytesPerColor == 2 && (source + count > colorCount || destination + count > colors.Length)
                && source % 2 == 0 && destination % 2 == 0 && count % 2 == 0
                && source / 2 + count / 2 <= colorCount && destination / 2 + count / 2 <= colors.Length)
            {
                source /= 2; destination /= 2; count /= 2;
            }
            if (source < 0 || destination < 0 || count < 0 || source + count > colorCount || destination + count > colors.Length)
                continue;''')

# v2.7 já declara esses métodos. Inserir de novo quebra a compilação.
if "FindNamedFile(" not in loader.read_text(encoding="utf-8"):
    edit(loader, "    public static GenesisCompression ParseCompression(string value)",
'''    private static bool ParsePaletteNumber(string text, out int value)
    {
        text = text.Trim();
        if (text.StartsWith("0x", StringComparison.OrdinalIgnoreCase))
            return int.TryParse(text[2..], System.Globalization.NumberStyles.HexNumber,
                System.Globalization.CultureInfo.InvariantCulture, out value);
        return int.TryParse(text, System.Globalization.NumberStyles.Integer,
            System.Globalization.CultureInfo.InvariantCulture, out value);
    }

    private static string? FindNamedFile(string start, string fileName)
    {
        if (string.IsNullOrWhiteSpace(fileName) || string.IsNullOrWhiteSpace(start)) return null;
        var dir = new DirectoryInfo(start);
        for (int depth = 0; depth < 5 && dir is not null; depth++, dir = dir.Parent)
        {
            if (dir.Parent is null) break;
            try
            {
                foreach (FileInfo file in dir.EnumerateFiles(fileName, SearchOption.AllDirectories))
                    return file.FullName;
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { }
        }
        return null;
    }

    public static GenesisCompression ParseCompression(string value)''')
else:
    print("  LevelGraphicsLoader.cs: busca de paleta já existe")

# Sonic (seção [Sonic], sem ID numérico) vira o sprite da posição inicial.
edit(renderer,
'''            if (!byte.TryParse(definition.ObjectId, System.Globalization.NumberStyles.HexNumber, null, out byte objectId))
            {
                issues.Add(new(definition.ObjectId, definition.ObjectName, "ID do objeto não é hexadecimal de 8 bits."));
                continue;
            }''',
'''            bool playerStart = definition.ObjectId.Equals("Sonic", StringComparison.OrdinalIgnoreCase);
            byte objectId = 0xFF;
            if (!playerStart && !byte.TryParse(definition.ObjectId, System.Globalization.NumberStyles.HexNumber, null, out objectId))
            {
                issues.Add(new(definition.ObjectId, definition.ObjectName, "ID do objeto não é hexadecimal de 8 bits."));
                continue;
            }''')

edit(renderer,
     'if ((uint)selectedMappingFrame >= (uint)frames.Count) throw new InvalidDataException($"Mapping frame {selectedMappingFrame} não existe (total: {frames.Count}).");',
     'if (frames.Count == 0) throw new InvalidDataException("Mapping sem frames.");\n'
     '                if ((uint)selectedMappingFrame >= (uint)frames.Count) selectedMappingFrame = 0;')
edit(renderer,
'''                    if ((uint)selectedDplcFrame >= (uint)dplcFrames.Count) throw new InvalidDataException($"DPLC frame {selectedDplcFrame} não existe (total: {dplcFrames.Count}).");
                    dplcFrame = dplcFrames[selectedDplcFrame];''',
'''                    if (dplcFrames.Count == 0) dplcFrame = null;
                    else
                    {
                        if ((uint)selectedDplcFrame >= (uint)dplcFrames.Count) selectedDplcFrame = 0;
                        dplcFrame = dplcFrames[selectedDplcFrame];
                    }''')

# DrawMarkers usava ObjectScale, que deixou de ser const. Método estático não compila.
edit(draw, "    private static void DrawMarkers(", "    private void DrawMarkers(")
edit(draw,
     'DrawMarkers(canvas, workspace.StartPositions, left, top, right, bottom, Color.FromArgb("#62B7FF"), true);',
     'DrawMarkers(canvas, workspace.StartPositions, left, top, right, bottom, Color.FromArgb("#62B7FF"), workspace.StartSprite is null);\n'
     '            DrawStartSprite(canvas, left, top, right, bottom);')
edit(draw, '''            bool selected = workspace.IsObjectSelected(i);
            if (workspace.GetObjectSprite(item.Id) is IImage sprite)
            {
                float spriteWidth = Math.Max(1f, (float)sprite.Width * ObjectScale);
                float spriteHeight = Math.Max(1f, (float)sprite.Height * ObjectScale);
                canvas.SaveState();
                canvas.Translate(x, y);
                canvas.Scale(item.XFlip ? -1 : 1, item.YFlip ? -1 : 1);
                canvas.DrawImage(sprite, -spriteWidth / 2f, -spriteHeight / 2f, spriteWidth, spriteHeight);
                canvas.RestoreState();
                if (selected)
                {
                    canvas.StrokeColor = Color.FromArgb("#FFE08A");
                    canvas.StrokeSize = 1.5f;
                    canvas.DrawRectangle(x - spriteWidth / 2f - 2, y - spriteHeight / 2f - 2, spriteWidth + 4, spriteHeight + 4);
                }
            }
            else
            {
                canvas.FillColor = selected ? Color.FromArgb("#FFE08A") : Color.FromArgb("#FF6B6B");
                canvas.FillCircle(x, y, selected ? 5.5f : 4f);
                canvas.StrokeColor = Color.FromArgb("#171B22");
                canvas.StrokeSize = 1.2f;
                canvas.DrawCircle(x, y, selected ? 5.5f : 4f);
            }
            if (workspace.Zoom >= 0.7 && workspace.ObjectLabelMode != 0)
            {
                canvas.FontColor = Colors.White;
                canvas.FontSize = 7;
                string label = workspace.ObjectLabelMode == 2 ? $"ID {item.Id:X2}" : workspace.GetObjectName(item.Id);
                canvas.DrawString(label, x + 5, y - 5, 112, 12,
                    HorizontalAlignment.Left, VerticalAlignment.Center);
            }''',
'''            bool selected = workspace.IsObjectSelected(i);
            IImage? sprite = workspace.GetObjectSprite(item.Id, item.SubType);
            float spriteHeight = 0f;
            if (sprite is not null)
            {
                float spriteWidth = Math.Max(1f, (float)sprite.Width * ObjectScale);
                spriteHeight = Math.Max(1f, (float)sprite.Height * ObjectScale);
                canvas.SaveState();
                canvas.Translate(x, y);
                canvas.Scale(item.XFlip ? -1 : 1, item.YFlip ? -1 : 1);
                canvas.DrawImage(sprite, -spriteWidth / 2f, -spriteHeight / 2f, spriteWidth, spriteHeight);
                canvas.RestoreState();
                if (selected)
                {
                    canvas.StrokeColor = Color.FromArgb("#FFE08A");
                    canvas.StrokeSize = 1.5f;
                    canvas.DrawRectangle(x - spriteWidth / 2f - 2, y - spriteHeight / 2f - 2, spriteWidth + 4, spriteHeight + 4);
                }
            }
            else
            {
                canvas.FillColor = selected ? Color.FromArgb("#FFE08A") : Color.FromArgb("#FF6B6B");
                canvas.FillCircle(x, y, selected ? 5.5f : 4f);
                canvas.StrokeColor = Color.FromArgb("#171B22");
                canvas.StrokeSize = 1.2f;
                canvas.DrawCircle(x, y, selected ? 5.5f : 4f);
            }
            // Nome só aparece sem sprite, ou com o objeto selecionado e a câmera perto.
            bool showLabel = workspace.ObjectLabelMode != 0 && (sprite is null || selected);
            if (showLabel && workspace.Zoom >= (sprite is null ? 0.7 : 1.2))
            {
                canvas.FontColor = Colors.White;
                canvas.FontSize = Math.Max(6f, 8f / Math.Max(0.7f, (float)workspace.Zoom));
                string label = workspace.ObjectLabelMode == 2 ? $"ID {item.Id:X2}" : workspace.GetObjectName(item.Id);
                float labelY = sprite is null ? y - 5f : y - spriteHeight / 2f - 12f;
                canvas.DrawString(label, x + 4, labelY, 96, 12,
                    HorizontalAlignment.Left, VerticalAlignment.Center);
            }''')
edit(draw, "    private void DrawObjectSnapGrid(",
'''    private void DrawStartSprite(ICanvas canvas, float left, float top, float right, float bottom)
    {
        if (workspace.StartSprite is not IImage sprite) return;
        float spriteWidth = Math.Max(1f, (float)sprite.Width * ObjectScale);
        float spriteHeight = Math.Max(1f, (float)sprite.Height * ObjectScale);
        foreach (LevelMarker marker in workspace.StartPositions)
        {
            float x = marker.X * ObjectScale;
            float y = marker.Y * ObjectScale;
            if (x < left - 48 || x > right + 48 || y < top - 48 || y > bottom + 48) continue;
            canvas.DrawImage(sprite, x - spriteWidth / 2f, y - spriteHeight / 2f, spriteWidth, spriteHeight);
        }
    }

    private void DrawObjectSnapGrid(''')

edit(work, "    public IImage? GetObjectSprite(byte id)\n    {",
'''    private readonly Dictionary<byte, Dictionary<byte, int>> _subtypeFrames = new();
    private IImage? _startSprite;
    public IImage? StartSprite => _startSprite;
    public void SetStartSprite(IImage? sprite) => _startSprite = sprite;
    public void SetSubtypeFrames(IReadOnlyDictionary<byte, Dictionary<byte, int>>? maps)
    {
        _subtypeFrames.Clear();
        if (maps is null) return;
        foreach (var pair in maps) _subtypeFrames[pair.Key] = pair.Value;
    }
    public IImage? GetObjectSprite(byte id, byte subtype)
    {
        if (_subtypeFrames.TryGetValue(id, out Dictionary<byte, int>? map)
            && map.TryGetValue(subtype, out int frame)
            && _objectSpriteFrames.TryGetValue(id, out List<IImage>? frames)
            && (uint)frame < (uint)frames.Count)
            return frames[frame];
        return GetObjectSprite(id);
    }
    public IImage? GetObjectSprite(byte id)
    {''')
edit(work, "if (GetObjectSprite(item.Id) is not IImage sprite) continue;",
     "if (GetObjectSprite(item.Id, item.SubType) is not IImage sprite) continue;")

edit(main, "project = project with { ObjectDefinitions = active, Levels = new[] { level } };",
     "project = project with { ObjectDefinitions = active, Levels = new[] { level } };\n        _workspace.SetObjectDefinitions(active);")
edit(main, '''        _spriteIssues.Clear();
        _spriteError = null;''',
'''        _spriteIssues.Clear();
        _spriteError = null;
        _workspace.SetStartSprite(null);''')

edit(main, '''                var binaryObjectIds = new HashSet<byte>();
                foreach (var sprite in binarySprites.Sprites)
                {
                    using var pngStream = new MemoryStream(SonLVL.Core.Sprites.SpritePngEncoder.Encode(sprite.Bitmap));
                    var image = PlatformImage.FromStream(pngStream);
                    if (image is not null)
                    {
                        if (binaryObjectIds.Add(sprite.ObjectId)) loaded[sprite.ObjectId] = new List<Microsoft.Maui.Graphics.IImage>();
                        if (!loaded.TryGetValue(sprite.ObjectId, out var frames)) loaded[sprite.ObjectId] = frames = new();
                        frames.Add(image);
                    }
                }''',
'''                var binaryObjectIds = new HashSet<byte>();
                var imageIds = new Dictionary<byte, List<string>>();
                Microsoft.Maui.Graphics.IImage? startSprite = null;
                foreach (var sprite in binarySprites.Sprites)
                {
                    using var pngStream = new MemoryStream(SonLVL.Core.Sprites.SpritePngEncoder.Encode(sprite.Bitmap));
                    var image = PlatformImage.FromStream(pngStream);
                    if (image is null) continue;
                    if (sprite.ObjectId == 0xFF)
                    {
                        startSprite ??= image;
                        continue;
                    }
                    if (binaryObjectIds.Add(sprite.ObjectId))
                    {
                        loaded[sprite.ObjectId] = new List<Microsoft.Maui.Graphics.IImage>();
                        imageIds[sprite.ObjectId] = new List<string>();
                    }
                    if (!loaded.TryGetValue(sprite.ObjectId, out var frames)) loaded[sprite.ObjectId] = frames = new();
                    frames.Add(image);
                    if (!imageIds.TryGetValue(sprite.ObjectId, out var ids)) imageIds[sprite.ObjectId] = ids = new();
                    ids.Add(sprite.ImageId);
                }
                _workspace.SetStartSprite(startSprite);
                _workspace.SetSubtypeFrames(BuildSubtypeFrames(project, imageIds));''')

edit(main, "    private static async Task<string> ExtractProjectArchiveAsync(string archivePath)",
'''    private static Dictionary<byte, Dictionary<byte, int>> BuildSubtypeFrames(
        SonLvlProject project, Dictionary<byte, List<string>> imageIds)
    {
        var result = new Dictionary<byte, Dictionary<byte, int>>();
        foreach (var definition in project.ObjectDefinitions)
        {
            if (definition.XmlPath is null || !definition.XmlExists) continue;
            if (!byte.TryParse(definition.Id, System.Globalization.NumberStyles.HexNumber, null, out byte id)) continue;
            if (!imageIds.TryGetValue(id, out List<string>? ids)) continue;
            try
            {
                var document = System.Xml.Linq.XDocument.Load(definition.XmlPath);
                var map = new Dictionary<byte, int>();
                foreach (var subtype in document.Descendants().Where(x => x.Name.LocalName.Equals("Subtype", StringComparison.OrdinalIgnoreCase)))
                {
                    string? sid = (string?)subtype.Attribute("id");
                    string? image = (string?)subtype.Attribute("image");
                    if (sid is null || image is null) continue;
                    if (!byte.TryParse(sid, System.Globalization.NumberStyles.HexNumber, null, out byte subId)) continue;
                    int frame = ids.FindIndex(x => x.Equals(image, StringComparison.OrdinalIgnoreCase));
                    if (frame >= 0) map[subId] = frame;
                }
                if (map.Count > 0) result[id] = map;
            }
            catch (Exception ex) when (ex is System.Xml.XmlException or IOException) { }
        }
        return result;
    }

    private static async Task<string> ExtractProjectArchiveAsync(string archivePath)''')

# Fecha o método da fase se um patch antigo deixou "\\n    }" literal na mesma linha.
text = main.read_text(encoding="utf-8")
broken = '\\n    }\\n'
fixed_lines = []
changed = False
for line in text.splitlines():
    if "await DisplayAlert(level.Name," in line and line.endswith(broken):
        fixed_lines.append(line[: -len(broken)])
        fixed_lines.append("    }")
        changed = True
    else:
        fixed_lines.append(line)
if changed:
    main.write_text("\n".join(fixed_lines) + "\n", encoding="utf-8")
    print("  MainPage.cs: fechamento do método da fase corrigido")
else:
    print("  MainPage.cs: fechamento do método já estava correto")

# O quadro 8x8 em (0,0) é completado até 16x16 para a origem ficar no centro.
# O teste antigo pedia largura 8 e por isso falhava depois desse ajuste.
tests = [p for p in Path("source").rglob("Program.cs") if "SonLVL.Core.Tests" in p.as_posix()]
if len(tests) == 1:
    edit(tests[0],
         'if (loadedSprites.Sprites.Count != 2 || loadedSprites.Sprites[0].Bitmap.Width != 8 || loadedSprites.Sprites[0].ImageId != "idle" || loadedSprites.Sprites[1].ImageId != "walk")',
         'if (loadedSprites.Sprites.Count != 2 || loadedSprites.Sprites[0].Bitmap.Width != 16 || loadedSprites.Sprites[0].ImageId != "idle" || loadedSprites.Sprites[1].ImageId != "walk")')
else:
    print(f"  AVISO Program.cs de testes: encontrei {len(tests)}")

# v2.7 já lê S1/S2 com isS1/isS3K. Os patches antigos usam s1Objects/s2Objects
# sem declarar essas variáveis, e o APK não compila.
text = main.read_text(encoding="utf-8")
anchor = '''        bool isS1 = objectFormat.Equals("S1", StringComparison.OrdinalIgnoreCase)
            || objectFormat.Equals("S2", StringComparison.OrdinalIgnoreCase)
            || objectFormat.Equals("SCD", StringComparison.OrdinalIgnoreCase)
            || objectFormat.Equals("SCDPC", StringComparison.OrdinalIgnoreCase);
'''
decl = anchor + '''        bool s1Objects = objectFormat.Equals("S1", StringComparison.OrdinalIgnoreCase);
        bool s2Objects = objectFormat.Equals("S2", StringComparison.OrdinalIgnoreCase)
            || objectFormat.Equals("S2NA", StringComparison.OrdinalIgnoreCase);
'''
if "bool s1Objects" in text and "bool s2Objects" in text:
    print("  MainPage.cs: s1Objects/s2Objects já declarados")
elif text.count(anchor) == 1:
    main.write_text(text.replace(anchor, decl, 1), encoding="utf-8")
    print("  MainPage.cs: s1Objects/s2Objects declarados")
else:
    print(f"  AVISO MainPage.cs: âncora isS1 encontrada {text.count(anchor)} vezes")

print("Ajustes finais do editor aplicados.")
