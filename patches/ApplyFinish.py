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

# Auto-corrige endian da paleta clássica: se o verde vira roxo (G baixo, R+B alto),
# o arquivo está little-endian e nós trocamos.
edit(codec,
     """        bool fourBit = format == "SKC";
        int count = data.Length / 2;
        var colors = new uint[count];
        for (int i = 0; i < count; i++)
        {
            // Classic CRAM is big-endian. SKC (PC collection) stores 4-bit words little-endian.
            ushort word = fourBit
                ? (ushort)(data[i * 2] | (data[i * 2 + 1] << 8))
                : (ushort)((data[i * 2] << 8) | data[i * 2 + 1]);
            colors[i] = DecodeCramWord(word, fourBit);
        }
        return colors;""",
     """        bool fourBit = format == "SKC";
        int count = data.Length / 2;
        var colors = new uint[count];
        bool useLittle = fourBit;
        if (!fourBit && count > 4)
        {
            long gSum = 0, rbSum = 0;
            int sample = Math.Min(count, 16);
            for (int i = 0; i < sample; i++)
            {
                ushort w = (ushort)((data[i * 2] << 8) | data[i * 2 + 1]);
                uint c = DecodeCramWord(w, false);
                gSum += (c >> 8) & 0xFF;
                rbSum += ((c >> 16) & 0xFF) + (c & 0xFF);
            }
            if (gSum * 2 < rbSum) useLittle = true;
        }
        for (int i = 0; i < count; i++)
        {
            ushort word = useLittle
                ? (ushort)(data[i * 2] | (data[i * 2 + 1] << 8))
                : (ushort)((data[i * 2] << 8) | data[i * 2 + 1]);
            colors[i] = DecodeCramWord(word, fourBit);
        }
        return colors;""")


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

HUD_ASSETS_B64 = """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"""
# HUD do SonLVL de PC e a animação loadanim enquanto os arquivos da fase carregam.
import base64, zlib
if not list(Path("source").rglob("HudAssets.cs")):
    editor = main.parent / "Editor"
    editor.mkdir(parents=True, exist_ok=True)
    (editor / "HudAssets.cs").write_bytes(zlib.decompress(base64.b64decode(HUD_ASSETS_B64)))
    print("  HudAssets.cs: fonte do HUD e loadanim gravados")
else:
    print("  HudAssets.cs: já existe")

for hud in Path("source").rglob("HudAssets.cs"):
    hud_text = hud.read_text(encoding="utf-8")
    alias = "using IImage = Microsoft.Maui.Graphics.IImage;\n"
    if alias in hud_text:
        print("  HudAssets.cs: IImage já desambiguado")
    else:
        needle = "using Microsoft.Maui.Graphics;\n"
        hud_text = hud_text.replace(needle, needle + alias, 1) if needle in hud_text else alias + hud_text
        hud.write_text(hud_text, encoding="utf-8")
        print("  HudAssets.cs: IImage desambiguado")

old_hud = "\n".join([
    "    private void DrawHud(ICanvas canvas, float left, float top)",
    "    {",
    "        if (workspace.Layout is not { } hudLayout) return;",
    "        if (workspace.Mode is not (EditorMode.Level or EditorMode.Objects or EditorMode.Foreground or EditorMode.Background)) return;",
    "        int screenX = Math.Max(0, (int)(left / ObjectScale));",
    "        int screenY = Math.Max(0, (int)(top / ObjectScale));",
    "        int levelWidth = hudLayout.Foreground.GetLength(0) * workspace.ChunkPixels;",
    "        int levelHeight = hudLayout.Foreground.GetLength(1) * workspace.ChunkPixels;",
    "        string[] lines =",
    "        {",
    '            $"SCREEN POS: {screenX:X4} {screenY:X4}",',
    '            $"LEVEL SIZE: {levelWidth:X4} {levelHeight:X4}",',
    '            $"OBJECTS: {workspace.Objects.Count}",',
    '            $"RINGS: {workspace.Rings.Count}"',
    "        };",
    "        canvas.FontSize = 11;",
    "        for (int i = 0; i < lines.Length; i++)",
    "        {",
    "            float y = 8 + i * 15;",
    "            canvas.FontColor = Colors.Black;",
    "            canvas.DrawString(lines[i], 11, y + 1, 260, 14, HorizontalAlignment.Left, VerticalAlignment.Center);",
    '            canvas.FontColor = Color.FromArgb("#FFE45C");',
    "            canvas.DrawString(lines[i], 10, y, 260, 14, HorizontalAlignment.Left, VerticalAlignment.Center);",
    "        }",
    "    }",
])
new_hud = "\n".join([
    "    private void DrawHud(ICanvas canvas, float left, float top)",
    "    {",
    "        if (workspace.Layout is not { } hudLayout) return;",
    "        if (workspace.Mode is not (EditorMode.Level or EditorMode.Objects or EditorMode.Foreground or EditorMode.Background)) return;",
    "        int screenX = Math.Max(0, (int)(left / ObjectScale));",
    "        int screenY = Math.Max(0, (int)(top / ObjectScale));",
    "        int levelWidth = hudLayout.Foreground.GetLength(0) * workspace.ChunkPixels;",
    "        int levelHeight = hudLayout.Foreground.GetLength(1) * workspace.ChunkPixels;",
    "        try",
    "        {",
    '            HudBox row = SonicHud.Draw(canvas, 8, 8, "SCREEN POS: ", false);',
    '            SonicHud.Draw(canvas, row.Right, row.Y, $"{screenX:X4} {screenY:X4}", true);',
    '            row = SonicHud.Draw(canvas, 8, row.Bottom, "LEVEL SIZE: ", false);',
    '            SonicHud.Draw(canvas, row.Right, row.Y, $"{levelWidth:X4} {levelHeight:X4}", true);',
    '            SonicHud.Draw(canvas, 8, row.Bottom, "OBJECTS: " + workspace.Objects.Count + "\\nRINGS: " + workspace.Rings.Count, false);',
    "        }",
    "        catch (Exception)",
    "        {",
    '            canvas.FontColor = Color.FromArgb("#FFE45C");',
    "            canvas.FontSize = 11;",
    '            canvas.DrawString($"SCREEN POS: {screenX:X4} {screenY:X4}", 10, 8, 280, 14, HorizontalAlignment.Left, VerticalAlignment.Center);',
    "        }",
    "    }",
])
edit(draw, old_hud, new_hud)
edit(draw, old_hud.replace(" * workspace.ChunkPixels;", " * 128;"), new_hud)

edit(main, "    private SonLvlProject? _loadedProject;", "\n".join([
    "    private SonLvlProject? _loadedProject;",
    "    private Grid? _loadOverlay;",
    "    private Image? _loadAnimImage;",
    "    private Microsoft.Maui.Dispatching.IDispatcherTimer? _loadTimer;",
    "    private bool _loadTimerHooked;",
    "    private int _loadStep;",
    "    private int _loadHold;",
]))

edit(main, "        Content = edRoot;", "\n".join([
    "        _loadAnimImage = new Image",
    "        {",
    "            WidthRequest = 220, HeightRequest = 240, Aspect = Aspect.AspectFit,",
    "            HorizontalOptions = LayoutOptions.Center",
    "        };",
    "        var loadCard = new VerticalStackLayout",
    "        {",
    "            Spacing = 10, Padding = 16,",
    "            HorizontalOptions = LayoutOptions.Center, VerticalOptions = LayoutOptions.Center,",
    "            Children =",
    "            {",
    "                _loadAnimImage,",
    "                new Label",
    "                {",
    '                    Text = "CARREGANDO",',
    '                    TextColor = Color.FromArgb("#FFE45C"),',
    "                    FontSize = 18,",
    "                    HorizontalTextAlignment = TextAlignment.Center",
    "                }",
    "            }",
    "        };",
    "        _loadOverlay = new Grid",
    "        {",
    "            IsVisible = false,",
    '            BackgroundColor = Color.FromArgb("#D010141B"),',
    "            Children = { loadCard }",
    "        };",
    "        edRoot.Add(_loadOverlay, 0, 0);",
    "        Grid.SetRowSpan(_loadOverlay, 5);",
    "        Content = edRoot;",
]))

edit(main,
    "    private async Task LoadProjectLevelAsync(SonLvlProject project, SonLvlLevel level)\n    {\n        string summary = ",
    "    private async Task LoadProjectLevelAsync(SonLvlProject project, SonLvlLevel level)\n    {\n        ShowStageLoading();\n        await Task.Delay(1);\n        try\n        {\n        string summary = ")

