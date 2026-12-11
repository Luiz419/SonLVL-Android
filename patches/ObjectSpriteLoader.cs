using System.Globalization;
using System.Xml.Linq;
using SonLVL.Core.Formats;
using SonLVL.Core.Projects;

namespace SonLVL.Mobile.Editor;

internal sealed record ObjectSprite(byte[,] Pixels, uint[] Palette, int OriginX, int OriginY);

/// <summary>Loads XML ImageFromMappings sprites for placed Genesis objects.</summary>
internal static class ObjectSpriteLoader
{
    public static async Task<IReadOnlyDictionary<(byte Id, byte SubType), ObjectSprite>> LoadAsync(
        IEnumerable<SonLvlObjectDefinition> definitions, IReadOnlyList<LevelObject> placed,
        string gameVersion, uint[] palette, CancellationToken token = default,
        ICollection<string>? diagnostics = null)
    {
        var result = new Dictionary<(byte, byte), ObjectSprite>();
        foreach (var key in placed.Select(o => (o.Id, o.SubType)).Distinct())
        {
            token.ThrowIfCancellationRequested();
            var def = definitions.FirstOrDefault(d => byte.TryParse(d.Id, NumberStyles.HexNumber,
                CultureInfo.InvariantCulture, out var id) && id == key.Id && d.XmlExists && d.XmlPath is not null);
            if (def?.XmlPath is null)
            {
                diagnostics?.Add($"ID {key.Id:X2} SubType {key.SubType:X2}: definição XML não encontrada.");
                continue;
            }
            try
            {
                var sprite = await LoadOneAsync(def.XmlPath, key.SubType, gameVersion, palette, token);
                if (sprite is not null) result[key] = sprite;
                else diagnostics?.Add($"{def.Name} (ID {key.Id:X2}): definição sem arte/mapeamento ASM compatível.");
            }
            catch (Exception ex)
            {
                diagnostics?.Add($"{def.Name} (ID {key.Id:X2}): {ex.GetType().Name}: {ex.Message}");
            }
        }
        return result;
    }

    private static async Task<ObjectSprite?> LoadOneAsync(string xmlPath, byte subtype, string gameVersion,
        uint[] palette, CancellationToken token)
    {
        XDocument doc = XDocument.Load(xmlPath);
        XElement? root = doc.Root;
        if (root is null) return null;
        string? imageId = (string?)root.Attribute("Image");
        XElement? subtypeNode = root.Descendants().FirstOrDefault(x => x.Name.LocalName == "Subtype" &&
            byte.TryParse((string?)x.Attribute("id"), NumberStyles.HexNumber, CultureInfo.InvariantCulture, out var id) && id == subtype);
        if (subtypeNode is not null) imageId = (string?)subtypeNode.Attribute("image") ?? imageId;
        imageId ??= root.Descendants().FirstOrDefault(x => x.Name.LocalName == "ImageRef")?.Attribute("image")?.Value;
        XElement? image = root.Descendants().FirstOrDefault(x => x.Name.LocalName == "ImageFromMappings" &&
            string.Equals((string?)x.Attribute("id"), imageId, StringComparison.OrdinalIgnoreCase))
            ?? root.Descendants().FirstOrDefault(x => x.Name.LocalName == "ImageFromMappings");
        if (image is null) return null;
        XElement? artNode = image.Elements().FirstOrDefault(x => x.Name.LocalName == "ArtFile");
        XElement? mapNode = image.Elements().FirstOrDefault(x => x.Name.LocalName == "MapFile");
        if (artNode is null || mapNode is null) return null;
        string dir = Path.GetDirectoryName(xmlPath)!;
        string artPath = Path.GetFullPath(Path.Combine(dir, (string?)artNode.Attribute("filename") ?? ""));
        string mapPath = Path.GetFullPath(Path.Combine(dir, (string?)mapNode.Attribute("filename") ?? ""));
        if (!File.Exists(artPath) || !File.Exists(mapPath)) return null;
        byte[] raw = await File.ReadAllBytesAsync(artPath, token);
        string compression = Path.GetExtension(artPath).ToUpperInvariant() switch
        {
            ".NEM" => "Nemesis", ".KOS" => "Kosinski", ".KOSM" => "KosinskiM",
            ".ENI" => "Enigma", ".CMP" => "Comper", ".SZD" => "SZDD", _ => "Uncompressed"
        };
        byte[] art = compression == "Uncompressed" ? raw :
            LevelGraphicsLoader.DecodeResource(raw, compression, gameVersion, artPath);
        Array.Resize(ref art, art.Length / 32 * 32);
        if (art.Length == 0) return null;
        byte[,] tiles = GenesisArtCodec.Decode4BppTiles(art);
        int frame = ParseInt((string?)mapNode.Attribute("frame"), 0);
        string? label = (string?)mapNode.Attribute("label");
        string type = ((string?)mapNode.Attribute("type") ?? "ASM").ToUpperInvariant();
        if (type != "ASM") return null;
        string source = await File.ReadAllTextAsync(mapPath, token);
        GenesisSpriteFrame mapping;
        if (gameVersion.Equals("S1", StringComparison.OrdinalIgnoreCase))
            mapping = GenesisClassicSpriteMappingCodec.ReadSonic1AsmFrame(source, frame, label);
        else if (gameVersion.Equals("S2", StringComparison.OrdinalIgnoreCase) ||
                 gameVersion.Equals("S2NA", StringComparison.OrdinalIgnoreCase))
            mapping = GenesisClassicSpriteMappingCodec.ReadSonic2Asm(source,
                label ?? throw new InvalidDataException("MapFile Sonic 2 sem label."));
        else
            mapping = GenesisSpriteMappingCodec.ReadSonic3KAsm(source, frame, label);
        if (mapping.Pieces.Count == 0) return null;
        int minX = mapping.Pieces.Min(p => (int)p.X), minY = mapping.Pieces.Min(p => (int)p.Y);
        int maxX = mapping.Pieces.Max(p => p.X + p.WidthTiles * 8), maxY = mapping.Pieces.Max(p => p.Y + p.HeightTiles * 8);
        int width = Math.Clamp(maxX - minX, 1, 512), height = Math.Clamp(maxY - minY, 1, 512);
        var pixels = new byte[width, height];
        int startPal = ParseInt((string?)mapNode.Attribute("startpal"), 0);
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
                (byte)((((piece.Palette + startPal) & 3) * 16) + color);
        }
        return new ObjectSprite(pixels, palette, minX, minY);
    }

    private static int ParseInt(string? value, int fallback) =>
        int.TryParse(value, NumberStyles.Integer, CultureInfo.InvariantCulture, out int n) ? n : fallback;
}
