from pathlib import Path
root = Path("source/SonLVL-Android-Port")
if not root.exists(): raise SystemExit("Pasta extraida do SonLVL nao encontrada")
mobile = root / "SonLVL.Mobile/Editor"
(mobile / "ObjectSpriteLoader.cs").write_text(Path("patches/ObjectSpriteLoader.cs").read_text(encoding="utf-8"), encoding="utf-8")

# Add an in-memory sprite cache to the workspace.
p = mobile / "EditorWorkspace.cs"
s = p.read_text(encoding="utf-8")
anchor = "    private readonly List<LevelObject> _objects = new();"
add = """    private readonly Dictionary<(byte Id, byte SubType), ObjectSprite> _objectSprites = new();
    private ObjectSprite? _playerSprite;
    private ObjectSprite? _ringSprite;
    internal ObjectSprite? PlayerSprite => _playerSprite;
    internal ObjectSprite? RingSprite => _ringSprite;
    internal void SetPlayerSprite(ObjectSprite? sprite) => _playerSprite = sprite;
    internal void SetRingSprite(ObjectSprite? sprite) => _ringSprite = sprite;
    internal bool TryGetObjectSprite(byte id, byte subtype, out ObjectSprite sprite) =>
        _objectSprites.TryGetValue((id, subtype), out sprite!);
    internal void SetObjectSprites(IReadOnlyDictionary<(byte Id, byte SubType), ObjectSprite> sprites)
    {
        _objectSprites.Clear();
        foreach (var pair in sprites) _objectSprites[pair.Key] = pair.Value;
    }
"""
if "TryGetObjectSprite" not in s:
    if anchor not in s: raise SystemExit("EditorWorkspace insertion point not found")
    s = s.replace(anchor, add + anchor, 1)
s = s.replace("_objects.Clear();\n        _objectNames.Clear();", "_objects.Clear();\n        _objectSprites.Clear();\n        _playerSprite = null;\n        _ringSprite = null;\n        _objectNames.Clear();", 1)
p.write_text(s, encoding="utf-8")

# Render the real indexed sprite; retain the marker for unsupported definitions.
p = mobile / "PixelCanvasDrawable.cs"
s = p.read_text(encoding="utf-8")
ring_marker = "            DrawMarkers(canvas, workspace.Rings, left, top, right, bottom, Color.FromArgb(\"#42D392\"), false);"
if ring_marker in s:
    s = s.replace(ring_marker, "            DrawRingSprites(canvas, workspace.Rings, left, top, right, bottom);", 1)
old = """            bool selected = i == workspace.SelectedObjectIndex;
            canvas.FillColor = selected ? Color.FromArgb("#FFE08A") : Color.FromArgb("#FF6B6B");
            canvas.FillCircle(x, y, selected ? 5.5f : 4f);
            canvas.StrokeColor = Color.FromArgb("#171B22");
            canvas.StrokeSize = 1.2f;
            canvas.DrawCircle(x, y, selected ? 5.5f : 4f);
"""
new = """            bool selected = i == workspace.SelectedObjectIndex;
            if (workspace.TryGetObjectSprite(item.Id, item.SubType, out ObjectSprite sprite))
            {
                int sw = sprite.Pixels.GetLength(0), sh = sprite.Pixels.GetLength(1);
                Color[] colors = GetPaletteColors(sprite.Palette);
                // Sprite pixels are native Genesis pixels; world-coordinate scaling applies only to the object anchor.
                float ox = x + sprite.OriginX * ObjectScale, oy = y + sprite.OriginY * ObjectScale;
                for (int sy = 0; sy < sh; sy++)
                {
                    int sx = 0;
                    while (sx < sw)
                    {
                        int index = sprite.Pixels[sx, sy];
                        if (index == 0) { sx++; continue; }
                        int run = sx + 1;
                        while (run < sw && sprite.Pixels[run, sy] == index) run++;
                        canvas.FillColor = colors[index % colors.Length];
                        canvas.FillRectangle(ox + sx * ObjectScale, oy + sy * ObjectScale, (run - sx) * ObjectScale + 0.02f, ObjectScale + 0.02f);
                        sx = run;
                    }
                }
                if (selected) { canvas.StrokeColor = Color.FromArgb("#FFE08A"); canvas.StrokeSize = Math.Max(0.7f, 1.2f / (float)workspace.Zoom); canvas.DrawRectangle(ox, oy, sw * ObjectScale, sh * ObjectScale); }
            }
            else
            {
                canvas.FillColor = selected ? Color.FromArgb("#FFE08A") : Color.FromArgb("#FF6B6B");
                canvas.FillCircle(x, y, selected ? 5.5f : 4f);
                canvas.StrokeColor = Color.FromArgb("#171B22");
                canvas.StrokeSize = 1.2f;
                canvas.DrawCircle(x, y, selected ? 5.5f : 4f);
            }
"""
if "TryGetObjectSprite(item.Id" not in s:
    if old not in s: raise SystemExit("DrawObjects anchor not found")
    s = s.replace(old, new, 1)
