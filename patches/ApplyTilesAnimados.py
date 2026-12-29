#!/usr/bin/env python3
"""Mostra o primeiro quadro dos tiles animados (AniPLC) no lugar dos marcadores numerados.
A arte editável e salva não muda. Rodar depois de ApplyPedrasAIZ.py."""
from pathlib import Path

app = next(Path("source").rglob("SonLVL.Mobile.csproj")).parent
main = app / "MainPage.cs"
canvas = app / "Editor" / "PixelCanvasDrawable.cs"
workspace = app / "Editor" / "EditorWorkspace.cs"

def sub(path, old, new, count=1):
    text = path.read_text(encoding="utf-8-sig")
    if text.count(old) != count:
        raise SystemExit(f"{path.name}: esperava {count} trecho(s), achei {text.count(old)}: {old[:70]}")
    path.write_text(text.replace(old, new), encoding="utf-8")

sub(workspace, "    public byte[,]? ArtPixels { get; private set; }",
    r'''    public byte[,]? ArtPixels { get; private set; }

    // Quadro inicial de cada animação: (primeiro tile na VRAM, dados 4bpp).
    private readonly List<(int Tile, byte[] Data)> _animatedTiles = new();
    public byte[,]? DisplayArtPixels { get; private set; }

    public void LoadAnimatedTiles(string root, string levelName, string? tilesPath)
    {
        _animatedTiles.Clear();
        DisplayArtPixels = null;
        var zone = System.Text.RegularExpressions.Regex.Match((tilesPath ?? "").Replace('\\', '/'), "/Levels/([A-Z]+)/Tiles/");
        if (!zone.Success || levelName.Contains("Intro", StringComparison.OrdinalIgnoreCase)) return;
        var act = System.Text.RegularExpressions.Regex.Match(levelName, @"Act (\d)");

        var lines = new List<string>();
        foreach (string name in new[] { "sonic3k.asm", "Lockon S3/LockOn Data.asm", "s3.asm" })
        {
            string path = Path.Combine(root, name);
            if (File.Exists(path)) lines.AddRange(File.ReadAllLines(path));
        }

        int start = -1;
        foreach (string label in new[] { "AniPLC_" + zone.Groups[1].Value + act.Groups[1].Value, "AniPLC_" + zone.Groups[1].Value })
            if (start < 0) start = lines.FindIndex(x => x.StartsWith(label + ":", StringComparison.Ordinal));
        if (start < 0) return;

        for (int i = start + 1; i < lines.Count && !lines[i].Contains("zoneanimend"); i++)
        {
            var entry = System.Text.RegularExpressions.Regex.Match(lines[i],
                @"zoneanimdecl\s+-?\w+\s*,\s*(\w+)\s*,\s*\$([0-9A-Fa-f]+)\s*,\s*\$?\w+\s*,\s*(\$?)([0-9A-Fa-f]+)");
            if (!entry.Success || i + 1 >= lines.Count) continue;
            var first = System.Text.RegularExpressions.Regex.Match(lines[i + 1], @"dc\.b\s+(\$?)([0-9A-Fa-f]+)");
            if (!first.Success) continue;

            int label = lines.FindIndex(x => x.StartsWith(entry.Groups[1].Value + ":", StringComparison.Ordinal));
            if (label < 0) continue;
            string? file = null;
            for (int j = label; j < Math.Min(label + 3, lines.Count) && file is null; j++)
            {
                var include = System.Text.RegularExpressions.Regex.Match(lines[j], "binclude\\s+\"([^\"]+)\"", System.Text.RegularExpressions.RegexOptions.IgnoreCase);
                if (include.Success) file = Path.Combine(root, include.Groups[1].Value);
            }
            if (file is null || !File.Exists(file)) continue;

            static int Number(string hex, string digits) => Convert.ToInt32(digits, hex == "$" ? 16 : 10);
            byte[] art = File.ReadAllBytes(file);
            int offset = Number(first.Groups[1].Value, first.Groups[2].Value) * 32;
            int size = Number(entry.Groups[3].Value, entry.Groups[4].Value) * 32;
            if (offset + size <= art.Length)
                _animatedTiles.Add((Convert.ToInt32(entry.Groups[2].Value, 16), art.AsSpan(offset, size).ToArray()));
        }
    }

    /// <summary>Cópia da arte com os quadros animados aplicados; sem animação, devolve a própria arte.</summary>
    public byte[,] RefreshDisplayArt(byte[,] art)
    {
        if (_animatedTiles.Count == 0) { DisplayArtPixels = null; return art; }
        int columns = art.GetLength(0) / 8;
        int tiles = Math.Max(columns * (art.GetLength(1) / 8), _animatedTiles.Max(a => a.Tile + a.Data.Length / 32));
        var copy = new byte[art.GetLength(0), (tiles + columns - 1) / columns * 8];
        for (int x = 0; x < art.GetLength(0); x++)
            for (int y = 0; y < art.GetLength(1); y++) copy[x, y] = art[x, y];
        foreach (var (tile, data) in _animatedTiles)
            for (int i = 0; i < data.Length * 2; i++)
            {
                int t = tile + i / 64, pixel = i % 64;
                byte value = data[i / 2];
                copy[t % columns * 8 + pixel % 8, t / columns * 8 + pixel / 8] = (byte)((i & 1) == 0 ? value >> 4 : value & 15);
            }
        DisplayArtPixels = copy;
        return copy;
    }''')

# Arte nova invalida a cópia animada.
sub(workspace, "ArtPixels = pixels;", "ArtPixels = pixels; DisplayArtPixels = null;")

# Carregamento da fase.
sub(main, "_workspace.SetArt(loadedGraphics.Pixels, loadedGraphics.Palette, activate: false);",
    """_workspace.SetArt(loadedGraphics.Pixels, loadedGraphics.Palette, activate: false);
            try
            {
                if (project.GameVersion.Equals("S3K", StringComparison.OrdinalIgnoreCase))
                    _workspace.LoadAnimatedTiles(FindDisassemblyRoot(project.ConfigPath).Root, level.Name,
                        level.Assets.FirstOrDefault(a => a.Key.Equals("tiles", StringComparison.OrdinalIgnoreCase))?.Path);
                else _workspace.LoadAnimatedTiles("", "", null);
                _workspace.RefreshDisplayArt(loadedGraphics.Pixels);
            }
            catch (Exception ex) { status.Add("Tiles animados: " + ex.Message); }""")

# Cena, recomposição e miniaturas usam a cópia; o salvamento continua com ArtPixels.
sub(main, "new LevelSceneRegionCache(sceneLayout,loadedGraphics.Pixels,",
    "new LevelSceneRegionCache(sceneLayout,_workspace.DisplayArtPixels ?? loadedGraphics.Pixels,")
sub(main, "var art = _workspace.ArtPixels;\n            var blocks = _workspace.Blocks.ToArray();",
    "var art = _workspace.RefreshDisplayArt(_workspace.ArtPixels);\n            var blocks = _workspace.Blocks.ToArray();")
sub(canvas, "LevelSceneComposer.ComposeChunk(0, workspace.ArtPixels,",
    "LevelSceneComposer.ComposeChunk(0, workspace.DisplayArtPixels ?? workspace.ArtPixels,")
sub(canvas, "ComposeBlock(block, workspace.ArtPixels)", "ComposeBlock(block, workspace.DisplayArtPixels ?? workspace.ArtPixels)")
print("Tiles animados aplicados.")
