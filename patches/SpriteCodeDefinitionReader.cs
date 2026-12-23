using System.Text.RegularExpressions;
using SonLVL.Core.Projects;

namespace SonLVL.Core.Sprites;

/// <summary>
/// Objects defined in C# are not executed. The class is read as text and the first art
/// file plus the first mappings .asm it names are rendered. This matches the Sonic 1/2/3
/// disassemblies: OpenArtFile, MapASMToBmp (including a ternary path) and
/// BuildSpritesProperties("something.nem", "something.asm", ...).
/// </summary>
public static class SpriteCodeDefinitionReader
{
    private static readonly Regex ArtCall = new(@"(?:ReadFile|OpenArtFile|LoadArtFile)\(\s*@?""([^""]+)""\s*,\s*CompressionType\.(\w+)", RegexOptions.IgnoreCase);
    private static readonly Regex Quoted = new(@"@?""([^""]+)""", RegexOptions.IgnoreCase);
    private static readonly Regex MapCall = new(@"Map(?:ASM|DPLC)?ToBmp\s*\(([\s\S]*?)\)\s*;", RegexOptions.IgnoreCase);

    public static IReadOnlyList<SpriteXmlDefinition> Read(SonLvlProject project)
    {
        var result = new List<SpriteXmlDefinition>();
        string root = Path.GetDirectoryName(project.ConfigPath)!;
        var lists = new Dictionary<string, IniDocument>(StringComparer.OrdinalIgnoreCase);
        foreach (var definition in project.ObjectDefinitions)
        {
            if (definition.XmlPath is not null || definition.CodePath is null || !definition.CodeExists) continue;
            try
            {
                if (!lists.TryGetValue(definition.ObjectListPath, out IniDocument? list))
                    lists[definition.ObjectListPath] = list = IniDocument.Parse(File.ReadAllText(definition.ObjectListPath));
                string? type = list.Sections.FirstOrDefault(s => s.Name.Equals(definition.Id, StringComparison.OrdinalIgnoreCase))?.Get("codetype");
                string code = File.ReadAllText(definition.CodePath);
                string body = ClassBody(code, type);
                if (!TryFindArt(body, root, definition.CodePath, out string artPath, out string compression)
                    || !TryFindMap(body, root, definition.CodePath, out string mapPath, out int frame, out int palette))
                {
                    result.Add(new(definition.Id, definition.Name, "cs", Array.Empty<SpriteArtSource>(), null,
                        "objeto em C# sem arte/mapa que dê para ler sem executar o código."));
                    continue;
                }
                var source = new SpriteArtSource(artPath, compression, -1, File.Exists(artPath));
                var mapping = new SpriteMappingSource(mapPath, "ASM", null, null, null, frame, palette,
                    project.GameVersion, project.GameVersion, File.Exists(mapPath), true);
                result.Add(new(definition.Id, definition.Name, "cs", new[] { source }, mapping,
                    source.Exists && mapping.Exists ? null : "arte ou mapa citado no C# não foi encontrado."));
            }
            catch (Exception ex)
            {
                result.Add(new(definition.Id, definition.Name, "cs", Array.Empty<SpriteArtSource>(), null, ex.Message));
            }
        }
        return result;
    }

    private static string ClassBody(string code, string? type)
    {
        if (string.IsNullOrWhiteSpace(type)) return code;
        string name = type[(type.LastIndexOf('.') + 1)..].Trim();
        Match start = Regex.Match(code, @"\bclass\s+" + Regex.Escape(name) + @"\b");
        if (!start.Success) return code;
        Match next = Regex.Match(code[(start.Index + start.Length)..], @"\bclass\s+\w+");
        return code.Substring(start.Index, start.Length + (next.Success ? next.Index : code.Length - start.Index - start.Length));
    }

    private static bool TryFindArt(string body, string root, string codePath, out string path, out string compression)
    {
        path = "";
        compression = "";
        Match call = ArtCall.Match(body);
        if (call.Success && Resolve(root, codePath, call.Groups[1].Value, out path))
        {
            compression = call.Groups[2].Value;
            return true;
        }
        foreach (Match quoted in Quoted.Matches(body))
        {
            string value = quoted.Groups[1].Value.Trim();
            if (value.Equals("LevelArt", StringComparison.OrdinalIgnoreCase)) continue;
            string guessed = CompressionOf(value);
            if (guessed.Length == 0 || !Resolve(root, codePath, value, out path)) continue;
            compression = guessed;
            return true;
        }
        return false;
    }

    private static bool TryFindMap(string body, string root, string codePath, out string path, out int frame, out int palette)
    {
        path = "";
        frame = 0;
        palette = 0;
        Match call = MapCall.Match(body);
        if (call.Success)
        {
            string args = Regex.Replace(call.Groups[1].Value, @"@?""(?:\\.|[^""])*""", "\"\"");
            var numbers = Regex.Matches(args, @"\b(\d+)\b");
            if (numbers.Count >= 2)
            {
                frame = int.Parse(numbers[^2].Value);
                palette = int.Parse(numbers[^1].Value);
            }
            else if (numbers.Count == 1)
                palette = int.Parse(numbers[0].Value);
            if (PickExisting(call.Groups[1].Value, root, codePath, out path)) return true;
        }
        return PickExisting(body, root, codePath, out path);
    }

    private static bool PickExisting(string text, string root, string codePath, out string path)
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
    }

    /// <summary>Tries the .cs folder first (Sonic 1) and then the INI folder (Sonic 2 and 3K).</summary>
    private static bool Resolve(string root, string codePath, string relative, out string path)
    {
        string fromCode = Path.GetFullPath(Path.Combine(Path.GetDirectoryName(codePath)!, relative));
        if (File.Exists(fromCode)) { path = fromCode; return true; }
        path = SonLvlProjectReader.ResolveResourcePath(root, relative);
        return File.Exists(path);
    }

    private static string CompressionOf(string path)
    {
        string name = path.ToLowerInvariant();
        if (name.EndsWith(".nem")) return "Nemesis";
        if (name.EndsWith(".kosm")) return "KosinskiM";
        if (name.EndsWith(".kos")) return "Kosinski";
        if (name.EndsWith(".eni")) return "Enigma";
        if (name.EndsWith(".unc")) return "Uncompressed";
        return "";
    }
}
