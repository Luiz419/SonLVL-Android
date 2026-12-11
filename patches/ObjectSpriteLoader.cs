using System.Globalization;
using System.Text.RegularExpressions;
using SonLVL.Core.Formats;

namespace SonLVL.Mobile.Editor;

internal sealed record ObjectSprite(byte[,] Pixels, uint[] Palette, int OriginX, int OriginY);

/// <summary>
/// Loads sprite mappings and art directly from the game's disassembly tree.
/// No SonLVL XML object definitions are consulted.
/// </summary>
internal static class ObjectSpriteLoader
{
    private sealed record AssetPair(string Mapping, string Art, int Frame = 0, string? Label = null, int PaletteLine = 0);
    private static readonly Dictionary<(string Game, byte Id), string[]> KnownArt = new()
    {
        [("S1", 0x25)] = new[] { "rings.bin", "ring.nem" },
        [("S1", 0x22)] = new[] { "buzzbomb.bin", "buzz bomber.nem" },
        [("S2", 0x25)] = new[] { "Ring.nem", "Ring.bin" },
        [("S2", 0x4B)] = new[] { "Buzzer enemy.nem", "Buzzer.bin" }
    };

    public static async Task<IReadOnlyDictionary<(byte Id, byte SubType), ObjectSprite>> LoadAsync(
        string configPath, IReadOnlyList<LevelObject> placed, string gameVersion, uint[] palette,
        CancellationToken token = default, ICollection<string>? diagnostics = null)
    {
        var result = new Dictionary<(byte, byte), ObjectSprite>();
        string game = NormalizeGame(gameVersion);
        string? root = FindDecompRoot(configPath, game);
        if (root is null)
        {
            diagnostics?.Add("Pasta da decompilação não encontrada. Extraia o jogo e selecione o SonLVL.ini dentro dela.");
            return result;
        }

        foreach (var group in placed.GroupBy(o => o.Id))
        {
            token.ThrowIfCancellationRequested();
            try
            {
                AssetPair? pair = FindPair(root, game, group.Key, group.First().SubType);
                if (pair is null)
                {
                    diagnostics?.Add($"ID {group.Key:X2}: mapping/arte não localizado na decompilação.");
                    continue;
                }
                // The placement subtype is object configuration, not an animation frame.
                // Decode once per object ID and share the immutable pixels across subtypes.
                var sprite = await DecodePairAsync(pair, game, 0, palette, token);
                if (sprite is null)
                {
                    diagnostics?.Add($"ID {group.Key:X2}: mapping ou arte incompatível ({Path.GetFileName(pair.Mapping)}).");
                    continue;
                }
                foreach (byte subtype in group.Select(o => o.SubType).Distinct())
                    result[(group.Key, subtype)] = sprite;
            }
            catch (Exception ex)
            {
                diagnostics?.Add($"ID {group.Key:X2}: {ex.GetType().Name}: {ex.Message}");
            }
        }
        return result;
    }

    public static async Task<ObjectSprite?> LoadRingAsync(
        string configPath, string gameVersion, uint[] palette, CancellationToken token = default)
    {
        string game = NormalizeGame(gameVersion);
        string? root = FindDecompRoot(configPath, game);
        if (root is null) return null;
        byte ringId = game == "S3K" ? (byte)0 : (byte)0x25;
        AssetPair? pair = FindPair(root, game, ringId, 0);
        if (pair is null) return null;
        return await DecodePairAsync(pair, game, 0, palette, token);
    }