edit(main, "\n".join([
    '        await DisplayAlert(level.Name, $"{summary}\\n\\n{statusText}\\n\\nRecursos da fase:\\n{details}", "OK");',
    "    }",
    "    private readonly Dictionary<byte, string> _spriteIssues = new();",
]), "\n".join([
    "        HideStageLoading();",
    '        await DisplayAlert(level.Name, $"{summary}\\n\\n{statusText}\\n\\nRecursos da fase:\\n{details}", "OK");',
    "        }",
    "        finally { HideStageLoading(); }",
    "    }",
    "",
    "    private void ShowStageLoading()",
    "    {",
    "        if (_loadOverlay is null) return;",
    "        _loadStep = 0;",
    "        _loadHold = 0;",
    "        if (_loadAnimImage is not null && SonicHud.LoadScript.Length > 0)",
    "            _loadAnimImage.Source = ImageSource.FromStream(() => new MemoryStream(SonicHud.LoadFramePng(SonicHud.LoadScript[0])));",
    "        _loadOverlay.IsVisible = true;",
    "        _loadTimer ??= Dispatcher.CreateTimer();",
    "        _loadTimer.Interval = TimeSpan.FromMilliseconds(17);",
    "        _loadTimer.IsRepeating = true;",
    "        if (!_loadTimerHooked)",
    "        {",
    "            _loadTimer.Tick += (_, _) => AdvanceLoadAnim();",
    "            _loadTimerHooked = true;",
    "        }",
    "        _loadTimer.Start();",
    "    }",
    "",
    "    private void AdvanceLoadAnim()",
    "    {",
    "        if (++_loadHold < SonicHud.LoadSpeed) return;",
    "        _loadHold = 0;",
    "        byte[] script = SonicHud.LoadScript;",
    "        if (script.Length == 0 || _loadAnimImage is null) return;",
    "        if (_loadStep >= script.Length - 1)",
    "            _loadStep = Math.Max(0, script.Length - SonicHud.LoadLoopBack);",
    "        else",
    "            _loadStep++;",
    "        int frame = script[_loadStep];",
    "        _loadAnimImage.Source = ImageSource.FromStream(() => new MemoryStream(SonicHud.LoadFramePng(frame)));",
    "    }",
    "",
    "    private void HideStageLoading()",
    "    {",
    "        _loadTimer?.Stop();",
    "        if (_loadOverlay is not null) _loadOverlay.IsVisible = false;",
    "    }",
    "",
    "    private readonly Dictionary<byte, string> _spriteIssues = new();",
]))

print("Ajustes finais do editor aplicados.")
# Editor visual de chunks e blocos (imagem, como no SonLVL de PC) e sprite pelo subtipo.
edit(work, '''        SelectedChunkIndex = chunkIndex >= 0 && chunkIndex < _chunks.Count ? chunkIndex : -1;
        SelectedChunkCellIndex = cellIndex >= 0 && cellIndex < 64 ? cellIndex : -1;''',
'''        if (chunkIndex < 0 || chunkIndex >= _chunks.Count) { SelectedChunkIndex = SelectedChunkCellIndex = -1; return; }
        SelectedChunkIndex = chunkIndex;
        SelectedChunkCellIndex = cellIndex >= 0 && cellIndex < _chunks[chunkIndex].Length ? cellIndex : -1;''')
edit(work, "chunkIndex < _chunks.Count && cellIndex >= 0 && cellIndex < 64)",
     "chunkIndex < _chunks.Count && cellIndex >= 0 && cellIndex < _chunks[chunkIndex].Length)")
edit(work, "Enumerable.Range(0, 64).Select(_ => new ChunkBlockEntry(0, false, false, 0, 0)).ToArray()",
     "Enumerable.Range(0, _chunks.Count > 0 && _chunks[0].Length == 256 ? 256 : 64).Select(_ => new ChunkBlockEntry(0, false, false, 0, 0)).ToArray()")
edit(work, "    public int SelectedChunkCellIndex { get; private set; } = -1;",
'''    public int SelectedChunkCellIndex { get; private set; } = -1;
    public int ChunkBrushBlock { get; set; } = -1;''')
edit(draw, "if (workspace.GetObjectSprite(item.Id) is IImage sprite)",
     "if (workspace.GetObjectSprite(item.Id, item.SubType) is IImage sprite)")

old_catalog = '''    private void DrawChunkCatalog(ICanvas canvas, float left, float top, float right, float bottom)
    {
        if (workspace.Chunks.Count == 0) return;
        int index = workspace.SelectedChunkIndex >= 0 ? workspace.SelectedChunkIndex : 0;
        if (index >= workspace.Chunks.Count) return;
        const float cell = 28f;
        ChunkBlockEntry[] chunk = workspace.Chunks[index];
        for (int i = 0; i < 64; i++)
        {
            float x = (i % 8) * cell, y = (i / 8) * cell;
            if (x + cell < left || x > right || y + cell < top || y > bottom) continue;
            canvas.FillColor = TileColor(chunk[i].Block);
            canvas.FillRectangle(x, y, cell - 1, cell - 1);
            if (workspace.SelectedChunkCellIndex == i)
            {
                canvas.StrokeColor = Color.FromArgb("#FFD166"); canvas.StrokeSize = 2;
                canvas.DrawRectangle(x + 1, y + 1, cell - 3, cell - 3);
            }
            canvas.FontColor = Colors.White; canvas.FontSize = 8;
            canvas.DrawString(chunk[i].Block.ToString("X2"), x, y, cell, cell, HorizontalAlignment.Center, VerticalAlignment.Center);
        }
        canvas.FontColor = Color.FromArgb("#F0F4FA"); canvas.FontSize = 11;
        canvas.DrawString($"Chunk {index}", 0, 8 * cell + 4, 8 * cell, 18, HorizontalAlignment.Left, VerticalAlignment.Center);
    }'''

new_catalog = r'''    private readonly Dictionary<int, (byte[] Png, IImage Image)> _chunkViews = new();
    private readonly Dictionary<int, (byte[] Png, IImage Image)> _blockViews = new();

    private IImage? ViewOf(Dictionary<int, (byte[] Png, IImage Image)> cache, int key, byte[]? png)
    {
        if (png is null) return null;
        if (cache.TryGetValue(key, out var hit) && ReferenceEquals(hit.Png, png)) return hit.Image;
        IImage? image = PlatformImage.FromStream(new MemoryStream(png));
        if (image is null) return null;
        cache[key] = (png, image);
        return image;
    }

    private void DrawChunkCatalog(ICanvas canvas, float left, float top, float right, float bottom)
    {
        if (workspace.Chunks.Count == 0) return;
        int index = workspace.SelectedChunkIndex >= 0 ? workspace.SelectedChunkIndex : 0;
        if ((uint)index >= (uint)workspace.Chunks.Count) index = 0;
        ChunkBlockEntry[] chunk = workspace.Chunks[index];
        int side = chunk.Length == 256 ? 16 : 8;
        const float cell = 32f;
        float preview = side * cell;
        const float thumb = 72f, thumbGap = 8f;
        const int thumbCols = 8;
        float thumbStep = thumb + thumbGap;
        float thumbsX = preview + 20f;
        int thumbRows = (workspace.Chunks.Count + thumbCols - 1) / thumbCols;
        const float blockThumb = 40f, blockGap = 6f;
        const int blockCols = 12;
        float blockStep = blockThumb + blockGap;
        float blocksY = Math.Max(preview + 48f, thumbRows * thumbStep) + 18f;

        IImage? big = ViewOf(_chunkViews, index, ChunkPictureBank.ChunkPng(workspace, index));
        if (big is not null) canvas.DrawImage(big, 0, 0, preview, preview);
        else
        {
            canvas.FillColor = Color.FromArgb("#202833");
            canvas.FillRectangle(0, 0, preview, preview);
        }
        canvas.StrokeColor = Color.FromArgb("#3C4A5C");
        canvas.StrokeSize = 1;
        for (int i = 0; i <= side; i++)
        {
            canvas.DrawLine(i * cell, 0, i * cell, preview);
            canvas.DrawLine(0, i * cell, preview, i * cell);
        }
        if (workspace.SelectedChunkCellIndex >= 0 && workspace.SelectedChunkCellIndex < chunk.Length)
        {
            int cx = workspace.SelectedChunkCellIndex % side;
            int cy = workspace.SelectedChunkCellIndex / side;
            canvas.StrokeColor = Color.FromArgb("#FFD166");
            canvas.StrokeSize = 3;
            canvas.DrawRectangle(cx * cell + 1, cy * cell + 1, cell - 2, cell - 2);
        }
        canvas.FontColor = Color.FromArgb("#F0F4FA");
        canvas.FontSize = 13;
        int shownIndex = chunk.Length == 256 ? index + 1 : index;
        canvas.DrawString($"Chunk {shownIndex:X2}  •  toque a célula, depois o bloco", 0, preview + 4, preview, 18, HorizontalAlignment.Left, VerticalAlignment.Center);
        canvas.FontSize = 12;
        canvas.DrawString("Espelhar H", 4, preview + 24, 78, 20, HorizontalAlignment.Center, VerticalAlignment.Center);
        canvas.DrawString("Espelhar V", 88, preview + 24, 78, 20, HorizontalAlignment.Center, VerticalAlignment.Center);

        for (int i = 0; i < workspace.Chunks.Count; i++)
        {
            int col = i % thumbCols, row = i / thumbCols;
            float x = thumbsX + col * thumbStep, y = row * thumbStep;
            if (x + thumb < left || x > right || y + thumb < top || y > bottom) continue;
            IImage? image = ViewOf(_chunkViews, i, ChunkPictureBank.ChunkPng(workspace, i));
            if (image is not null) canvas.DrawImage(image, x, y, thumb, thumb);
            else { canvas.FillColor = TileColor((ushort)i); canvas.FillRectangle(x, y, thumb, thumb); }
            canvas.StrokeColor = i == index ? Color.FromArgb("#FFD166") : Color.FromArgb("#3C4A5C");
            canvas.StrokeSize = i == index ? 3 : 1;
            canvas.DrawRectangle(x, y, thumb, thumb);
            canvas.FontColor = Colors.White;
            canvas.FontSize = 10;
            canvas.DrawString((chunk.Length == 256 ? i + 1 : i).ToString("X2"), x, y + thumb - 14, thumb, 14, HorizontalAlignment.Center, VerticalAlignment.Center);
        }

        canvas.FontColor = Color.FromArgb("#F0F4FA");
        canvas.FontSize = 13;
        canvas.DrawString("Blocos — toque na imagem para pintar a célula", 0, blocksY - 16, 640, 16, HorizontalAlignment.Left, VerticalAlignment.Center);
        for (int i = 0; i < workspace.Blocks.Count; i++)
        {
            int col = i % blockCols, row = i / blockCols;
            float x = col * blockStep, y = blocksY + row * blockStep;
            if (x + blockThumb < left || x > right || y + blockThumb < top || y > bottom) continue;
            IImage? image = ViewOf(_blockViews, i, ChunkPictureBank.BlockPng(workspace, i));
            if (image is not null) canvas.DrawImage(image, x, y, blockThumb, blockThumb);
            else { canvas.FillColor = TileColor((ushort)i); canvas.FillRectangle(x, y, blockThumb, blockThumb); }
            if (workspace.ChunkBrushBlock == i)
            {
                canvas.StrokeColor = Color.FromArgb("#FFD166");
                canvas.StrokeSize = 3;
                canvas.DrawRectangle(x - 1, y - 1, blockThumb + 2, blockThumb + 2);
            }
        }
    }'''

