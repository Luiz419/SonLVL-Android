using System.Globalization;
using System.Text.RegularExpressions;

namespace SonLVL.Core.Formats;

/// <summary>Readers for native Sonic 1 and Sonic 2 disassembly mapping syntax.</summary>
public static partial class GenesisClassicSpriteMappingCodec
{
    [GeneratedRegex(@"^\s*([A-Za-z_.$][\w.$]*):", RegexOptions.Multiline)]
    private static partial Regex LabelRegex();
    [GeneratedRegex(@"\bdc\.b\s+([^\r\n;]+)", RegexOptions.IgnoreCase)]
    private static partial Regex ByteDirectiveRegex();
    [GeneratedRegex(@"\bspritePiece\s+([^\r\n;]+)", RegexOptions.IgnoreCase)]
    private static partial Regex SpritePieceRegex();
    [GeneratedRegex(@"\bspriteHeader\b", RegexOptions.IgnoreCase)]
    private static partial Regex SpriteHeaderRegex();

    public static GenesisSpriteFrame ReadSonic1Asm(string source, string label)
    {
        ArgumentNullException.ThrowIfNull(source);
        ArgumentException.ThrowIfNullOrWhiteSpace(label);
        string body = GetLabelBody(source, label);
        var directives = ByteDirectiveRegex().Matches(body);
        if (directives.Count == 0) throw new InvalidDataException($"Mapeamento Sonic 1 '{label}' sem dc.b.");
        var header = ParseValues(directives[0].Groups[1].Value);
        if (header.Count == 0) throw new InvalidDataException($"Mapeamento Sonic 1 '{label}' sem contador.");
        int count = header[0];
        if (count > 80) throw new InvalidDataException("Quantidade de peças Sonic 1 fora do limite.");
        var bytes = new List<int>();
        foreach (Match directive in directives.Cast<Match>().Skip(1))
        {
            bytes.AddRange(ParseValues(directive.Groups[1].Value));
            if (bytes.Count >= count * 5) break;
        }
        if (bytes.Count < count * 5) throw new InvalidDataException($"Mapeamento '{label}' declara {count} peças, mas só contém {bytes.Count / 5} completas.");
        var pieces = new List<GenesisSpritePiece>(count);
        for (int i = 0; i < count; i++)
        {
            int o = i * 5, attr = (bytes[o + 2] << 8) | bytes[o + 3];
            pieces.Add(new GenesisSpritePiece(unchecked((sbyte)bytes[o]),
                (byte)(((bytes[o + 1] >> 2) & 3) + 1), (byte)((bytes[o + 1] & 3) + 1),
                (ushort)attr, unchecked((sbyte)bytes[o + 4])));
        }
        return new GenesisSpriteFrame(pieces);
    }

    public static GenesisSpriteFrame ReadSonic1AsmFrame(string source, int frameIndex, string? preferredLabel = null)
    {
        ArgumentNullException.ThrowIfNull(source);
        if (frameIndex < 0) throw new ArgumentOutOfRangeException(nameof(frameIndex));
        if (!string.IsNullOrWhiteSpace(preferredLabel)) return ReadSonic1Asm(source, preferredLabel);
        var candidates = new List<string>();
        foreach (Match label in LabelRegex().Matches(source))
        {
            string name = label.Groups[1].Value;
            try
            {
                var frame = ReadSonic1Asm(source, name);
                if (frame.Pieces.Count > 0) candidates.Add(name);
            }
            catch (InvalidDataException) { }
        }
        if (frameIndex >= candidates.Count)
            throw new InvalidDataException($"O arquivo ASM Sonic 1 não possui o frame {frameIndex}; encontrados {candidates.Count} blocos de mapeamento.");
        return ReadSonic1Asm(source, candidates[frameIndex]);
    }

    public static GenesisSpriteFrame ReadSonic2Asm(string source, string label)
    {
        ArgumentNullException.ThrowIfNull(source);
        ArgumentException.ThrowIfNullOrWhiteSpace(label);
        string body = GetLabelBody(source, label);
        var header = SpriteHeaderRegex().Match(body);
        if (!header.Success) throw new InvalidDataException($"Mapeamento Sonic 2 '{label}' não contém spriteHeader.");
        int end = body.IndexOf("_End", header.Index, StringComparison.OrdinalIgnoreCase);
        if (end >= 0) body = body[..end];
        else
        {
            var next = LabelRegex().Match(body, header.Index + header.Length);
            if (next.Success) body = body[..next.Index];
        }
        var pieces = new List<GenesisSpritePiece>();
        foreach (Match match in SpritePieceRegex().Matches(body))
        {
            var a = match.Groups[1].Value.Split(',').Select(x => x.Trim()).ToArray();
            if (a.Length < 9) throw new InvalidDataException("spritePiece Sonic 2 requer 9 argumentos.");
            int x = Number(a[0]), y = Number(a[1]), w = Number(a[2]), h = Number(a[3]);
            int tile = Number(a[4]), xf = Number(a[5]), yf = Number(a[6]), pal = Number(a[7]), pri = Number(a[8]);
            if (w is < 1 or > 4 || h is < 1 or > 4 || tile is < 0 or > 0x7FF || pal is < 0 or > 3)
                throw new InvalidDataException("Atributos spritePiece Sonic 2 fora dos limites.");
            ushort attr = (ushort)(tile | (xf != 0 ? 0x0800 : 0) | (yf != 0 ? 0x1000 : 0) | (pal << 13) | (pri != 0 ? 0x8000 : 0));
            pieces.Add(new GenesisSpritePiece(unchecked((sbyte)y), (byte)w, (byte)h, attr, unchecked((sbyte)x)));
            if (pieces.Count > 512) throw new InvalidDataException("Sprite Sonic 2 excede 512 peças.");
        }
        return new GenesisSpriteFrame(pieces);
    }

    private static string GetLabelBody(string source, string label)
    {
        foreach (Match m in LabelRegex().Matches(source))
            if (m.Groups[1].Value.Equals(label, StringComparison.OrdinalIgnoreCase))
            {
                int start = m.Index + m.Length;
                Match next = LabelRegex().Match(source, start);
                return source[start..(next.Success ? next.Index : source.Length)];
            }
        throw new InvalidDataException($"Rótulo ASM não encontrado: {label}");
    }

    private static List<int> ParseValues(string text) => text.Split(',')
        .Select(x => x.Trim()).Where(x => x.Length > 0).Select(Number).Select(x => x & 255).ToList();

    private static int Number(string token)
    {
        string v = token.Trim();
        bool neg = v.StartsWith('-');
        if (neg) v = v[1..].Trim();
        int n = v.StartsWith('$') ? int.Parse(v[1..], NumberStyles.HexNumber, CultureInfo.InvariantCulture)
            : v.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? int.Parse(v[2..], NumberStyles.HexNumber, CultureInfo.InvariantCulture)
            : int.Parse(v, NumberStyles.Integer, CultureInfo.InvariantCulture);
        return neg ? -n : n;
    }
}