    public static async Task<ObjectSprite?> LoadPlayerAsync(
        string configPath, string gameVersion, uint[] palette, CancellationToken token = default)
    {
        string game = NormalizeGame(gameVersion);
        string? root = FindDecompRoot(configPath, game);
        if (root is null) return null;
        string mapping, art;
        string? label = null;
        switch (game)
        {
            case "S1":
                mapping = Path.Combine(root, "_maps", "Sonic.asm");
                art = Path.Combine(root, "artunc", "sonic.bin");
                break;
            case "S2":
                mapping = Path.Combine(root, "mappings", "sprite", "Sonic.asm");
                art = Directory.Exists(Path.Combine(root, "art", "uncompressed"))
                    ? Directory.EnumerateFiles(Path.Combine(root, "art", "uncompressed"), "*", SearchOption.TopDirectoryOnly)
                        .FirstOrDefault(p => NormalizeName(Path.GetFileNameWithoutExtension(p)) == "sonicsart") ?? ""
                    : "";
                if (File.Exists(mapping))
                {
                    Match frame = Regex.Match(File.ReadAllText(mapping),
                        @"(?im)^\s*(Map_Sonic_[A-Za-z0-9_]+):\s*spriteHeader");
                    if (frame.Success) label = frame.Groups[1].Value;
                }
                break;
            default:
                mapping = Path.Combine(root, "General", "Sprites", "Sonic", "Map - Sonic.asm");
                art = Path.Combine(root, "General", "Sprites", "Sonic", "Art", "Sonic.unc");
                break;
        }
        if (!File.Exists(mapping) || !File.Exists(art)) return null;
        var pair = new AssetPair(mapping, art, 0, label);
        return await DecodePairAsync(pair, game, 0, palette, token);
    }

    private static string NormalizeGame(string version)
    {
        string v = version.Replace(" ", "", StringComparison.Ordinal).ToUpperInvariant();
        if (v.Contains("S3K") || v.Contains("SKC") || v.Contains("SONIC3")) return "S3K";
        if (v.Contains("S2") || v.Contains("SONIC2")) return "S2";
        return "S1";
    }

    private static string? FindDecompRoot(string configPath, string game)
    {
        DirectoryInfo? dir = new(Path.GetDirectoryName(Path.GetFullPath(configPath))!);
        for (int depth = 0; depth < 8 && dir is not null; depth++, dir = dir.Parent)
        {
            bool found = game switch
            {
                "S1" => Directory.Exists(Path.Combine(dir.FullName, "_maps")) && Directory.Exists(Path.Combine(dir.FullName, "artnem")),
                "S2" => Directory.Exists(Path.Combine(dir.FullName, "mappings", "sprite")) && Directory.Exists(Path.Combine(dir.FullName, "art", "nemesis")),
                _ => Directory.Exists(Path.Combine(dir.FullName, "General", "Sprites")) &&
                     Directory.Exists(Path.Combine(dir.FullName, "Levels"))
            };
            if (found) return dir.FullName;
        }
        return null;
    }