edit(draw, old_catalog, new_catalog)

# PlatformImage lives in Microsoft.Maui.Graphics.Platform.
edit(draw, "using Microsoft.Maui.Graphics;\nusing SonLVL.Core.Formats;",
     "using Microsoft.Maui.Graphics;\nusing Microsoft.Maui.Graphics.Platform;\nusing IImage = Microsoft.Maui.Graphics.IImage;\nusing SonLVL.Core.Formats;\nusing SonLVL.Core.Sprites;")

old_block = '''            BlockPattern b = workspace.Blocks[i];
            TilePattern[] t = { b.TopLeft, b.TopRight, b.BottomLeft, b.BottomRight };
            for (int n = 0; n < 4; n++)
            {
                canvas.FillColor = TileColor(t[n].Tile);
                canvas.FillRectangle(x + (n % 2) * cell, y + (n / 2) * cell, cell - 1, cell - 1);
            }'''
new_block = '''            BlockPattern b = workspace.Blocks[i];
            IImage? image = ViewOf(_blockViews, i, ChunkPictureBank.BlockPng(workspace, i));
            if (image is not null) canvas.DrawImage(image, x, y, cardW, 2 * cell);
            else
            {
                TilePattern[] t = { b.TopLeft, b.TopRight, b.BottomLeft, b.BottomRight };
                for (int n = 0; n < 4; n++)
                {
                    canvas.FillColor = TileColor(t[n].Tile);
                    canvas.FillRectangle(x + (n % 2) * cell, y + (n / 2) * cell, cell - 1, cell - 1);
                }
            }'''
edit(draw, old_block, new_block)

# The picture bank is appended once, after the drawable class.
bank = r'''
internal static class ChunkPictureBank
{
    private static uint[]? _palette;
    private static readonly Dictionary<int, (int Stamp, byte[] Png)> Chunks = new();
    private static readonly Dictionary<int, (int Stamp, byte[] Png)> Blocks = new();

    public static byte[]? ChunkPng(EditorWorkspace workspace, int index)
    {
        if (workspace.ArtPixels is null || (uint)index >= (uint)workspace.Chunks.Count) return null;
        RememberPalette(workspace);
        ChunkBlockEntry[] chunk = workspace.Chunks[index];
        int stamp = Stamp(chunk);
        if (Chunks.TryGetValue(index, out var hit) && hit.Stamp == stamp) return hit.Png;
        var shown = chunk.Length == 256 ? RemapSonic1(chunk) : chunk;
        byte[,] pixels = LevelSceneComposer.ComposeChunk(0, workspace.ArtPixels, workspace.Blocks, new[] { shown });
        byte[] png = ToPng(pixels, workspace.ArtPalette);
        Chunks[index] = (stamp, png);
        return png;
    }

    public static byte[]? BlockPng(EditorWorkspace workspace, int index)
    {
        if (workspace.ArtPixels is null || (uint)index >= (uint)workspace.Blocks.Count) return null;
        RememberPalette(workspace);
        BlockPattern block = workspace.Blocks[index];
        int stamp = BlockStamp(block);
        if (Blocks.TryGetValue(index, out var hit) && hit.Stamp == stamp) return hit.Png;
        byte[] png = ToPng(ComposeBlock(block, workspace.ArtPixels), workspace.ArtPalette);
        Blocks[index] = (stamp, png);
        return png;
    }

    private static void RememberPalette(EditorWorkspace workspace)
    {
        if (ReferenceEquals(_palette, workspace.ArtPalette)) return;
        _palette = workspace.ArtPalette;
        Chunks.Clear();
        Blocks.Clear();
    }

    private static int BlockStamp(BlockPattern block)
    {
        int hash = 17;
        Mix(block.TopLeft); Mix(block.TopRight); Mix(block.BottomLeft); Mix(block.BottomRight);
        return hash;
        void Mix(TilePattern tile) => hash = unchecked(hash * 31 + tile.Tile + (tile.XFlip ? 10007 : 0) + (tile.YFlip ? 20011 : 0) + tile.Palette * 97);
    }

    private static int Stamp(ChunkBlockEntry[] chunk)
    {
        int hash = chunk.Length;
        foreach (ChunkBlockEntry entry in chunk)
            hash = unchecked(hash * 33 + entry.Block + (entry.XFlip ? 0x400 : 0) + (entry.YFlip ? 0x800 : 0) + (entry.Solidity1 << 12));
        return hash;
    }

    private static ChunkBlockEntry[] RemapSonic1(ChunkBlockEntry[] chunk)
    {
        var copy = new ChunkBlockEntry[chunk.Length];
        for (int i = 0; i < chunk.Length; i++)
        {
            ChunkBlockEntry entry = chunk[i];
            copy[i] = entry with { XFlip = entry.YFlip, YFlip = (entry.Solidity1 & 1) != 0 };
        }
        return copy;
    }

    private static byte[,] ComposeBlock(BlockPattern block, byte[,] pixels)
    {
        var output = new byte[16, 16];
        int cols = pixels.GetLength(0) / 8;
        int count = cols * (pixels.GetLength(1) / 8);
        if (cols == 0) return output;
        for (int ty = 0; ty < 2; ty++)
        for (int tx = 0; tx < 2; tx++)
        {
            TilePattern tile = block.Get(tx, ty);
            if (tile.Tile >= count) continue;
            int sx = (tile.Tile % cols) * 8, sy = (tile.Tile / cols) * 8, dx = tx * 8, dy = ty * 8;
            for (int y = 0; y < 8; y++)
            for (int x = 0; x < 8; x++)
                output[dx + x, dy + y] = (byte)(tile.Palette * 16 + (pixels[sx + (tile.XFlip ? 7 - x : x), sy + (tile.YFlip ? 7 - y : y)] & 15));
        }
        return output;
    }

    private static byte[] ToPng(byte[,] pixels, uint[] palette)
    {
        int width = pixels.GetLength(0), height = pixels.GetLength(1);
        var colors = new uint[width * height];
        for (int y = 0; y < height; y++)
        for (int x = 0; x < width; x++)
        {
            int index = palette.Length == 0 ? 0 : pixels[x, y] % palette.Length;
            colors[y * width + x] = palette.Length == 0 ? 0xFF000000 : palette[index] | 0xFF000000;
        }
        return SpritePngEncoder.Encode(new SpriteBitmap(0, 0, width, height, colors));
    }
}
'''
text = draw.read_text(encoding="utf-8")
if "class ChunkPictureBank" not in text:
    draw.write_text(text.rstrip() + "\n" + bank, encoding="utf-8")
    print("  PixelCanvasDrawable.cs: banco de imagens dos chunks")
else:
    print("  PixelCanvasDrawable.cs: banco já existe")

old_hit = '''    private void SelectChunkCellAt(float screenX, float screenY)
    {
        const float cellSize = 28f;
        float x = (screenX - (float)_workspace.PanX) / (float)_workspace.Zoom;
        float y = (screenY - (float)_workspace.PanY) / (float)_workspace.Zoom;
        if (x < 0 || y < 0 || x >= cellSize * 8 || y >= cellSize * 8 || _workspace.Chunks.Count == 0) return;
        int chunkIndex = _workspace.SelectedChunkIndex >= 0 ? _workspace.SelectedChunkIndex : 0;
        int cellIndex = (int)(y / cellSize) * 8 + (int)(x / cellSize);
        _workspace.SelectChunkCell(chunkIndex, cellIndex);
        ChunkBlockEntry entry = _workspace.Chunks[chunkIndex][cellIndex];
        _modeLabel.Text = $"Chunk {chunkIndex:X2} • célula {cellIndex:X2} • bloco {entry.Block:X3} • solidez {entry.Solidity1}/{entry.Solidity2}";
        _canvas.Invalidate();
    }'''
