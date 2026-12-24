from pathlib import Path

matches = list(Path("source").rglob("SonLvlProjectReader.cs"))
if len(matches) != 1:
    raise SystemExit(f"Esperava um SonLvlProjectReader.cs; encontrei {len(matches)}")
path = matches[0]
text = path.read_text(encoding="utf-8")

def method(loop_var: str) -> str:
    return f'''    private static string ResolveResourcePath(string root, string resource)
    {{
        string normalized = resource.Replace('/', Path.DirectorySeparatorChar).Replace('\\\\', Path.DirectorySeparatorChar);
        string direct = Path.GetFullPath(Path.Combine(root, normalized));
        if (File.Exists(direct)) return direct;

        // SonLVL projects often store SonLVL.ini in an INI subfolder while
        // referenced resources are relative to the game/project root.
        DirectoryInfo? {loop_var} = new DirectoryInfo(Path.GetFullPath(root));
        for (int depth = 0; depth < 5 && {loop_var} is not null; depth++, {loop_var} = {loop_var}.Parent)
        {{
            string candidate = Path.GetFullPath(Path.Combine({loop_var}.FullName, normalized));
            if (File.Exists(candidate)) return candidate;
        }}
        return direct;
    }}'''

new = '''    private static string ResolveResourcePath(string root, string resource)
    {
        string normalized = resource.Replace('/', Path.DirectorySeparatorChar).Replace('\\\\', Path.DirectorySeparatorChar);
        string direct = Path.GetFullPath(Path.Combine(root, normalized));
        if (File.Exists(direct)) return direct;

        // SonLVL projects may keep the INI in a subfolder. First preserve the
        // relative path while resolving each segment case-insensitively.
        DirectoryInfo? searchRoot = new DirectoryInfo(Path.GetFullPath(root));
        for (int depth = 0; depth < 5 && searchRoot is not null; depth++, searchRoot = searchRoot.Parent)
        {
            string candidate = Path.GetFullPath(Path.Combine(searchRoot.FullName, normalized));
            if (File.Exists(candidate)) return candidate;
            string? insensitive = ResolveSegmentsCaseInsensitive(searchRoot.FullName, normalized);
            if (insensitive is not null) return insensitive;
        }

        // Some distributed projects move resources but retain their original
        // filenames. Recover only a unique basename match; never guess when
        // multiple files with that name exist.
        string fileName = Path.GetFileName(normalized);
        searchRoot = new DirectoryInfo(Path.GetFullPath(root));
        for (int depth = 0; depth < 2 && searchRoot is not null; depth++, searchRoot = searchRoot.Parent)
        {
            try
            {
                string? uniqueMatch = FindUniqueResourceByName(searchRoot.FullName, fileName);
                if (uniqueMatch is not null) return uniqueMatch;
            }
            catch (UnauthorizedAccessException) { }
            catch (DirectoryNotFoundException) { }
        }
        return direct;
    }

    private static readonly System.Collections.Concurrent.ConcurrentDictionary<string, Lazy<Dictionary<string, string[]>>> ResourceFileIndexes =
        new(StringComparer.OrdinalIgnoreCase);

    private static string? FindUniqueResourceByName(string root, string fileName)
    {
        var index = ResourceFileIndexes.GetOrAdd(Path.GetFullPath(root), path =>
            new Lazy<Dictionary<string, string[]>>(() => BuildResourceFileIndex(path))).Value;
        return index.TryGetValue(fileName, out string[]? matches) && matches.Length == 1 ? matches[0] : null;
    }

    private static Dictionary<string, string[]> BuildResourceFileIndex(string root)
    {
        var found = new Dictionary<string, List<string>>(StringComparer.OrdinalIgnoreCase);
        var pending = new Stack<string>();
        pending.Push(root);
        while (pending.Count > 0)
        {
            string current = pending.Pop();
            try
            {
                foreach (string file in Directory.EnumerateFiles(current))
                {
                    string name = Path.GetFileName(file);
                    if (!found.TryGetValue(name, out List<string>? list)) found[name] = list = new List<string>(2);
                    if (list.Count < 2) list.Add(file);
                }
                foreach (string directory in Directory.EnumerateDirectories(current)) pending.Push(directory);
            }
            catch (UnauthorizedAccessException) { }
            catch (DirectoryNotFoundException) { }
            catch (IOException) { }
        }
        return found.ToDictionary(pair => pair.Key, pair => pair.Value.ToArray(), StringComparer.OrdinalIgnoreCase);
    }

    private static string? ResolveSegmentsCaseInsensitive(string root, string relativePath)
    {
        string current = root;
        string[] parts = relativePath.Split(new[] { Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar },
            StringSplitOptions.RemoveEmptyEntries);
        foreach (string part in parts)
        {
            if (!Directory.Exists(current)) return null;
            string? next = Directory.EnumerateFileSystemEntries(current)
                .FirstOrDefault(p => Path.GetFileName(p).Equals(part, StringComparison.OrdinalIgnoreCase));
            if (next is null) return null;
            current = next;
        }
        return File.Exists(current) ? current : null;
    }'''

if new in text or "FindUniqueResourceByName" in text:
    print("Resolução robusta de caminhos já aplicada.")
else:
    applied = False
    for variant in (method("searchRoot"), method("folder")):
        if text.count(variant) == 1:
            text = text.replace(variant, new, 1)
            path.write_text(text, encoding="utf-8")
            print("Resolução de recursos por caminho case-insensitive e nome único aplicada:", path)
            applied = True
            break
    if not applied:
        print("AVISO: ResolveResourcePath não bateu com o texto esperado — mantido, o build continua.")