    private static AssetPair? FindPair(string root, string game, byte id, byte subtype)
    {
        string hex = id.ToString("X2", CultureInfo.InvariantCulture);
        if (game == "S3K")
        {
            string? objectName = FindS3KObjectName(root, id);
            if (objectName is null) return null;
            var maps = Directory.EnumerateFiles(root, "*.asm", SearchOption.AllDirectories)
                .Where(p => Path.GetFileName(p).StartsWith("Map - ", StringComparison.OrdinalIgnoreCase));
            string normalized = NormalizeName(objectName);
            string? mapping = maps
                .Select(p => (Path: p, Score: Similarity(normalized, NormalizeName(Path.GetFileNameWithoutExtension(p).Replace("Map - ", "", StringComparison.OrdinalIgnoreCase)))))
                .OrderByDescending(x => x.Score).Where(x => x.Score >= 0.72).Select(x => x.Path).FirstOrDefault();
            if (mapping is null) return null;
            string folder = Path.GetDirectoryName(mapping)!;
            var arts = Directory.EnumerateFiles(folder, "*", SearchOption.AllDirectories)
                .Where(p => new[] { ".NEM", ".UNC", ".KOS", ".KOSM", ".BIN" }.Contains(Path.GetExtension(p), StringComparer.OrdinalIgnoreCase));
            string? art = arts
                .Select(p => (Path: p, Score: Similarity(normalized, NormalizeName(Path.GetFileNameWithoutExtension(p)))))
                .OrderByDescending(x => x.Score).Where(x => x.Score >= 0.55).Select(x => x.Path).FirstOrDefault();
            if (art is null) return null;
            return new AssetPair(mapping, art, 0, null);
        }

        string mapPath = game switch
        {
            "S1" => Path.Combine(root, "_maps", "obj" + hex.ToLowerInvariant() + ".asm"),
            "S2" => FindS2Mapping(root, hex) ?? "",
            _ => ""
        };
        if (mapPath.Length == 0 || !File.Exists(mapPath)) return null;

        string mapText = File.ReadAllText(mapPath);
        string? artPath = null;
        if (KnownArt.TryGetValue((game, id), out string[]? known))
        {
            foreach (string candidate in known)
            {
                artPath = Directory.EnumerateFiles(root, candidate, SearchOption.AllDirectories)
                    .FirstOrDefault(p => !p.Contains("SonLVL INI Files", StringComparison.OrdinalIgnoreCase));
                if (artPath is not null) break;
            }
        }

        if (artPath is null && game == "S2")
            artPath = FindS2Art(root, hex);
        if (artPath is null && game == "S1")
        {
            Match title = Regex.Match(mapText, @"(?im)^\s*;\s*Sprite mappings\s*-\s*(.+?)\s*$");
            if (title.Success)
            {
                string name = NormalizeName(title.Groups[1].Value);
                var candidates = Directory.EnumerateFiles(root, "*", SearchOption.AllDirectories)
                    .Where(p => p.Contains(Path.DirectorySeparatorChar + "artnem" + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase)
                             || p.Contains(Path.DirectorySeparatorChar + "artunc" + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase)
                             || p.Contains(Path.DirectorySeparatorChar + "artkos" + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase));
                artPath = candidates.OrderByDescending(p => Similarity(name, NormalizeName(Path.GetFileNameWithoutExtension(p))))
                    .Select(p => (Path: p, Score: Similarity(name, NormalizeName(Path.GetFileNameWithoutExtension(p)))))
                    .FirstOrDefault(x => x.Score >= 0.45).Path;
            }
        }
        if (artPath is null) return null;
        string? frameLabel = null;
        if (game == "S2")
        {
            Match frame = Regex.Match(mapText, @"(?im)^\s*(Map_[A-Za-z0-9_]+_[A-Fa-f0-9]+):\s*spriteHeader");
            if (!frame.Success) return null;
            frameLabel = frame.Groups[1].Value;
        }
        return new AssetPair(mapPath, artPath, 0, frameLabel, game == "S2" ? FindS2PaletteLine(root, hex) : 0);
    }

    private static string? FindS2Mapping(string root, string hex)
    {
        string source = Path.Combine(root, "s2.asm");
        if (!File.Exists(source)) return null;
        string asm = File.ReadAllText(source);
        Match objectLabel = Regex.Match(asm, @"(?im)^Obj" + hex + @":");
        if (!objectLabel.Success) return null;
        int start = objectLabel.Index + objectLabel.Length;
        Match nextObject = Regex.Match(asm[start..], @"(?im)^Obj[0-9A-F]{2}:");
        string body = asm.Substring(start, nextObject.Success ? nextObject.Index : Math.Min(asm.Length - start, 24000));
        Match pointer = Regex.Match(body, @"#(Obj" + hex + @"_[A-Za-z0-9_]*Map[A-Za-z0-9_]*|Map_[A-Za-z0-9_]+)", RegexOptions.IgnoreCase);
        if (!pointer.Success)
            pointer = Regex.Match(asm, @"(?im)subObjData\s+(Obj" + hex + @"_[A-Za-z0-9_]*Map[A-Za-z0-9_]*)", RegexOptions.IgnoreCase);
        if (pointer.Success)
        {
            string label = Regex.Escape(pointer.Groups[1].Value);
            Match includeByLabel = Regex.Match(asm, @"(?im)^" + label + @":\s*include\s+""(mappings/sprite/[^""]+\.asm)""");
            if (includeByLabel.Success)
            {
                string candidate = Path.Combine(root, includeByLabel.Groups[1].Value.Replace("/", Path.DirectorySeparatorChar.ToString()));
                if (File.Exists(candidate)) return candidate;
            }
        }
        Match include = Regex.Match(asm, @"(?im)^Obj" + hex + @"_Map[A-Za-z0-9_]*:\s*include\s+""(mappings/sprite/[^""]+\.asm)""");
        if (!include.Success) return null;
        string path = Path.Combine(root, include.Groups[1].Value.Replace("/", Path.DirectorySeparatorChar.ToString()));
        return File.Exists(path) ? path : null;
    }

