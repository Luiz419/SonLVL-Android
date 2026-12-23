using SonLVL.Core.Projects;

namespace SonLVL.Core.Sprites;

/// <summary>
/// Reads sprite definitions that are declared directly in objlst INI sections
/// (art=, artcmp=, mapasm=, mapasmlbl=, dplcasm=, frame=, pal=) instead of an XML file.
/// In Sonic 2 more than half of the objects (Buzzer, Signpost, Star Post, Masher...) use this form.
/// </summary>
public static class SpriteIniDefinitionReader
{
    public static IReadOnlyList<SpriteXmlDefinition> Read(SonLvlProject project)
    {
        ArgumentNullException.ThrowIfNull(project);
        var result = new List<SpriteXmlDefinition>();
        var documents = new Dictionary<string, IniDocument?>(StringComparer.OrdinalIgnoreCase);
        string projectRoot = Path.GetDirectoryName(project.ConfigPath) ?? string.Empty;
        foreach (SonLvlObjectDefinition definition in project.ObjectDefinitions)
        {
            if (definition.XmlPath is not null) continue;
            if (!documents.TryGetValue(definition.ObjectListPath, out IniDocument? document))
            {
                try { document = IniDocument.Parse(File.ReadAllText(definition.ObjectListPath)); }
                catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { document = null; }
                documents[definition.ObjectListPath] = document;
            }
            IniSection? section = document?.Sections
                .FirstOrDefault(s => s.Name.Equals(definition.Id, StringComparison.OrdinalIgnoreCase));
            if (section is null) continue;
            string? artValue = section.Get("art");
            string? asmValue = section.Get("mapasm");
            string? binaryValue = section.Get("map");
            bool isAsm = !string.IsNullOrWhiteSpace(asmValue);
            if (string.IsNullOrWhiteSpace(artValue) || (!isAsm && string.IsNullOrWhiteSpace(binaryValue))) continue;
            result.Add(Build(project, projectRoot, definition, section, artValue, isAsm ? asmValue! : binaryValue!, isAsm));
        }
        return result;
    }