new_hit = r'''    private void SelectChunkCellAt(float screenX, float screenY)
    {
        if (_workspace.Chunks.Count == 0) return;
        float x = (screenX - (float)_workspace.PanX) / (float)_workspace.Zoom;
        float y = (screenY - (float)_workspace.PanY) / (float)_workspace.Zoom;
        int chunkIndex = _workspace.SelectedChunkIndex >= 0 ? _workspace.SelectedChunkIndex : 0;
        if ((uint)chunkIndex >= (uint)_workspace.Chunks.Count) chunkIndex = 0;
        ChunkBlockEntry[] chunk = _workspace.Chunks[chunkIndex];
        int side = chunk.Length == 256 ? 16 : 8;
        const float cell = 32f;
        float preview = side * cell;
        const float thumb = 72f, thumbGap = 8f;
        const int thumbCols = 8;
        float thumbStep = thumb + thumbGap;
        float thumbsX = preview + 20f;
        int thumbRows = (_workspace.Chunks.Count + thumbCols - 1) / thumbCols;
        const float blockThumb = 40f, blockGap = 6f;
        const int blockCols = 12;
        float blockStep = blockThumb + blockGap;
        float blocksY = Math.Max(preview + 48f, thumbRows * thumbStep) + 18f;

        if (y >= preview + 22 && y <= preview + 46 && x >= 0 && x < preview)
        {
            int cellIndex = _workspace.SelectedChunkCellIndex;
            if ((uint)cellIndex >= (uint)chunk.Length) return;
            ChunkBlockEntry entry = chunk[cellIndex];
            bool horizontal = x < 86;
            if (chunk.Length == 256)
                entry = horizontal ? entry with { YFlip = !entry.YFlip } : entry with { Solidity1 = (byte)(entry.Solidity1 ^ 1) };
            else
                entry = horizontal ? entry with { XFlip = !entry.XFlip } : entry with { YFlip = !entry.YFlip };
            _workspace.UpdateChunkCell(chunkIndex, cellIndex, entry);
            _modeLabel.Text = horizontal ? "Chunk espelhado na horizontal" : "Chunk espelhado na vertical";
            _canvas.Invalidate();
            return;
        }
        if (x >= 0 && y >= 0 && x < preview && y < preview)
        {
            int cellIndex = (int)(y / cell) * side + (int)(x / cell);
            if (_workspace.ChunkBrushBlock >= 0)
            {
                ChunkBlockEntry entry = chunk[cellIndex] with { Block = (ushort)_workspace.ChunkBrushBlock };
                _workspace.UpdateChunkCell(chunkIndex, cellIndex, entry);
                _modeLabel.Text = $"Célula {cellIndex:X2} pintada com o bloco {_workspace.ChunkBrushBlock:X3}";
            }
            else
            {
                _workspace.SelectChunkCell(chunkIndex, cellIndex);
                _modeLabel.Text = $"Chunk {chunkIndex:X2} • célula {cellIndex:X2} • bloco {chunk[cellIndex].Block:X3}. Toque um bloco para pintar.";
            }
            _canvas.Invalidate();
            return;
        }
        if (x >= thumbsX && y >= 0 && y < thumbRows * thumbStep)
        {
            float local = x - thumbsX;
            int col = (int)(local / thumbStep);
            int row = (int)(y / thumbStep);
            if (col < thumbCols && local % thumbStep <= thumb && y % thumbStep <= thumb)
            {
                int picked = row * thumbCols + col;
                if ((uint)picked < (uint)_workspace.Chunks.Count)
                {
                    _workspace.SelectChunkCell(picked, 0);
                    _modeLabel.Text = $"Chunk {picked:X2} selecionado";
                    _canvas.Invalidate();
                }
            }
            return;
        }
        if (y >= blocksY && x >= 0)
        {
            int col = (int)(x / blockStep);
            int row = (int)((y - blocksY) / blockStep);
            if (col < blockCols && x % blockStep <= blockThumb && (y - blocksY) % blockStep <= blockThumb)
            {
                int block = row * blockCols + col;
                if ((uint)block < (uint)_workspace.Blocks.Count)
                {
                    _workspace.ChunkBrushBlock = block;
                    int cellIndex = _workspace.SelectedChunkCellIndex;
                    if ((uint)cellIndex < (uint)chunk.Length)
                    {
                        _workspace.UpdateChunkCell(chunkIndex, cellIndex, chunk[cellIndex] with { Block = (ushort)block });
                        _modeLabel.Text = $"Bloco {block:X3} pintado na célula {cellIndex:X2}";
                    }
                    else _modeLabel.Text = $"Bloco {block:X3} escolhido. Toque uma célula do chunk.";
                    _canvas.Invalidate();
                }
            }
        }
    }'''
edit(main, old_hit, new_hit)

edit(main, '''                if (cell < 0 || cell >= 64)
                {
                    string? cellText = await DisplayPromptAsync("Editar chunk", "Célula (0–63; esquerda para direita, cima para baixo):", initialValue: "0");
                    if (cellText is null || !int.TryParse(cellText, out cell) || cell < 0 || cell >= 64) return;
                }''',
'''                int cellCount = _workspace.Chunks[ci].Length;
                if (cell < 0 || cell >= cellCount)
                {
                    string? cellText = await DisplayPromptAsync("Editar chunk", $"Célula (0–{cellCount - 1}):", initialValue: "0");
                    if (cellText is null || !int.TryParse(cellText, out cell) || cell < 0 || cell >= cellCount) return;
                }''')

old_chips = """            var chip = new Button
            {
                Text = i.ToString("X2"), FontSize = 11, Padding = new Thickness(8, 4),
                MinimumWidthRequest = 42, HeightRequest = 38, CornerRadius = 7,
                BackgroundColor = (!_workspace.LayoutEraseMode && _workspace.LayoutBrush == i) ? Color.FromArgb("#E0A43A") : Color.FromArgb("#263244"),
                TextColor = Colors.White
            };
            chip.Clicked += (_, _) =>
            {
                _workspace.SetLayoutBrush((ushort)chunkIndex);
                _layoutFillMode = false;
                _modeLabel.Text = $"Pincel selecionado: chunk {chunkIndex:X2}";
                RefreshLayoutPalette();
            };
            _layoutPalette.Add(chip);"""
new_chips = """            if (ChunkPictureBank.ChunkPng(_workspace, pictureIndex) is byte[] png)
            {
                var imageChip = new ImageButton
                {
                    Source = ImageSource.FromStream(() => new MemoryStream(png)),
                    WidthRequest = 52, HeightRequest = 52, Padding = 2, CornerRadius = 6,
                    Aspect = Aspect.AspectFit,
                    BackgroundColor = (!_workspace.LayoutEraseMode && _workspace.LayoutBrush == chunkIndex) ? Color.FromArgb("#E0A43A") : Color.FromArgb("#263244")
                };
                imageChip.Clicked += (_, _) =>
                {
                    _workspace.SetLayoutBrush((ushort)chunkIndex);
                    _layoutFillMode = false;
                    _modeLabel.Text = $"Pincel selecionado: chunk {chunkIndex:X2}";
                    RefreshLayoutPalette();
                };
                _layoutPalette.Add(imageChip);
            }
            else
            {
                var chip = new Button
                {
                    Text = chunkIndex.ToString("X2"), FontSize = 11, Padding = new Thickness(8, 4),
                    MinimumWidthRequest = 42, HeightRequest = 38, CornerRadius = 7,
                    BackgroundColor = (!_workspace.LayoutEraseMode && _workspace.LayoutBrush == chunkIndex) ? Color.FromArgb("#E0A43A") : Color.FromArgb("#263244"),
                    TextColor = Colors.White
                };
                chip.Clicked += (_, _) =>
                {
                    _workspace.SetLayoutBrush((ushort)chunkIndex);
                    _layoutFillMode = false;
                    _modeLabel.Text = $"Pincel selecionado: chunk {chunkIndex:X2}";
                    RefreshLayoutPalette();
                };
                _layoutPalette.Add(chip);
            }"""
edit(main, old_chips, new_chips)

# Sonic 1: o índice 0 do layout é o chunk vazio. O arquivo começa no chunk 1.
edit(main, '''        int formatLimit = _workspace.LayoutFormat == LayoutGameFormat.Sonic1Separate ? 128 : 256;
        int count = Math.Min(_workspace.Chunks.Count, formatLimit);
        for (int i = 0; i < count; i++)
        {
            int chunkIndex = i;''',
'''        int formatLimit = _workspace.LayoutFormat == LayoutGameFormat.Sonic1Separate ? 128 : 256;
        bool sonic1Chunks = _workspace.Chunks.Count > 0 && _workspace.Chunks[0].Length == 256;
        int count = Math.Min(_workspace.Chunks.Count, sonic1Chunks ? formatLimit - 1 : formatLimit);
        for (int i = 0; i < count; i++)
        {
            int pictureIndex = i;
            int chunkIndex = sonic1Chunks ? i + 1 : i;''')

# Editar um bloco/célula tem de aparecer na fase, não só no catálogo.
edit(work, "{ if (index >= 0 && index < _blocks.Count) { _blocks[index] = value; BlockChunkDataDirty = true; } }",
     "{ if (index >= 0 && index < _blocks.Count) { _blocks[index] = value; BlockChunkDataDirty = true; RefreshSceneArt(); } }")
edit(work, "{ _chunks[chunkIndex][cellIndex] = value; SelectedChunkIndex = chunkIndex; SelectedChunkCellIndex = cellIndex; BlockChunkDataDirty = true; }",
     "{ _chunks[chunkIndex][cellIndex] = value; SelectedChunkIndex = chunkIndex; SelectedChunkCellIndex = cellIndex; BlockChunkDataDirty = true; RefreshSceneArt(); }")