    private static int FindS2PaletteLine(string root, string hex)
    {
        string source = Path.Combine(root, "s2.asm");
        if (!File.Exists(source)) return 0;
        string asm = File.ReadAllText(source);
        Match label = Regex.Match(asm, @"(?im)^Obj" + hex + @":");
        if (!label.Success) return 0;
        int start = label.Index + label.Length;
        Match next = Regex.Match(asm[start..], @"(?im)^Obj[0-9A-F]{2}:");
        string body = asm.Substring(start, next.Success ? next.Index : Math.Min(asm.Length - start, 24000));
        Match tile = Regex.Match(body, @"make_art_tile\s*\([^,]+,\s*(\d+)\s*,", RegexOptions.IgnoreCase);
        if (!tile.Success)
            tile = Regex.Match(asm, @"(?im)subObjData\s+Obj" + hex + @"_[A-Za-z0-9_]*\s*,\s*make_art_tile\s*\([^,]+,\s*(\d+)\s*,", RegexOptions.IgnoreCase);
        return tile.Success && int.TryParse(tile.Groups[1].Value, out int line) ? Math.Clamp(line, 0, 3) : 0;
    }

    private static string? FindS2Art(string root, string hex)
    {
        string source = Path.Combine(root, "s2.asm");
        if (!File.Exists(source)) return null;
        string asm = File.ReadAllText(source);
        Match label = Regex.Match(asm, @"(?im)^Obj" + hex + @":");
        if (!label.Success) return null;
        int start = label.Index + label.Length;
        Match next = Regex.Match(asm[start..], @"(?im)^Obj[0-9A-F]{2}:");
        string body = asm.Substring(start, next.Success ? next.Index : Math.Min(asm.Length - start, 24000));
        Match art = Regex.Match(body, @"ArtTile_ArtNem_([A-Za-z0-9_]+)", RegexOptions.IgnoreCase);
        if (!art.Success)
            art = Regex.Match(asm, @"(?im)subObjData\s+Obj" + hex + @"_[A-Za-z0-9_]*\s*,\s*make_art_tile\s*\(ArtTile_ArtNem_([A-Za-z0-9_]+)", RegexOptions.IgnoreCase);
        if (!art.Success) return null;
        string symbol = "ArtNem_" + art.Groups[1].Value;
        Match include = Regex.Match(asm, @"(?im)^" + Regex.Escape(symbol) + @":\s*(?:BINCLUDE|incbin)\s+""([^""]+)""");
        if (include.Success)
        {
            string exactPath = Path.GetFullPath(Path.Combine(root, include.Groups[1].Value.Replace("/", Path.DirectorySeparatorChar.ToString())));
            if (File.Exists(exactPath)) return exactPath;
        }
        string token = NormalizeName(art.Groups[1].Value);
        var folders = new[] { Path.Combine(root, "art", "nemesis"), Path.Combine(root, "art", "uncompressed") };
        foreach (string folder in folders)
        {
            if (!Directory.Exists(folder)) continue;
            var files = Directory.EnumerateFiles(folder, "*", SearchOption.TopDirectoryOnly).ToArray();
            string? match = files.FirstOrDefault(p => NormalizeName(Path.GetFileNameWithoutExtension(p)) == token)
                ?? files.FirstOrDefault(p => NormalizeName(Path.GetFileNameWithoutExtension(p)).StartsWith(token, StringComparison.Ordinal)
                    || token.StartsWith(NormalizeName(Path.GetFileNameWithoutExtension(p)), StringComparison.Ordinal));
            if (match is not null) return match;
        }
        return null;
    }
    private static string? FindS3KObjectName(string root, byte id)
    {
        string idText = id.ToString(CultureInfo.InvariantCulture);
        string[] tables =
        {
            Path.Combine(root, "Levels", "Misc", "Object pointers - S3 Set.asm"),
            Path.Combine(root, "Levels", "Misc", "Object pointers - SK Set 1.asm"),
            Path.Combine(root, "Levels", "Misc", "Object pointers - SK Set 2.asm")
        };
        foreach (string table in tables)
        {
            if (!File.Exists(table)) continue;
            foreach (string line in File.ReadLines(table))
            {
                Match match = Regex.Match(line, @"dc\.l\s+Obj_([A-Za-z0-9_]+).*?;\s*(\d+)");
                if (match.Success && match.Groups[2].Value == idText)
                    return match.Groups[1].Value;
            }
        }
        return null;
    }

