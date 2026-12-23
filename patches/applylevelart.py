"""Desenha a arte da fase, ajusta o Sonic 1 (256 px) e posiciona os sprites pela origem."""
from pathlib import Path

def one(name):
    found = list(Path("source").rglob(name))
    if len(found) != 1:
        raise SystemExit(f"Esperava um {name}; encontrei {len(found)}")
    return found[0]

def edit(path, old, new, count=1):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != count:
        raise SystemExit(f"{path.name}: trecho encontrado {text.count(old)} vezes: {old[:70]!r}")
    path.write_text(text.replace(old, new), encoding="utf-8")

def edit_optional(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) == 1:
        path.write_text(text.replace(old, new), encoding="utf-8")
        return True
    print(f"  (opcional) {path.name}: trecho '{old[:50]}' encontrado {text.count(old)} vezes — pulado")
    return False

def _removed(path, old, new, count=1):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != count:
        raise SystemExit(f"{path.name}: trecho encontrado {text.count(old)} vezes: {old[:70]!r}")
    path.write_text(text.replace(old, new), encoding="utf-8")

draw = one("PixelCanvasDrawable.cs")
cache = one("ChunkBitmapCache.cs")
work = one("EditorWorkspace.cs")
main = one("MainPage.cs")
renderer = one("SpriteProjectRenderer.cs")
xml = one("SpriteXmlDefinitionReader.cs")
reader = one("SonLvlProjectReader.cs")

# 1. A função de desenho por regiões existia, mas nunca era chamada.
edit(draw, "        else if (workspace.Mode == EditorMode.Foreground && workspace.ScenePixels is { } foregroundScene)\n",
'''        else if (workspace.RegionCache is { } regions && workspace.Layout is { } regionLayout &&
            workspace.Mode is (EditorMode.Level or EditorMode.Objects or EditorMode.Foreground or EditorMode.Background))
        {
            bool back = workspace.Mode == EditorMode.Background;
            if (workspace.Mode == EditorMode.Level)
                DrawRegionPlane(canvas, regions, regionLayout.Background, workspace.ArtPalette, left, top, right, bottom, zoom, false);
            DrawRegionPlane(canvas, regions, back ? regionLayout.Background : regionLayout.Foreground, workspace.ArtPalette,
                left, top, right, bottom, zoom, workspace.Mode == EditorMode.Level);
            if (workspace.Mode is EditorMode.Foreground or EditorMode.Background)
                DrawLayoutGrid(canvas, regionLayout, back, left, top, right, bottom, zoom);
        }
        else if (workspace.Mode == EditorMode.Foreground && workspace.ScenePixels is { } foregroundScene)
''')
# A cor 0 é transparente nas quatro linhas da paleta, não só na primeira.
edit(cache, "if (transparentZero && index == 0) continue;", "if (transparentZero && (index & 0x0F) == 0) continue;")

# 2. Sonic 1: chunks de 256 px.
edit(work, "    public LevelSceneRegionCache? RegionCache { get; private set; }\n",
     "    public LevelSceneRegionCache? RegionCache { get; private set; }\n    public int ChunkPixels { get; set; } = 128;\n")
edit(work, 'ObjectLayoutFormat = "S3K"; RegionCache?.Clear();', 'ObjectLayoutFormat = "S3K"; ChunkPixels = 128; RegionCache?.Clear();')
edit_optional(draw, "private const float ObjectScale = LayoutCell / 128f;", "private float ObjectScale => workspace.ChunkPixels > 0 ? LayoutCell / workspace.ChunkPixels : LayoutCell / 128f;")
text = draw.read_text(encoding="utf-8")
text = text.replace("hudLayout.Foreground.GetLength(0) * 128;", "hudLayout.Foreground.GetLength(0) * workspace.ChunkPixels;")
text = text.replace("hudLayout.Foreground.GetLength(1) * 128;", "hudLayout.Foreground.GetLength(1) * workspace.ChunkPixels;")
draw.write_text(text, encoding="utf-8")
text = main.read_text(encoding="utf-8")
text = text.replace("128d / 24d", "_workspace.ChunkPixels / 24d").replace("(128d / 24d)", "(_workspace.ChunkPixels / 24d)")
text = text.replace("128d / (24d * _workspace.Zoom)", "_workspace.ChunkPixels / (24d * _workspace.Zoom)")
text = text.replace("24d / 128d", "24d / _workspace.ChunkPixels")
main.write_text(text, encoding="utf-8")