edit(work, "    public void MarkBlockChunkDataSaved() => BlockChunkDataDirty = false;",
'''    public void MarkBlockChunkDataSaved() => BlockChunkDataDirty = false;
    public void RefreshSceneArt()
    {
        if (RegionCache is null) return;
        RegionCache.Retarget(_blocks, SceneChunks());
    }
    private IReadOnlyList<ChunkBlockEntry[]> SceneChunks()
    {
        if (_chunks.Count == 0 || _chunks[0].Length != 256) return _chunks;
        var blank = Enumerable.Repeat(new ChunkBlockEntry(0x3FF, false, false, 0, 0), 256).ToArray();
        return _chunks.Select(c => c.Select(e => new ChunkBlockEntry(e.Block, e.YFlip, (e.Solidity1 & 1) != 0, 0, 0)).ToArray()).Prepend(blank).ToList();
    }''')

cache = one("LevelSceneRegionCache.cs")
edit(cache, "readonly byte[,] tiles; readonly IReadOnlyList<BlockPattern> blocks;\n    readonly IReadOnlyList<ChunkBlockEntry[]> chunks; readonly Action invalidate;",
     "readonly byte[,] tiles; IReadOnlyList<BlockPattern> blocks;\n    IReadOnlyList<ChunkBlockEntry[]> chunks; readonly Action invalidate;")
edit(cache, "    public int ChunkPixelSize => chunks.Count > 0 && chunks[0].Length == 256 ? 256 : 128;",
'''    public int ChunkPixelSize => chunks.Count > 0 && chunks[0].Length == 256 ? 256 : 128;
    public void Retarget(IReadOnlyList<BlockPattern> nextBlocks, IReadOnlyList<ChunkBlockEntry[]> nextChunks)
    {
        lock (gate) { blocks = nextBlocks; chunks = nextChunks; cache.Clear(); lru.Clear(); pending.Clear(); }
        invalidate();
    }''')

# Sonic 1 grava 256 células. Os bits continuam os mesmos que o leitor já usa.
edit(codec if False else one("ChunkBlockCodec.cs"),
'''        ArgumentNullException.ThrowIfNull(chunks);
        byte[] data = new byte[checked(chunks.Count * ChunkEntrySize)];
        for (int c = 0; c < chunks.Count; c++)
        {
            if (chunks[c] is null || chunks[c].Length != 64)
                throw new InvalidDataException($"Chunk {c} precisa conter exatamente 64 blocos.");
            for (int i = 0; i < 64; i++)
            {
                ChunkBlockEntry e = chunks[c][i];
                if (e.Block > 0x03FF || e.Solidity1 > 3 || e.Solidity2 > 3)
                    throw new InvalidDataException($"Entrada inválida no chunk {c}, célula {i}.");
                ushort value = (ushort)(e.Block | (e.XFlip ? 0x0400 : 0) | (e.YFlip ? 0x0800 : 0)
                    | ((e.Solidity1 & 3) << 12) | ((e.Solidity2 & 3) << 14));
                WriteU16(data, c * ChunkEntrySize + i * 2, value, order);
            }
        }''',
'''        ArgumentNullException.ThrowIfNull(chunks);
        int cells = chunks.Count == 0 || chunks[0] is null ? 64 : chunks[0].Length;
        if (cells != 64 && cells != 256)
            throw new InvalidDataException("Cada chunk precisa ter 64 blocos (128px) ou 256 blocos (Sonic 1).");
        byte[] data = new byte[checked(chunks.Count * cells * 2)];
        for (int c = 0; c < chunks.Count; c++)
        {
            if (chunks[c] is null || chunks[c].Length != cells)
                throw new InvalidDataException($"Chunk {c} precisa conter exatamente {cells} blocos.");
            for (int i = 0; i < cells; i++)
            {
                ChunkBlockEntry e = chunks[c][i];
                if (e.Block > 0x03FF || e.Solidity1 > 3 || e.Solidity2 > 3)
                    throw new InvalidDataException($"Entrada inválida no chunk {c}, célula {i}.");
                ushort value = (ushort)(e.Block | (e.XFlip ? 0x0400 : 0) | (e.YFlip ? 0x0800 : 0)
                    | ((e.Solidity1 & 3) << 12) | ((e.Solidity2 & 3) << 14));
                WriteU16(data, (c * cells + i) * 2, value, order);
            }
        }''')

# C# do SonLVL: a arte muitas vezes está na classe base (CorkFloor, Spikes) ou em LevelArt.
code = one("SpriteCodeDefinitionReader.cs")
edit(code, '''                string body = ClassBody(code, type);
                if (!TryFindArt(body, root, codeFile, out string artPath, out string compression)
                    || !TryFindMap(body, root, codeFile, out string mapPath, out int frame, out int palette))
                {
                    result.Add(new(definition.Id, definition.Name, "cs", Array.Empty<SpriteArtSource>(), null,
                        "objeto em C# sem arte/mapa que dê para ler sem executar o código."));
                    continue;
                }
                var source = new SpriteArtSource(artPath, compression, -1, File.Exists(artPath));''',
'''                string body = ClassBody(code, type);
                if (!TryDescribe(body, root, codeFile, false, out string artPath, out string compression, out int artOffset, out string mapPath, out int frame, out int palette)
                    && !TryDescribe(code, root, codeFile, true, out artPath, out compression, out artOffset, out mapPath, out frame, out palette))
                {
                    result.Add(new(definition.Id, definition.Name, "cs", Array.Empty<SpriteArtSource>(), null,
                        "objeto em C# sem arte/mapa que dê para ler sem executar o código."));
                    continue;
                }
                bool levelArt = artPath.Equals("LevelArt", StringComparison.OrdinalIgnoreCase);
                var source = new SpriteArtSource(artPath, compression, artOffset, levelArt || File.Exists(artPath));''')
edit(code, "    private static string ClassBody(string code, string? type)",
'''    private static bool TryDescribe(string body, string root, string codePath, bool preferLast,
        out string artPath, out string compression, out int artOffset, out string mapPath, out int frame, out int palette)
    {
        artPath = ""; compression = ""; artOffset = -1; mapPath = ""; frame = 0; palette = 0;
        Match built = Regex.Match(body,
            @"BuildSpritesProperties\(\s*@?""([^""]+\.asm)""(?:\s*,\s*@?""([^""]+)""\s*,\s*(-?\d+)\s*,\s*(\d+))?\s*\)",
            RegexOptions.IgnoreCase);
        if (built.Success && Resolve(root, codePath, built.Groups[1].Value, out mapPath))
        {
            if (built.Groups[2].Success && built.Groups[2].Value.Length > 0)
            {
                artOffset = int.Parse(built.Groups[3].Value, System.Globalization.CultureInfo.InvariantCulture);
                palette = int.Parse(built.Groups[4].Value, System.Globalization.CultureInfo.InvariantCulture);
                string artName = built.Groups[2].Value;
                if (artName.Equals("LevelArt", StringComparison.OrdinalIgnoreCase))
                { artPath = "LevelArt"; compression = "Uncompressed"; return true; }
                if (Resolve(root, codePath, artName, out artPath))
                { compression = CompressionOf(artPath); if (compression.Length == 0) compression = "Nemesis"; return true; }
            }
            else { artPath = "LevelArt"; compression = "Uncompressed"; artOffset = -32; palette = 2; return true; }
        }
        if (TryFindArt(body, root, codePath, out artPath, out compression, preferLast)
            && TryFindMap(body, root, codePath, out mapPath, out frame, out palette, preferLast))
            return true;
        if (body.Contains("LevelArt", StringComparison.OrdinalIgnoreCase)
            && TryFindMap(body, root, codePath, out mapPath, out frame, out palette, preferLast))
        {
            artPath = "LevelArt"; compression = "Uncompressed";
            Match shifted = Regex.Match(body, @"LevelArt""\s*,\s*(-?\d+)\s*,\s*(\d+)");
            if (shifted.Success)
            {
                artOffset = int.Parse(shifted.Groups[1].Value, System.Globalization.CultureInfo.InvariantCulture);
                palette = int.Parse(shifted.Groups[2].Value, System.Globalization.CultureInfo.InvariantCulture);
            }
            return true;
        }
        return false;
    }

    private static string ClassBody(string code, string? type)''')
edit(code, '''    private static bool TryFindArt(string body, string root, string codePath, out string path, out string compression)
    {
        path = "";
        compression = "";
        Match call = ArtCall.Match(body);
        if (call.Success && Resolve(root, codePath, call.Groups[1].Value, out path))
        {
            compression = call.Groups[2].Value;
            return true;
        }''',
'''    private static bool TryFindArt(string body, string root, string codePath, out string path, out string compression, bool preferLast = false)
    {
        path = "";
        compression = "";
        var calls = ArtCall.Matches(body).Cast<Match>();
        foreach (Match call in preferLast ? calls.Reverse() : calls)
        {
            if (!Resolve(root, codePath, call.Groups[1].Value, out path)) continue;
            compression = call.Groups[2].Value;
            return true;
        }''')