start_marker = '            DrawMarkers(canvas, workspace.StartPositions, left, top, right, bottom, Color.FromArgb("#62B7FF"), true);'
if start_marker in s and "DrawPlayerSprite(canvas" not in s:
    s = s.replace(start_marker, start_marker + "\n            DrawPlayerSprite(canvas, workspace.StartPositions, left, top, right, bottom);", 1)
player_method = """    private void DrawPlayerSprite(ICanvas canvas, IReadOnlyList<LevelMarker> starts,
        float left, float top, float right, float bottom)
    {
        if (workspace.PlayerSprite is not { } sprite || starts.Count == 0) return;
        Color[] colors = GetPaletteColors(sprite.Palette);
        int width = sprite.Pixels.GetLength(0), height = sprite.Pixels.GetLength(1);
        foreach (LevelMarker marker in starts)
        {
            float x = marker.X * ObjectScale + sprite.OriginX * ObjectScale;
            float y = marker.Y * ObjectScale + sprite.OriginY * ObjectScale;
            if (x + width * ObjectScale < left || x > right || y + height * ObjectScale < top || y > bottom) continue;
            for (int py = 0; py < height; py++)
            {
                int px = 0;
                while (px < width)
                {
                    int color = sprite.Pixels[px, py];
                    if (color == 0) { px++; continue; }
                    int run = px + 1;
                    while (run < width && sprite.Pixels[run, py] == color) run++;
                    canvas.FillColor = colors[color % colors.Length];
                    canvas.FillRectangle(x + px * ObjectScale, y + py * ObjectScale, (run - px) * ObjectScale + 0.02f, ObjectScale + 0.02f);
                    px = run;
                }
            }
        }
    }

"""
ring_method = """    private void DrawRingSprites(ICanvas canvas, IReadOnlyList<LevelMarker> markers,
        float left, float top, float right, float bottom)
    {
        if (workspace.RingSprite is not { } sprite)
        {
            DrawMarkers(canvas, markers, left, top, right, bottom, Color.FromArgb("#42D392"), false);
            return;
        }
        Color[] colors = GetPaletteColors(sprite.Palette);
        int width = sprite.Pixels.GetLength(0), height = sprite.Pixels.GetLength(1);
        foreach (LevelMarker marker in markers)
        {
            float x = marker.X * ObjectScale + sprite.OriginX * ObjectScale, y = marker.Y * ObjectScale + sprite.OriginY * ObjectScale;
            if (x + width * ObjectScale < left || x > right || y + height * ObjectScale < top || y > bottom) continue;
            for (int py = 0; py < height; py++)
            {
                int px = 0;
                while (px < width)
                {
                    int color = sprite.Pixels[px, py];
                    if (color == 0) { px++; continue; }
                    int run = px + 1;
                    while (run < width && sprite.Pixels[run, py] == color) run++;
                    canvas.FillColor = colors[color % colors.Length];
                    canvas.FillRectangle(x + px * ObjectScale, y + py * ObjectScale, (run - px) * ObjectScale + 0.02f, ObjectScale + 0.02f);
                    px = run;
                }
            }
        }
    }

"""
draw_anchor = "    private void DrawObjects(ICanvas canvas, float left, float top, float right, float bottom)"
if draw_anchor in s and "private void DrawRingSprites(" not in s:
    s = s.replace(draw_anchor, ring_method + draw_anchor, 1)
