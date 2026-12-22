using System.Text.RegularExpressions;
using SonLVL.Core.Projects;

namespace SonLVL.Core.Sprites;

/// <summary>
/// Aproximação para objetos definidos em C#: o código NÃO é executado. Lê como texto o
/// primeiro arquivo de arte, o primeiro mapa .asm e o quadro/paleta citados pela classe.
/// </summary>
public static class SpriteCodeDefinitionReader
{
    private static readonly Regex Art = new(@"(?:ReadFile|OpenArtFile)\(\s*""([^""]+)""\s*,\s*CompressionType\.(\w+)");
    private static readonly Regex Map = new(@"""([^""]+\.asm)""", RegexOptions.IgnoreCase);
    private static readonly Regex Frame = new(@"Map(?:ASM)?ToBmp\(\s*\w+\s*,\s*(?:\w+|""[^""]*"")\s*,\s*(\d+)\s*,\s*(\d+)");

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
                string body = code;
                if (type is not null)
                {
                    string name = type[(type.LastIndexOf('.') + 1)..].Trim();
                    Match start = Regex.Match(code, @"\bclass\s+" + Regex.Escape(name) + @"\b");
                    if (start.Success)
                    {
                        Match next = Regex.Match(code[(start.Index + start.Length)..], @"\bclass\s+\w+");
                        body = code.Substring(start.Index, start.Length + (next.Success ? next.Index : code.Length - start.Index - start.Length));
                    }
                }
                Match art = Art.Match(body);
                if (!art.Success) art = Art.Match(code);
                Match map = Map.Match(body);
                if (!map.Success) map = Map.Match(code);
                if (!art.Success || !map.Success)
                {
                    result.Add(new(definition.Id, definition.Name, "cs", Array.Empty<SpriteArtSource>(), null,
                        "objeto em C# sem arte/mapa que dê para ler sem executar o código."));
                    continue;
                }
                Match frame = Frame.Match(body);
                string artPath = SonLvlProjectReader.ResolveResourcePath(root, art.Groups[1].Value);
                string mapPath = SonLvlProjectReader.ResolveResourcePath(root, map.Groups[1].Value);
                var source = new SpriteArtSource(artPath, art.Groups[2].Value, -1, File.Exists(artPath));
                var mapping = new SpriteMappingSource(mapPath, "ASM", null, null, null,
                    frame.Success ? int.Parse(frame.Groups[1].Value) : 0,
                    frame.Success ? int.Parse(frame.Groups[2].Value) : 0,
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
}
