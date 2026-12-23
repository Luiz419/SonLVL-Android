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
            if (definition.XmlPath is not null) continue;
            string? codeFile = definition.CodePath;
            if (codeFile is null || !File.Exists(codeFile))
                codeFile = FindInTree(root, codeFile ?? "");
            if (codeFile is null || !File.Exists(codeFile)) continue;
            try
            {
                if (!lists.TryGetValue(definition.ObjectListPath, out IniDocument? list))
                    lists[definition.ObjectListPath] = list = IniDocument.Parse(File.ReadAllText(definition.ObjectListPath));
                string? type = list.Sections.FirstOrDefault(s => s.Name.Equals(definition.Id, StringComparison.OrdinalIgnoreCase))?.Get("codetype");
                string code = File.ReadAllText(codeFile);
                string body = ClassBody(code, type);
                if (!TryFindArt(body, root, codeFile, out string artPath, out string compression)
                    || !TryFindMap(body, root, codeFile, out string mapPath, out int frame, out int palette))
                {
                    result.Add(new(definition.Id, definition.Name, "cs", Array.Empty<SpriteArtSource>(), null,
                        "objeto em C# sem arte/mapa que dê para ler sem executar o código."));
                    continue;
                }
                var source = new SpriteArtSource(artPath, compression, -1, File.Exists(artPath));
                string? dplc = FindDplc(body, root, codeFile);
                var mapping = new SpriteMappingSource(mapPath, "ASM", dplc, null, null, frame, palette,
                    project.GameVersion, project.GameVersion, File.Exists(mapPath), dplc is null || File.Exists(dplc));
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

    /// <summary>Tries the .cs folder first, then the INI folder, then every folder of the project.</summary>
    private static bool Resolve(string root, string codePath, string relative, out string path)
    {
        string fromCode = Path.GetFullPath(Path.Combine(Path.GetDirectoryName(codePath)!, relative));
        if (File.Exists(fromCode)) { path = fromCode; return true; }
        path = SonLvlProjectReader.ResolveResourcePath(root, relative);
        if (File.Exists(path)) return true;
        string? found = FindInTree(root, relative) ?? FindInTree(Path.GetDirectoryName(codePath) ?? root, relative);
        if (found is null) return false;
        path = found;
        return true;
    }

    private static string? FindDplc(string body, string root, string codePath)
    {
        foreach (Match quoted in Quoted.Matches(body))
        {
            string value = quoted.Groups[1].Value.Trim();
            if (!value.EndsWith(".asm", StringComparison.OrdinalIgnoreCase)) continue;
            if (!value.Contains("dplc", StringComparison.OrdinalIgnoreCase)) continue;
            if (Resolve(root, codePath, value, out string path)) return path;
        }
        return null;
    }

    /// <summary>
    /// The object ID in objGHZ.ini points at GHZ/Bridge.cs, but the art lives in
    /// another folder (artnem, _maps). Match the file name anywhere in the project.
    /// </summary>
    private static readonly Dictionary<string, string?> TreeCache = new(StringComparer.OrdinalIgnoreCase);

    private static string? FindInTree(string start, string relative)
    {
        if (string.IsNullOrWhiteSpace(relative) || string.IsNullOrWhiteSpace(start)) return null;
        string name = Path.GetFileName(relative.Replace('\\', '/'));
        if (name.Length == 0 || name.IndexOfAny(['*', '?', '<', '>', '|']) >= 0) return null;
        string cacheKey = start + "|" + relative.Replace('\\', '/');
        if (TreeCache.TryGetValue(cacheKey, out string? cached)) return cached;
        string[] wanted = relative.Replace('\\', '/').Split('/', StringSplitOptions.RemoveEmptyEntries);
        string? best = null;
        int bestScore = 0;
        var dir = new DirectoryInfo(start);
        for (int depth = 0; depth < 5 && dir is not null; depth++, dir = dir.Parent)
        {
            if (dir.Parent is null) break;
            IEnumerable<FileInfo> files;
            try { files = dir.EnumerateFiles(name, SearchOption.AllDirectories); }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { continue; }
            foreach (FileInfo file in files)
            {
                string[] parts = file.FullName.Split(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
                int score = 0;
                int n = Math.Min(wanted.Length, parts.Length);
                for (int i = 1; i <= n; i++)
                    if (parts[^i].Equals(wanted[^i], StringComparison.OrdinalIgnoreCase)) score++;
                    else break;
                if (score > bestScore) { bestScore = score; best = file.FullName; }
            }
            if (best is not null)
            {
                TreeCache[cacheKey] = best;
                return best;
            }
        }
        TreeCache[cacheKey] = best;
        return best;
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