# Quadros extras dos objetos em C#: o subtipo escolhe a imagem, como no PC.
renderer = one("SpriteProjectRenderer.cs")
edit(renderer, '''                SpriteBitmap bitmap = SpriteFrameRenderer.Render(frames[selectedMappingFrame], art, palette, dplcFrame, mapping.StartPalette);
                if (!bitmap.Pixels.Any(pixel => pixel != 0) && frames.Count > 1)
                {
                    for (int attempt = 0; attempt < frames.Count; attempt++)
                    {
                        if (attempt == selectedMappingFrame) continue;
                        SpriteBitmap candidate = SpriteFrameRenderer.Render(frames[attempt], art, palette, dplcFrame, mapping.StartPalette);
                        if (candidate.Pixels.Any(pixel => pixel != 0)) { bitmap = candidate; break; }
                    }
                }
                sprites.Add(new(objectId, definition.ObjectName, definition.ImageId, Centered(bitmap)));''',
'''                int shown = selectedMappingFrame;
                SpriteBitmap bitmap = SpriteFrameRenderer.Render(frames[shown], art, palette, dplcFrame, mapping.StartPalette);
                if (!bitmap.Pixels.Any(pixel => pixel != 0) && frames.Count > 1)
                {
                    for (int attempt = 0; attempt < frames.Count; attempt++)
                    {
                        if (attempt == shown) continue;
                        SpriteBitmap candidate = SpriteFrameRenderer.Render(frames[attempt], art, palette, dplcFrame, mapping.StartPalette);
                        if (candidate.Pixels.Any(pixel => pixel != 0)) { bitmap = candidate; shown = attempt; break; }
                    }
                }
                sprites.Add(new(objectId, definition.ObjectName, definition.ImageId, Centered(bitmap)));
                if (definition.ImageId == "cs" && frames.Count > 1 && string.IsNullOrWhiteSpace(mapping.DplcPath))
                {
                    int limit = Math.Min(frames.Count, 12);
                    for (int extra = 0; extra < limit; extra++)
                    {
                        DecodedDplcFrame? extraDplc = dplcFrame;
                        SpriteBitmap extraBitmap = SpriteFrameRenderer.Render(frames[extra], art, palette, extraDplc, mapping.StartPalette);
                        if (!extraBitmap.Pixels.Any(pixel => pixel != 0)) continue;
                        sprites.Add(new(objectId, definition.ObjectName, extra.ToString(System.Globalization.CultureInfo.InvariantCulture), Centered(extraBitmap)));
                    }
                }''')

edit(main, "                _workspace.SetSubtypeFrames(BuildSubtypeFrames(project, imageIds));",
'''                var subtypeFrames = BuildSubtypeFrames(project, imageIds);
                foreach (var pair in imageIds)
                {
                    if (subtypeFrames.ContainsKey(pair.Key)) continue;
                    var byNumber = new Dictionary<byte, int>();
                    for (int frameIndex = 0; frameIndex < pair.Value.Count; frameIndex++)
                        if (byte.TryParse(pair.Value[frameIndex], System.Globalization.NumberStyles.Integer, System.Globalization.CultureInfo.InvariantCulture, out byte sub))
                            byNumber[sub] = frameIndex;
                    if (byNumber.Count > 0) subtypeFrames[pair.Key] = byNumber;
                }
                _workspace.SetSubtypeFrames(subtypeFrames);''')

edit(code, "private static bool TryFindMap(string body, string root, string codePath, out string path, out int frame, out int palette)",
     "private static bool TryFindMap(string body, string root, string codePath, out string path, out int frame, out int palette, bool preferLast = false)")
edit(code, "return PickExisting(body, root, codePath, out path);",
     "return PickExisting(body, root, codePath, out path, preferLast);")

edit(code, '''    private static bool PickExisting(string text, string root, string codePath, out string path)
    {
        path = "";
        foreach (Match quoted in Quoted.Matches(text))
        {
            string value = quoted.Groups[1].Value.Trim();
            if (!value.EndsWith(".asm", StringComparison.OrdinalIgnoreCase)) continue;
            if (value.Contains("dplc", StringComparison.OrdinalIgnoreCase)) continue;
            if (Resolve(root, codePath, value, out path)) return true;
            path = value;
        }
        return false;
    }''',
'''    private static bool PickExisting(string text, string root, string codePath, out string path, bool preferLast = false)
    {
        path = "";
        string? last = null;
        foreach (Match quoted in Quoted.Matches(text))
        {
            string value = quoted.Groups[1].Value.Trim();
            if (!value.EndsWith(".asm", StringComparison.OrdinalIgnoreCase)) continue;
            if (value.Contains("dplc", StringComparison.OrdinalIgnoreCase)) continue;
            if (!Resolve(root, codePath, value, out path)) continue;
            if (!preferLast) return true;
            last = path;
        }
        if (last is null) return false;
        path = last;
        return true;
    }''')

print("Editor visual de chunks e blocos aplicado.")


# HUD sem fundo rosa e loadanim com um Sonic só já estão no HudAssets acima.

panels = one("ObjectPanels.cs")
edit(panels,
'''using System.Globalization;
using Microsoft.Maui.Controls;
using SonLVL.Core.Formats;''',
'''using System.Globalization;
using Microsoft.Maui.Controls;
using Microsoft.Maui.Graphics;
using SonLVL.Core.Formats;''')

edit(panels,
'''    public void SetItems(IEnumerable<KeyValuePair<byte, string>> items)
    {
        _list.Children.Clear();
        _items.Clear();
        _armed = null;
        foreach (KeyValuePair<byte, string> item in items)
        {
            byte id = item.Key;
            var icon = new BoxView
            {
                WidthRequest = 36,
                HeightRequest = 36,
                CornerRadius = 6,
                HorizontalOptions = LayoutOptions.Center,
                Color = Color.FromRgb(70 + (id * 47 % 130), 65 + (id * 71 % 130), 75 + (id * 29 % 130))
            };''',
'''    public void SetItems(IEnumerable<KeyValuePair<byte, string>> items, Func<byte, IImage?>? spriteOf = null)
    {
        _list.Children.Clear();
        _items.Clear();
        _armed = null;
        foreach (KeyValuePair<byte, string> item in items)
        {
            byte id = item.Key;
            View icon;
            if (spriteOf?.Invoke(id) is IImage sprite)
            {
                icon = new GraphicsView
                {
                    WidthRequest = 42,
                    HeightRequest = 42,
                    Drawable = new ObjectSpriteIcon(sprite)
                };
            }
            else
            {
                icon = new BoxView
                {
                    WidthRequest = 36,
                    HeightRequest = 36,
                    CornerRadius = 6,
                    HorizontalOptions = LayoutOptions.Center,
                    Color = Color.FromRgb(70 + (id * 47 % 130), 65 + (id * 71 % 130), 75 + (id * 29 % 130))
                };
            }''')

edit(panels,
'''    private void Choose(byte id)''',
'''    private sealed class ObjectSpriteIcon(IImage sprite) : IDrawable
    {
        public void Draw(ICanvas canvas, RectF dirtyRect)
        {
            float size = Math.Min(dirtyRect.Width, dirtyRect.Height) - 4f;
            if (size < 4f) return;
            canvas.DrawImage(sprite, (dirtyRect.Width - size) / 2f, (dirtyRect.Height - size) / 2f, size, size);
        }
    }

    private void Choose(byte id)''')

edit(main,
'''        _objectPanel?.SetItems(_workspace.ObjectDefinitions);''',
'''        _objectPanel?.SetItems(_workspace.ObjectDefinitions, id => _workspace.GetObjectSprite(id));''')

edit(draw,
'''            DrawMarkers(canvas, workspace.Rings, left, top, right, bottom, Color.FromArgb("#42D392"), false);''',
'''            DrawRings(canvas, left, top, right, bottom);''')

edit(draw,
'''    private void DrawStartSprite(ICanvas canvas, float left, float top, float right, float bottom)''',
'''    private void DrawRings(ICanvas canvas, float left, float top, float right, float bottom)
    {
        float scale = ObjectScale;
        float size = Math.Max(8f, 16f * scale);
        foreach (LevelMarker marker in workspace.Rings)
        {
            float x = marker.X * scale;
            float y = marker.Y * scale;
            if (x < left - size || x > right + size || y < top - size || y > bottom + size) continue;
            canvas.FillColor = Color.FromArgb("#F6C945");
            canvas.FillEllipse(x - size / 2f, y - size / 2f, size, size);
            canvas.StrokeColor = Color.FromArgb("#FFF4B0");
            canvas.StrokeSize = Math.Max(1f, size * 0.08f);
            canvas.DrawEllipse(x - size / 2f, y - size / 2f, size, size);
            float inner = size * 0.42f;
            canvas.FillColor = Color.FromArgb("#171B22");
            canvas.FillEllipse(x - inner / 2f, y - inner / 2f, inner, inner);
        }
    }

    private void DrawStartSprite(ICanvas canvas, float left, float top, float right, float bottom)''')

edit(main,
'''        if (_workspace.Layout is null || _workspace.Mode is not (EditorMode.Foreground or EditorMode.Background)) return;
        int x = (int)Math.Floor((screenX - _workspace.PanX) / _workspace.Zoom / 24d);
        int y = (int)Math.Floor((screenY - _workspace.PanY) / _workspace.Zoom / 24d);''',
'''        if (_workspace.Layout is null || _workspace.Mode is not (EditorMode.Level or EditorMode.Objects or EditorMode.Foreground or EditorMode.Background)) return;
        bool background = _workspace.Mode == EditorMode.Background;
        int x = (int)Math.Floor((screenX - _workspace.PanX) / _workspace.Zoom / 24d);
        int y = (int)Math.Floor((screenY - _workspace.PanY) / _workspace.Zoom / 24d);''')

