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