p.write_text(s, encoding="utf-8")

# Classic S1/S2 object placement records are six bytes (X, Y, ID, subtype).
p = root / "SonLVL.Core/Formats/ObjectLayoutCodec.cs"
s = p.read_text(encoding="utf-8")
anchor = "    public static IReadOnlyList<LevelObject> ReadSonic3K(byte[] data, ByteOrder byteOrder = ByteOrder.BigEndian)"
method = """    public static IReadOnlyList<LevelObject> ReadClassic(byte[] data, ByteOrder byteOrder = ByteOrder.BigEndian)
    {
        ArgumentNullException.ThrowIfNull(data);
        if (data.Length == 0) return Array.Empty<LevelObject>();
        if (data.Length % 6 != 0) throw new InvalidDataException("Arquivo de objetos clássico inválido: esperado múltiplo de 6 bytes.");
        var result = new List<LevelObject>();
        for (int offset = 0; offset < data.Length; offset += 6)
        {
            ushort x = ReadU16(data, offset, byteOrder), y = ReadU16(data, offset + 2, byteOrder);
            if (x == 0xFFFF || (x == 0 && y == 0xFFFF)) break;
            result.Add(new LevelObject(x, y & 0x0FFF, data[offset + 4], data[offset + 5],
                (y & 0x2000) != 0, (y & 0x4000) != 0, (y & 0x8000) != 0));
            if (result.Count > 100000) throw new InvalidDataException("O arquivo contém objetos demais para carregar com segurança.");
        }
        return result;
    }

"""
if "ReadClassic(byte[] data" not in s:
    if anchor not in s: raise SystemExit("ObjectLayoutCodec insertion point not found")
    s = s.replace(anchor, method + anchor, 1)
p.write_text(s, encoding="utf-8")
if "WriteClassic(IReadOnlyList<LevelObject>" not in s:
    pos = s.index("    public static byte[] WriteSonic3K(")
    writer = """    public static byte[] WriteClassic(IReadOnlyList<LevelObject> objects, bool terminator = true, ByteOrder byteOrder = ByteOrder.BigEndian)
    {
        var data = new byte[(objects.Count + (terminator ? 1 : 0)) * 6];
        int offset = 0;
        foreach (var item in objects)
        {
            WriteU16(data, offset, (ushort)Math.Clamp(item.X, 0, 0xFFFF), byteOrder);
            ushort flags = (ushort)(Math.Clamp(item.Y, 0, 0x0FFF) |
                (item.LongDistance ? 0x1000 : 0) | (item.XFlip ? 0x2000 : 0) |
                (item.YFlip ? 0x4000 : 0) | (item.RememberState ? 0x8000 : 0));
            WriteU16(data, offset + 2, flags, byteOrder);
            data[offset + 4] = item.Id; data[offset + 5] = item.SubType; offset += 6;
        }
        if (terminator) WriteU16(data, offset, 0xFFFF, byteOrder);
        return data;
    }

"""
    s = s[:pos] + writer + s[pos:]

# Enable classic object formats and load sprites after the level art/palette is ready.
p = next(x for x in root.rglob("MainPage.cs") if x.parent.name == "SonLVL.Mobile")
s = p.read_text(encoding="utf-8")
old = """        bool s2Objects = objectFormat.Equals("S2", StringComparison.OrdinalIgnoreCase) || objectFormat.Equals("S2NA", StringComparison.OrdinalIgnoreCase);
        if (s2Objects || objectFormat.Equals("S3K", StringComparison.OrdinalIgnoreCase)
            || objectFormat.Equals("SKC", StringComparison.OrdinalIgnoreCase))
        {
"""
new = """        bool s1Objects = objectFormat.Equals("S1", StringComparison.OrdinalIgnoreCase);
        bool s2Objects = objectFormat.Equals("S2", StringComparison.OrdinalIgnoreCase) || objectFormat.Equals("S2NA", StringComparison.OrdinalIgnoreCase);
        bool classicObjects = s1Objects || s2Objects;
        if (classicObjects || objectFormat.Equals("S3K", StringComparison.OrdinalIgnoreCase)
            || objectFormat.Equals("SKC", StringComparison.OrdinalIgnoreCase))
        {
"""
if "bool s1Objects = objectFormat" not in s:
    if old not in s: raise SystemExit("S2Regions object-format anchor not found")
    s = s.replace(old, new, 1)