    private static SpriteXmlDefinition Build(SonLvlProject project, string root, SonLvlObjectDefinition definition,
        IniSection section, string artValue, string mapValue, bool isAsm)
    {
        var problems = new List<string>();
        string compression = section.Get("artcmp") ?? string.Empty;
        var art = new List<SpriteArtSource>();
        foreach (string part in artValue.Split('|', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
        {
            (string file, int offset) = SplitOffset(part);
            if (file.Equals("LevelArt", StringComparison.OrdinalIgnoreCase))
            {
                problems.Add("usa a arte do próprio level (LevelArt), ainda não suportada");
                continue;
            }
            string path = Resolve(root, file);
            bool exists = path.Length > 0 && File.Exists(path);
            if (!exists) problems.Add($"arquivo de arte ausente: {Path.GetFileName(path)}");
            art.Add(new SpriteArtSource(path, compression, offset, exists));
        }
        if (art.Count == 0 && problems.Count == 0) problems.Add("nenhum arquivo de arte foi definido");

        string mapPath = Resolve(root, mapValue);
        bool mapExists = mapPath.Length > 0 && File.Exists(mapPath);
        if (!mapExists) problems.Add($"Mapping não encontrado: {Path.GetFileName(mapPath)}");
        if (!isAsm && !IsUncompressed(section.Get("mapcmp")))
            problems.Add("mapeamento binário comprimido ainda não é suportado");

        string? dplcValue = section.Get(isAsm ? "dplcasm" : "dplc");
        string? dplcPath = string.IsNullOrWhiteSpace(dplcValue) ? null : Resolve(root, dplcValue);
        bool dplcExists = dplcPath is null || File.Exists(dplcPath);
        if (!dplcExists) problems.Add($"DPLC não encontrado: {Path.GetFileName(dplcPath)}");
        if (!isAsm && dplcPath is not null && !IsUncompressed(section.Get("dplccmp")))
            problems.Add("DPLC binário comprimido ainda não é suportado");

        string? label = isAsm ? section.Get("mapasmlbl") : null;
        string? dplcLabel = isAsm ? section.Get("dplcasmlbl") : null;
        int frame = ParseInt(section.Get("frame"), 0);
        int startPalette = ParseInt(section.Get("pal"), 0);
        string version = section.Get("mapver") is { Length: > 0 } mapVersion ? mapVersion : project.GameVersion;
        string dplcVersion = section.Get("dplcver") is { Length: > 0 } dplcVer ? dplcVer : version;
        var mapping = new SpriteMappingSource(mapPath, isAsm ? "ASM" : "Binary", dplcPath,
            string.IsNullOrWhiteSpace(label) ? null : label,
            string.IsNullOrWhiteSpace(dplcLabel) ? null : dplcLabel,
            frame, startPalette, version, dplcVersion, mapExists, dplcExists);
        return new SpriteXmlDefinition(definition.Id, definition.Name, "ini", art, mapping,
            problems.Count == 0 ? null : string.Join("; ", problems) + ".");
    }

    private static (string File, int Offset) SplitOffset(string value)
    {
        int colon = value.LastIndexOf(':');
        if (colon > 0 && TryParseInt(value[(colon + 1)..], out int offset))
            return (value[..colon].Trim(), offset);
        return (value.Trim(), -1);
    }

    private static string Resolve(string root, string value)
    {
        string resource = value.Trim().Trim('"').Replace('\\', '/');
        if (resource.Length == 0) return string.Empty;
        if (Path.IsPathRooted(resource)) return Path.GetFullPath(resource);
        string direct = Path.GetFullPath(Path.Combine(root, resource));
        if (File.Exists(direct)) return direct;
        string? found = FindInTree(root, resource);
        if (found is not null) return found;
        return Path.GetFullPath(Path.Combine(root, resource));
    }

    private static string? FindInTree(string start, string relative)
    {
        string name = Path.GetFileName(relative.Replace('\\', '/'));
        if (name.Length == 0 || name.IndexOfAny(['*', '?', '<', '>', '|']) >= 0) return null;
        string[] wanted = relative.Replace('\\', '/').Split('/', StringSplitOptions.RemoveEmptyEntries);
        string? best = null;
        int bestScore = 0;
        var dir = new DirectoryInfo(start);
        for (int depth = 0; depth < 5 && dir is not null; depth++, dir = dir.Parent)
        {
            if (dir.Parent is null) break;
            try
            {
                foreach (FileInfo file in dir.EnumerateFiles(name, SearchOption.AllDirectories))
                {
                    string[] parts = file.FullName.Split(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
                    int score = 0;
                    int n = Math.Min(wanted.Length, parts.Length);
                    for (int i = 1; i <= n; i++)
                        if (parts[^i].Equals(wanted[^i], StringComparison.OrdinalIgnoreCase)) score++;
                        else break;
                    if (score > bestScore) { bestScore = score; best = file.FullName; }
                }
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { }
            if (best is not null) return best;
        }
        return best;
    }

    private static bool IsUncompressed(string? value)
        => string.IsNullOrWhiteSpace(value) || value.Trim().Equals("Uncompressed", StringComparison.OrdinalIgnoreCase);

    private static bool TryParseInt(string value, out int result)
    {
        string text = value.Trim();
        if (text.StartsWith("0x", StringComparison.OrdinalIgnoreCase))
            return int.TryParse(text[2..], System.Globalization.NumberStyles.HexNumber,
                System.Globalization.CultureInfo.InvariantCulture, out result);
        return int.TryParse(text, System.Globalization.NumberStyles.AllowLeadingSign,
            System.Globalization.CultureInfo.InvariantCulture, out result);
    }

    private static int ParseInt(string? value, int fallback)
        => value is not null && TryParseInt(value, out int parsed) ? parsed : fallback;
}