edit(main,
'''                _workspace.UpdateLayoutCell(_workspace.Mode == EditorMode.Background, cx, cy, paintValue);''',
'''                _workspace.UpdateLayoutCell(background, cx, cy, paintValue);''')

edit(main,
'''        else _workspace.UpdateLayoutCell(_workspace.Mode == EditorMode.Background, x, y, paintValue);''',
'''        else _workspace.UpdateLayoutCell(background, x, y, paintValue);''')

edit(main,
'''    private async Task ChooseLayoutBrush()
    {
        if (_workspace.Layout is null) { await DisplayAlert("Pincel de layout", "Carregue uma fase com layout compatível primeiro.", "OK"); return; }
        string? value = await DisplayPromptAsync("Pincel de layout", "Índice do chunk (0–255):", initialValue: _workspace.LayoutBrush.ToString(), maxLength: 3, keyboard: Keyboard.Numeric);
        if (value is null) return;
        ushort maxBrush = _workspace.LayoutFormat == LayoutGameFormat.Sonic1Separate ? (ushort)127 : (ushort)255;
        if (!ushort.TryParse(value, out ushort brush) || brush > maxBrush)
        { await DisplayAlert("Pincel inválido", $"O índice deve ficar entre 0 e {maxBrush} neste formato.", "OK"); return; }
        _workspace.SetLayoutBrush(brush);
        _layoutFillMode = false;
        _modeLabel.Text = $"Pincel: chunk {brush:X2} • toque/arraste para pintar";
        RefreshLayoutPalette();
    }''',
'''    private Task ChooseLayoutBrush()
    {
        if (_workspace.Layout is null)
        {
            _modeLabel.Text = "Abra uma fase para pintar chunks no mapa.";
            return Task.CompletedTask;
        }
        _workspace.SetLayoutEraseMode(false);
        _layoutFillMode = false;
        if (_workspace.Mode is not (EditorMode.Level or EditorMode.Objects or EditorMode.Foreground or EditorMode.Background))
            _workspace.SetMode(EditorMode.Level);
        _modeLabel.Text = $"Pincel: chunk {_workspace.LayoutBrush:X2} • toque/arraste no mapa para pintar";
        RefreshLayoutPalette();
        return Task.CompletedTask;
    }''')

edit(main,
'''            _workspace.SetObjectSaveTarget(!s1Objects && objectAssets.Length == 1 ? writableObjectAsset?.Path : null, byteOrder, objectCompression, s1Objects ? "S1" : s2Objects ? "S2" : "S3K");
            if (s1Objects) status.Add("Objetos do Sonic 1: somente visualização; ainda não são salvos nem exportados.");''',
'''            _workspace.SetObjectSaveTarget(objectAssets.Length == 1 ? writableObjectAsset?.Path : null, byteOrder, objectCompression, s1Objects ? "S1" : s2Objects ? "S2" : "S3K");
            if (s1Objects) status.Add("Objetos do Sonic 1: salvos no arquivo original da decompilação.");''')

edit(main,
'''                await WriteWithBackup(_workspace.ObjectLayoutSavePath, (_workspace.ObjectLayoutFormat=="S2" ? ObjectLayoutCodec.WriteSonic2(_workspace.Objects,true,_workspace.ObjectLayoutByteOrder) :
                 ObjectLayoutCodec.WriteSonic3K(_workspace.Objects,true,_workspace.ObjectLayoutByteOrder)));''',
'''                byte[] objectBytes = _workspace.ObjectLayoutFormat == "S1"
                    ? ObjectLayoutCodec.WriteSonic1(_workspace.Objects, true, _workspace.ObjectLayoutByteOrder)
                    : _workspace.ObjectLayoutFormat == "S2"
                        ? ObjectLayoutCodec.WriteSonic2(_workspace.Objects, true, _workspace.ObjectLayoutByteOrder)
                        : ObjectLayoutCodec.WriteSonic3K(_workspace.Objects, true, _workspace.ObjectLayoutByteOrder);
                await WriteWithBackup(_workspace.ObjectLayoutSavePath, objectBytes);''')

edit(main,
'''            await DisplayAlert("Salvo", "Os dados compatíveis de layout, objetos, blocos, chunks e/ou colisões foram gravados no projeto extraído. Backups .bak preservados.", "OK");''',
'''            await DisplayAlert("Salvo", "Os dados foram gravados nos arquivos originais da decompilação. Um .bak de cada arquivo foi preservado. Nada foi apagado.", "OK");''')

edit(main,
'''        var exportButton = MakeButton("Exportar", ExportLayout);''',
'''        var exportButton = MakeButton("Exportar", ExportLayout);
        var buildButton = MakeButton("Compilar ROM", BuildRom);''')

edit(main,
'''        modes.Add(artButton);''',
'''        modes.Add(buildButton);
        modes.Add(artButton);''')

edit(main,
'''    private static async Task WriteWithBackup(string target, byte[] bytes)''',
'''    private async Task BuildRom()
    {
        if (_loadedProject is null)
        {
            await DisplayAlert("Compilar ROM", "Abra a decompilação primeiro.", "OK");
            return;
        }
        try
        {
            await SaveProjectChanges();
            string projectDir = Path.GetDirectoryName(_loadedProject.ConfigPath) ?? "";
            if (string.IsNullOrWhiteSpace(projectDir) || !Directory.Exists(projectDir))
                throw new InvalidOperationException("Pasta da decompilação não encontrada.");
            string buildDir = Path.Combine(projectDir, "Build");
            Directory.CreateDirectory(buildDir);
            string note = Path.Combine(buildDir, "LEIA.txt");
            await File.WriteAllTextAsync(note,
                "Build criada sem apagar a decompilação.\\n" +
                "Os arquivos originais continuam na pasta do projeto.\\n" +
                "As alterações de fase foram salvas nos arquivos originais, com .bak.\\n" +
                "Para gerar a ROM, rode o build da decompilação no PC a partir desta pasta ou da pasta original.\\n");
            await DisplayAlert("Compilar ROM",
                "A decompilação foi preservada. A pasta Build foi criada ao lado do projeto e nenhum arquivo original foi apagado. As alterações de fase já estão nos arquivos originais.",
                "OK");
        }
        catch (Exception ex)
        {
            await DisplayAlert("Compilar ROM", ex.Message, "OK");
        }
    }

    private static async Task WriteWithBackup(string target, byte[] bytes)''')

print("HUD, anéis, barra de objetos, pintura e build aplicados.")

# Sprites: o Mega Drive (e o SonLVL de PC) guarda os tiles de cada peça em colunas.
# O port lia em linhas, então monitor 4x4 e Crabmeat 3x2 saíam embaralhados.
# Peças são compostas de trás para frente, como MapFrameToBmp, para o ícone
# ficar por cima da cápsula. Sem DPLC, tile acima do fim da arte é endereço de VRAM.
frame_renderer = one("SpriteFrameRenderer.cs")
edit(frame_renderer, '''        var tileRemap = BuildDplcMap(dplc);
        int availableTiles = artData.Length / GenesisArtCodec.BytesPerTile;

        foreach (var piece in frame.Pieces)
        {
            for (int ty = 0; ty < piece.HeightTiles; ty++)
            for (int tx = 0; tx < piece.WidthTiles; tx++)
            {
                int sourceTileOffset = ty * piece.WidthTiles + tx;
                int destinationTile = piece.Tile + sourceTileOffset;''',
'''        var tileRemap = BuildDplcMap(dplc);
        int availableTiles = artData.Length / GenesisArtCodec.BytesPerTile;
        int rebase = 0;
        if (tileRemap is null && availableTiles > 0 && frame.Pieces.Count > 0)
        {
            int lowest = frame.Pieces.Min(p => (int)p.Tile);
            if (lowest >= availableTiles) rebase = lowest;
        }

        for (int pieceIndex = frame.Pieces.Count - 1; pieceIndex >= 0; pieceIndex--)
        {
            var piece = frame.Pieces[pieceIndex];
            for (int tx = 0; tx < piece.WidthTiles; tx++)
            for (int ty = 0; ty < piece.HeightTiles; ty++)
            {
                int sourceTileOffset = tx * piece.HeightTiles + ty;
                int destinationTile = piece.Tile + sourceTileOffset - rebase;''')