    private static string NormalizeName(string value) =>
        Regex.Replace(value.ToLowerInvariant(), "[^a-z0-9]", "");

    private static double Similarity(string a, string b)
    {
        if (a.Length == 0 || b.Length == 0) return 0;
        if (a == b || a.Contains(b) || b.Contains(a)) return 1;
        int[,] d = new int[a.Length + 1, b.Length + 1];
        for (int i = 0; i <= a.Length; i++) d[i, 0] = i;
        for (int j = 0; j <= b.Length; j++) d[0, j] = j;
        for (int i = 1; i <= a.Length; i++)
        for (int j = 1; j <= b.Length; j++)
            d[i, j] = Math.Min(Math.Min(d[i - 1, j] + 1, d[i, j - 1] + 1),
                d[i - 1, j - 1] + (a[i - 1] == b[j - 1] ? 0 : 1));
        return 1.0 - (double)d[a.Length, b.Length] / Math.Max(a.Length, b.Length);
    }

    private static async Task<ObjectSprite?> DecodePairAsync(AssetPair pair, string game, byte subtype,
        uint[] palette, CancellationToken token)
    {
        byte[] raw = await File.ReadAllBytesAsync(pair.Art, token);
        string ext = Path.GetExtension(pair.Art).ToUpperInvariant();
        string parent = Path.GetDirectoryName(pair.Art) ?? "";
        string compression = parent.Contains("artnem", StringComparison.OrdinalIgnoreCase) || ext == ".NEM" ? "Nemesis" :
            parent.Contains("artkos", StringComparison.OrdinalIgnoreCase) || ext == ".KOS" ? "Kosinski" :
            ext switch
            {
                ".KOSM" => "KosinskiM", ".ENI" => "Enigma", ".CMP" => "Comper",
                ".SZD" => "SZDD", _ => "Uncompressed"
            };
        byte[] art = compression == "Uncompressed" ? raw :
            LevelGraphicsLoader.DecodeResource(raw, compression, game, pair.Art);
        Array.Resize(ref art, art.Length / 32 * 32);
        if (art.Length == 0) return null;
        byte[,] tiles = GenesisArtCodec.Decode4BppTiles(art);
        string asm = await File.ReadAllTextAsync(pair.Mapping, token);
        GenesisSpriteFrame mapping = game switch
        {
            "S1" => GenesisClassicSpriteMappingCodec.ReadSonic1AsmFrame(asm, pair.Frame, null),
            "S2" => GenesisClassicSpriteMappingCodec.ReadSonic2Asm(asm, pair.Label!),
            _ => GenesisSpriteMappingCodec.ReadSonic3KAsm(asm, pair.Frame, pair.Label)
        };
        if (mapping.Pieces.Count == 0) return null;

        int minX = mapping.Pieces.Min(p => (int)p.X), minY = mapping.Pieces.Min(p => (int)p.Y);
        int maxX = mapping.Pieces.Max(p => p.X + p.WidthTiles * 8), maxY = mapping.Pieces.Max(p => p.Y + p.HeightTiles * 8);
        int width = Math.Clamp(maxX - minX, 1, 512), height = Math.Clamp(maxY - minY, 1, 512);
        var pixels = new byte[width, height];
        foreach (var piece in mapping.Pieces)
        for (int py = 0; py < piece.HeightTiles * 8; py++)
        for (int px = 0; px < piece.WidthTiles * 8; px++)
        {
            int sx = piece.XFlip ? piece.WidthTiles * 8 - 1 - px : px;
            int sy = piece.YFlip ? piece.HeightTiles * 8 - 1 - py : py;
            int tile = piece.TileIndex + (sy / 8) * piece.WidthTiles + sx / 8;
            int tx = (tile % 16) * 8 + sx % 8, ty = (tile / 16) * 8 + sy % 8;
            if (tx >= tiles.GetLength(0) || ty >= tiles.GetLength(1)) continue;
            byte color = tiles[tx, ty];
            if (color == 0) continue;
            pixels[piece.X + px - minX, piece.Y + py - minY] =
                (byte)((((pair.PaletteLine + piece.Palette) & 3) * 16) + color);
        }
        return new ObjectSprite(pixels, palette, minX, minY);
    }
}