s = s.replace("(s2Objects ? ObjectLayoutCodec.ReadSonic2(objectBytes, byteOrder) : ObjectLayoutCodec.ReadSonic3K(objectBytes, byteOrder))",
              "(s1Objects || s2Objects ? ObjectLayoutCodec.ReadClassic(objectBytes, byteOrder) : ObjectLayoutCodec.ReadSonic3K(objectBytes, byteOrder))", 1)
s = s.replace('s2Objects ? "S2" : "S3K"', 's1Objects ? "S1" : s2Objects ? "S2" : "S3K"', 1)
anchor = "        // S3K/SKC scene pipeline: compressed block definitions -> chunk definitions ->"
load = """        try
        {
            var ringSprite = await Task.Run(async () => await ObjectSpriteLoader.LoadRingAsync(
                project.ConfigPath, project.GameVersion, loadedGraphics?.Palette ?? _workspace.ArtPalette));
            _workspace.SetRingSprite(ringSprite);
            status.Add(ringSprite is null ? "Sprite de anel não localizado na decompilação." : "Sprite e paleta dos anéis carregados da decompilação.");
        }
        catch (Exception ex) { status.Add("Falha ao carregar sprite dos anéis: " + ex.Message); }
        if (_workspace.Objects.Count > 0)
        {
            try
            {
                var spriteDiagnostics = new List<string>();
                var sprites = await Task.Run(async () => await ObjectSpriteLoader.LoadAsync(
                    project.ConfigPath, _workspace.Objects, project.GameVersion,
                    loadedGraphics?.Palette ?? _workspace.ArtPalette, diagnostics: spriteDiagnostics));
                _workspace.SetObjectSprites(sprites);
                status.Add($"Sprites de objetos carregados: {sprites.Count} combinações ID/SubType.");
                foreach (string diagnostic in spriteDiagnostics.Take(8))
                    status.Add("Sprite não carregado: " + diagnostic);
                if (spriteDiagnostics.Count > 8)
                    status.Add($"Mais {spriteDiagnostics.Count - 8} diagnósticos de sprites não exibidos.");
            }
            catch (Exception ex) { status.Add("Falha ao carregar sprites dos objetos: " + ex.Message); }
        }
        if (_workspace.StartPositions.Count > 0)
        {
            try
            {
                var playerSprite = await Task.Run(async () => await ObjectSpriteLoader.LoadPlayerAsync(
                    project.ConfigPath, project.GameVersion, loadedGraphics?.Palette ?? _workspace.ArtPalette));
                _workspace.SetPlayerSprite(playerSprite);
                if (playerSprite is not null) status.Add("Sprite do Sonic carregado diretamente da decompilação.");
            }
            catch (Exception ex) { status.Add("Sprite do Sonic não carregado: " + ex.Message); }
        }

"""
if "ObjectSpriteLoader.LoadAsync(" not in s:
    if anchor not in s: raise SystemExit("MainPage sprite-load insertion point not found")
    s = s.replace(anchor, load + anchor, 1)
# Use the matching classic writer when saving object edits.
s = s.replace(
    'ObjectLayoutCodec.WriteSonic3K(_workspace.Objects, terminator: true, byteOrder: _workspace.ObjectLayoutByteOrder)',
    '(_workspace.ObjectLayoutFormat=="S1" ? ObjectLayoutCodec.WriteClassic(_workspace.Objects,true,_workspace.ObjectLayoutByteOrder) : _workspace.ObjectLayoutFormat=="S2" ? ObjectLayoutCodec.WriteSonic2(_workspace.Objects,true,_workspace.ObjectLayoutByteOrder) : ObjectLayoutCodec.WriteSonic3K(_workspace.Objects,true,_workspace.ObjectLayoutByteOrder))', 1)
p.write_text(s, encoding="utf-8")
print("Object sprite rendering and classic S1/S2 object layouts applied.")
