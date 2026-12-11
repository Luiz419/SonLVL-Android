using System.Globalization;
using System.Text.RegularExpressions;

namespace SonLVL.Core.Formats;

public sealed record GenesisSpritePiece(sbyte Y, byte WidthTiles, byte HeightTiles,
    ushort TileAttributes, sbyte X)
{
    public int TileIndex => TileAttributes & 0x07FF;
    public byte Palette => (byte)((TileAttributes >> 13) & 3);
    public bool XFlip => (TileAttributes & 0x0800) != 0;
    public bool YFlip => (TileAttributes & 0x1000) != 0;
    public bool Priority => (TileAttributes & 0x8000) != 0;
}

public sealed record GenesisSpriteFrame(IReadOnlyList<GenesisSpritePiece> Pieces);

/// <summary>
/// Reads the explicit six-byte sprite-piece syntax used by Sonic 3K disassembly
/// mapping files. Macro-based Sonic 1/2 mapping tables are not yet supported.
/// </summary>
public static partial class GenesisSpriteMappingCodec
{
    [GeneratedRegex(@"^\s*([A-Za-z_.$][\w.$]*):\s*(.*)$", RegexOptions.Multiline)]
    private static partial Regex LabelRegex();
    [GeneratedRegex(@"\bdc\.w\s+([^\r\n;]+)", RegexOptions.IgnoreCase)]
    private static partial Regex WordDirectiveRegex();
    [GeneratedRegex(@"\bdc\.b\s+([^\r\n;]+)", RegexOptions.IgnoreCase)]
    private static partial Regex ByteDirectiveRegex();

    public static GenesisSpriteFrame ReadSonic3KAsm(string source, int frameIndex = 0, string? label = null)
    {
        ArgumentNullException.ThrowIfNull(source);
        if (frameIndex < 0) throw new ArgumentOutOfRangeException(nameof(frameIndex));
        string targetLabel = label ?? ResolveFrameLabel(source, frameIndex);
        int start = FindLabelBody(source, targetLabel);
        string body = source[start..];
        var countMatch = WordDirectiveRegex().Match(body);
        if (!countMatch.Success)
            throw new InvalidDataException($"O mapeamento '{targetLabel}' não contém o contador dc.w esperado.");
        int count = ParseNumber(countMatch.Groups[1].Value.Trim().Split(',')[0]);
        if (count < 0 || count > 512) throw new InvalidDataException("Quantidade de peças do sprite fora do limite (0–512).");

        int afterCount = countMatch.Index + countMatch.Length;
        string piecesBody = body[afterCount..];
        var bytes = new List<byte>(count * 6);
        foreach (Match match in ByteDirectiveRegex().Matches(piecesBody))
        {
            foreach (string token in match.Groups[1].Value.Split(','))
            {
                string value = token.Trim();
                if (value.Length == 0) continue;
                int parsed = ParseNumber(value);
                if (parsed is < -128 or > 255) throw new InvalidDataException($"Byte de mapeamento inválido: {value}");
                bytes.Add(unchecked((byte)parsed));
                if (bytes.Count == count * 6) break;
            }
            if (bytes.Count == count * 6) break;
        }
        if (bytes.Count != count * 6)
            throw new InvalidDataException($"O mapeamento '{targetLabel}' declara {count} peças, mas contém {bytes.Count / 6} completas.");

        var pieces = new List<GenesisSpritePiece>(count);
        for (int i = 0; i < count; i++)
        {
            int offset = i * 6;
            sbyte y = unchecked((sbyte)bytes[offset]);
            byte size = bytes[offset + 1];
            byte width = (byte)(((size >> 2) & 3) + 1);
            byte height = (byte)((size & 3) + 1);
            ushort attributes = (ushort)((bytes[offset + 2] << 8) | bytes[offset + 3]);
            // Sonic 3K stores X as a big-endian word in bytes 4–5; keep
            // the signed low byte used by the current sprite-piece model.
            sbyte x = unchecked((sbyte)bytes[offset + 5]);
            pieces.Add(new GenesisSpritePiece(y, width, height, attributes, x));
        }
        return new GenesisSpriteFrame(pieces);
    }

    private static string ResolveFrameLabel(string source, int frameIndex)
    {
        MatchCollection labels = LabelRegex().Matches(source);
        for (int i = 0; i < labels.Count; i++)
        {
            Match labelMatch = labels[i];
            int sectionEnd = i + 1 < labels.Count ? labels[i + 1].Index : source.Length;
            string section = labelMatch.Groups[2].Value + source[(labelMatch.Index + labelMatch.Length)..sectionEnd];
            var targets = WordDirectiveRegex().Matches(section).Cast<Match>()
                .SelectMany(directive => Regex.Matches(directive.Groups[1].Value, @"([A-Za-z_.$][\w.$]*)\s*-")
                    .Cast<Match>().Select(m => m.Groups[1].Value)).ToArray();
            if (targets.Length == 0) continue;
            if (frameIndex >= targets.Length)
                throw new InvalidDataException($"A tabela '{labelMatch.Groups[1].Value}' possui apenas {targets.Length} frames.");
            return targets[frameIndex];
        }
        throw new InvalidDataException("Não foi possível localizar a tabela de frames ASM. Este arquivo pode usar macros de mapeamento Sonic 1/2.");
    }

    private static int FindLabelBody(string source, string label)
    {
        foreach (Match match in LabelRegex().Matches(source))
            if (match.Groups[1].Value.Equals(label, StringComparison.OrdinalIgnoreCase))
                return match.Groups[1].Index + match.Groups[1].Length + 1;
        throw new InvalidDataException($"Rótulo ASM não encontrado: {label}");
    }

    private static int ParseNumber(string token)
    {
        string value = token.Trim();
        bool negative = value.StartsWith('-');
        if (negative) value = value[1..].Trim();
        int number;
        if (value.StartsWith('$')) number = int.Parse(value[1..], NumberStyles.HexNumber, CultureInfo.InvariantCulture);
        else if (value.StartsWith("0x", StringComparison.OrdinalIgnoreCase)) number = int.Parse(value[2..], NumberStyles.HexNumber, CultureInfo.InvariantCulture);
        else number = int.Parse(value, NumberStyles.Integer, CultureInfo.InvariantCulture);
        return negative ? -number : number;
    }
}