# No S1 o layout conta a partir de 1 (0 = vazio) e os bits de espelhamento são outros.
# Vale só para o desenho; os dados carregados não mudam.
edit_optional(main, "                _workspace.SetRegionCache(new LevelSceneRegionCache(sceneLayout,loadedGraphics.Pixels,sceneData.Blocks,sceneData.Chunks,",
'''                IReadOnlyList<ChunkBlockEntry[]> drawChunks = sceneData.Chunks;
                _workspace.ChunkPixels = uses256pxChunks ? 256 : 128;
                if (uses256pxChunks)
                {
                    var blank = Enumerable.Repeat(new ChunkBlockEntry(0x3FF, false, false, 0, 0), 256).ToArray();
                    drawChunks = sceneData.Chunks.Select(c => c.Select(e =>
                        new ChunkBlockEntry(e.Block, e.YFlip, (e.Solidity1 & 1) != 0, 0, 0)).ToArray()).Prepend(blank).ToList();
                }
                _workspace.SetRegionCache(new LevelSceneRegionCache(sceneLayout,loadedGraphics.Pixels,sceneData.Blocks,drawChunks,''')

# 3. Sprites: tamanho real e origem no lugar certo (a imagem é completada até ficar centrada).
edit_optional(draw, "float spriteWidth = Math.Clamp((float)sprite.Width * ObjectScale, 5f, 96f);", "float spriteWidth = Math.Max(1f, (float)sprite.Width * ObjectScale);")
edit_optional(draw, "float spriteHeight = Math.Clamp((float)sprite.Height * ObjectScale, 5f, 96f);", "float spriteHeight = Math.Max(1f, (float)sprite.Height * ObjectScale);")
edit(draw, "float margin = 12f;", "float margin = 96f;")
edit(renderer, "definition.ImageId, bitmap));", "definition.ImageId, Centered(bitmap)));")
text = renderer.read_text(encoding="utf-8")
marker = "    private static uint[] NormalizePalette("
text = text.replace(marker, '''    private static SpriteBitmap Centered(SpriteBitmap s)
    {
        int halfW = Math.Max(1, Math.Max(Math.Abs(s.X), Math.Abs(s.X + s.Width)));
        int halfH = Math.Max(1, Math.Max(Math.Abs(s.Y), Math.Abs(s.Y + s.Height)));
        if (halfW > 512 || halfH > 512) return s;
        var pixels = new uint[halfW * 2 * halfH * 2];
        for (int row = 0; row < s.Height; row++)
            Array.Copy(s.Pixels, row * s.Width, pixels, (row + s.Y + halfH) * halfW * 2 + s.X + halfW, s.Width);
        return new SpriteBitmap(-halfW, -halfH, halfW * 2, halfH * 2, pixels);
    }

''' + marker, 1)
renderer.write_text(text, encoding="utf-8")

edit(work, "Math.Clamp(sprite.Width * objectScale, 5d, 96d)", "Math.Max(16d, sprite.Width)")
edit(work, "Math.Clamp(sprite.Height * objectScale, 5d, 96d)", "Math.Max(16d, sprite.Height)")

# 4. A imagem padrão do XML (Image="...") vem primeiro.
edit(xml, 'var images = document.Descendants().Where(x => x.Name.LocalName.Equals("ImageFromMappings", StringComparison.OrdinalIgnoreCase)).ToArray();',
     'string? preferred = (string?)document.Root?.Attribute("Image");\n                var images = document.Descendants().Where(x => x.Name.LocalName.Equals("ImageFromMappings", StringComparison.OrdinalIgnoreCase))\n                    .OrderByDescending(x => (string?)x.Attribute("id") == preferred).ToArray();')

# 5. "../../objpos/x.bin" com nomes repetidos: tenta o caminho sem os ".." a partir das pastas acima do INI.
edit(reader, "            var index = ResourceFileIndexes.GetOrAdd(Path.GetFullPath(project), path =>",
'''            string tail = string.Join(Path.DirectorySeparatorChar, normalized
                .Split(Path.DirectorySeparatorChar, StringSplitOptions.RemoveEmptyEntries)
                .SkipWhile(part => part is ".." or "."));
            for (var folder = new DirectoryInfo(full); folder is not null &&
                folder.FullName.StartsWith(Path.GetFullPath(project), StringComparison.Ordinal); folder = folder.Parent)
            {
                string candidate = Path.Combine(folder.FullName, tail);
                if (File.Exists(candidate)) return candidate;
            }
            var index = ResourceFileIndexes.GetOrAdd(Path.GetFullPath(project), path =>''')
print("Arte da fase e posicionamento dos sprites aplicados.")