# Cada quadro de mapping usa o DPLC do mesmo índice. Um DPLC só no quadro 0
# troca os tiles dos quadros seguintes.
edit(renderer, '''                DecodedDplcFrame? dplcFrame = null;
                if (!string.IsNullOrWhiteSpace(mapping.DplcPath))
                {
                    try
                    {
                        SpriteEngineFormat dplcFormat = ParseFormat(mapping.DplcVersion);
                        byte[] dplcBytes = mapping.Type.Equals("ASM", StringComparison.OrdinalIgnoreCase)
                            ? await LoadAsmBinaryAsync(mapping.DplcPath, mapping.DplcLabel, dplcFormat, cancellationToken)
                            : await File.ReadAllBytesAsync(mapping.DplcPath, cancellationToken);
                        var dplcFrames = SpriteFrameDecoder.DecodeDplc(dplcBytes, dplcFormat);
                        int selectedDplcFrame = !string.IsNullOrWhiteSpace(mapping.DplcLabel) && mapping.Type.Equals("ASM", StringComparison.OrdinalIgnoreCase) ? 0 : mapping.Frame;
                        if (dplcFrames.Count == 0) { /* no DPLC frames; continue without */ }
                        else
                        {
                            if ((uint)selectedDplcFrame >= (uint)dplcFrames.Count) selectedDplcFrame = 0;
                            dplcFrame = dplcFrames[selectedDplcFrame];
                        }
                    }
                    catch (Exception dplcEx) when (dplcEx is not OperationCanceledException)
                    {
                        dplcFrame = null;
                    }
                }
                int shown = selectedMappingFrame;
                SpriteBitmap bitmap = SpriteFrameRenderer.Render(frames[shown], art, palette, dplcFrame, mapping.StartPalette);
                if (!bitmap.Pixels.Any(pixel => pixel != 0) && frames.Count > 1)
                {
                    for (int attempt = 0; attempt < frames.Count; attempt++)
                    {
                        if (attempt == shown) continue;
                        SpriteBitmap candidate = SpriteFrameRenderer.Render(frames[attempt], art, palette, dplcFrame, mapping.StartPalette);
                        if (candidate.Pixels.Any(pixel => pixel != 0)) { bitmap = candidate; shown = attempt; break; }
                    }
                }
                sprites.Add(new(objectId, definition.ObjectName, definition.ImageId, Centered(bitmap)));
                if (definition.ImageId == "cs" && frames.Count > 1 && string.IsNullOrWhiteSpace(mapping.DplcPath))
                {
                    int limit = Math.Min(frames.Count, 12);
                    for (int extra = 0; extra < limit; extra++)
                    {
                        DecodedDplcFrame? extraDplc = dplcFrame;
                        SpriteBitmap extraBitmap = SpriteFrameRenderer.Render(frames[extra], art, palette, extraDplc, mapping.StartPalette);
                        if (!extraBitmap.Pixels.Any(pixel => pixel != 0)) continue;
                        sprites.Add(new(objectId, definition.ObjectName, extra.ToString(System.Globalization.CultureInfo.InvariantCulture), Centered(extraBitmap)));
                    }
                }''',
'''                IReadOnlyList<DecodedDplcFrame> dplcFrames = Array.Empty<DecodedDplcFrame>();
                if (!string.IsNullOrWhiteSpace(mapping.DplcPath))
                {
                    try
                    {
                        SpriteEngineFormat dplcFormat = ParseFormat(mapping.DplcVersion);
                        byte[] dplcBytes = mapping.Type.Equals("ASM", StringComparison.OrdinalIgnoreCase)
                            ? await LoadAsmBinaryAsync(mapping.DplcPath, mapping.DplcLabel, dplcFormat, cancellationToken)
                            : await File.ReadAllBytesAsync(mapping.DplcPath, cancellationToken);
                        dplcFrames = SpriteFrameDecoder.DecodeDplc(dplcBytes, dplcFormat);
                    }
                    catch (Exception dplcEx) when (dplcEx is not OperationCanceledException)
                    {
                        dplcFrames = Array.Empty<DecodedDplcFrame>();
                    }
                }
                bool dplcLocked = !string.IsNullOrWhiteSpace(mapping.DplcLabel) && mapping.Type.Equals("ASM", StringComparison.OrdinalIgnoreCase);
                DecodedDplcFrame? DplcFor(int index)
                {
                    if (dplcFrames.Count == 0) return null;
                    int picked = dplcLocked ? 0 : index;
                    if ((uint)picked >= (uint)dplcFrames.Count) picked = 0;
                    return dplcFrames[picked];
                }
                int shown = selectedMappingFrame;
                SpriteBitmap bitmap = SpriteFrameRenderer.Render(frames[shown], art, palette, DplcFor(shown), mapping.StartPalette);
                if (!bitmap.Pixels.Any(pixel => pixel != 0) && frames.Count > 1)
                {
                    for (int attempt = 0; attempt < frames.Count; attempt++)
                    {
                        if (attempt == shown) continue;
                        SpriteBitmap candidate = SpriteFrameRenderer.Render(frames[attempt], art, palette, DplcFor(attempt), mapping.StartPalette);
                        if (candidate.Pixels.Any(pixel => pixel != 0)) { bitmap = candidate; shown = attempt; break; }
                    }
                }
                sprites.Add(new(objectId, definition.ObjectName, definition.ImageId, Centered(bitmap)));
                if (definition.ImageId == "cs" && frames.Count > 1 && string.IsNullOrWhiteSpace(mapping.DplcPath))
                {
                    int limit = Math.Min(frames.Count, 12);
                    for (int extra = 0; extra < limit; extra++)
                    {
                        SpriteBitmap extraBitmap = SpriteFrameRenderer.Render(frames[extra], art, palette, DplcFor(extra), mapping.StartPalette);
                        if (!extraBitmap.Pixels.Any(pixel => pixel != 0)) continue;
                        sprites.Add(new(objectId, definition.ObjectName, extra.ToString(System.Globalization.CultureInfo.InvariantCulture), Centered(extraBitmap)));
                    }
                }''')

# C# não é executado. Monitor (e outros) empilham vários arquivos com AddFile(arte, endereço).
# Sem isso sobra um arquivo só e o mapping puxa tiles do lugar errado, ou o objeto vira ponto vermelho.
edit(code, '''                bool levelArt = artPath.Equals("LevelArt", StringComparison.OrdinalIgnoreCase);
                var source = new SpriteArtSource(artPath, compression, artOffset, levelArt || File.Exists(artPath));
                string? dplc = FindDplc(body, root, codeFile);
                var mapping = new SpriteMappingSource(mapPath, "ASM", dplc, null, null, frame, palette,
                    project.GameVersion, project.GameVersion, File.Exists(mapPath), dplc is null || File.Exists(dplc));
                result.Add(new(definition.Id, definition.Name, "cs", new[] { source }, mapping,
                    source.Exists && mapping.Exists ? null : "arte ou mapa citado no C# não foi encontrado."));''',
'''                bool levelArt = artPath.Equals("LevelArt", StringComparison.OrdinalIgnoreCase);
                var source = new SpriteArtSource(artPath, compression, artOffset, levelArt || File.Exists(artPath));
                var stacked = CollectArt(body, root, codeFile);
                if (stacked.Count == 0) stacked = CollectArt(code, root, codeFile);
                bool useStacked = stacked.Exists(s => s.Offset != -1);
                var chosen = useStacked ? stacked.Where(s => s.Exists).ToList() : new List<SpriteArtSource> { source };
                if (chosen.Count == 0) chosen = useStacked ? stacked : new List<SpriteArtSource> { source };
                string? dplc = FindDplc(body, root, codeFile);
                var mapping = new SpriteMappingSource(mapPath, "ASM", dplc, null, null, frame, palette,
                    project.GameVersion, project.GameVersion, File.Exists(mapPath), dplc is null || File.Exists(dplc));
                result.Add(new(definition.Id, definition.Name, "cs", chosen, mapping,
                    chosen.Count > 0 && chosen.TrueForAll(s => s.Exists) && mapping.Exists ? null : "arte ou mapa citado no C# não foi encontrado."));''')

edit(code, "    private static string ClassBody(string code, string? type)",
'''    private static List<SpriteArtSource> CollectArt(string body, string root, string codePath)
    {
        var list = new List<SpriteArtSource>();
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (Match call in Regex.Matches(body,
            @"(?:ReadFile|OpenArtFile|LoadArtFile)\\(\\s*@?""([^""]+)""\\s*,\\s*(?:CompressionType\\.(\\w+)|(-?(?:0x[0-9A-Fa-f]+|\\d+)))\\s*\\)(?:\\s*\\))*(?:\\s*,\\s*(-?(?:0x[0-9A-Fa-f]+|\\d+)))?",
            RegexOptions.IgnoreCase))
        {
            string name = call.Groups[1].Value;
            int offset = call.Groups[4].Success ? ParseArtOffset(call.Groups[4].Value) : -1;
            bool level = name.Equals("LevelArt", StringComparison.OrdinalIgnoreCase);
            string path = level ? "LevelArt" : "";
            if (!level && !Resolve(root, codePath, name, out path)) continue;
            string compression = call.Groups[2].Success && call.Groups[2].Value.Length > 0
                ? call.Groups[2].Value
                : level ? "Uncompressed" : CompressionOf(path);
            if (compression.Length == 0) compression = "Nemesis";
            if (!seen.Add(path + "|" + offset.ToString(System.Globalization.CultureInfo.InvariantCulture))) continue;
            list.Add(new SpriteArtSource(path, compression, offset, level || File.Exists(path)));
        }
        return list;
    }

    private static int ParseArtOffset(string text)
    {
        text = text.Trim();
        bool neg = text.StartsWith('-');
        if (neg) text = text[1..];
        int value = text.StartsWith("0x", StringComparison.OrdinalIgnoreCase)
            ? int.Parse(text[2..], System.Globalization.NumberStyles.HexNumber, System.Globalization.CultureInfo.InvariantCulture)
            : int.Parse(text, System.Globalization.CultureInfo.InvariantCulture);
        return neg ? -value : value;
    }

    private static string ClassBody(string code, string? type)''')

print("Sprites: colunas do Mega Drive, DPLC por quadro e arte empilhada no endereço da VRAM.")

