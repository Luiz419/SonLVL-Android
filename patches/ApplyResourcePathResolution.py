from pathlib import Path

matches = list(Path("source").rglob("SonLvlProjectReader.cs"))
if len(matches) != 1:
    raise SystemExit(f"Esperava um SonLvlProjectReader.cs; encontrei {len(matches)}")
path = matches[0]
text = path.read_text(encoding="utf-8")

old = '''    private static string ResolveResourcePath(string root, string resource)
    {
        string normalized = resource.Replace('/', Path.DirectorySeparatorChar).Replace('\\\\', Path.DirectorySeparatorChar);
        string direct = Path.GetFullPath(Path.Combine(root, normalized));
        if (File.Exists(direct)) return direct;

        // SonLVL projects often store SonLVL.ini in an INI subfolder while
        // referenced resources are relative to the game/project root.
        DirectoryInfo? folder = new DirectoryInfo(Path.GetFullPath(root));
        for (int depth = 0; depth < 5 && folder is not null; depth++, folder = folder.Parent)
        {
            string candidate = Path.GetFullPath(Path.Combine(folder.FullName, normalized));
            if (File.Exists(candidate)) return candidate;
        }
        return direct;
    }'''
new = '''    private static string ResolveResourcePath(string root, string resource)
    {
        string normalized = resource.Replace('/', Path.DirectorySeparatorChar).Replace('\\\\', Path.DirectorySeparatorChar);
        string direct = Path.GetFullPath(Path.Combine(root, normalized));
        if (File.Exists(direct)) return direct;

        // SonLVL projects may keep the INI in a subfolder. First preserve the
        // relative path while resolving each segment case-insensitively.
        DirectoryInfo? folder = new DirectoryInfo(Path.GetFullPath(root));
        for (int depth = 0; depth < 5 && folder is not null; depth++, folder = folder.Parent)
        {
            string candidate = Path.GetFullPath(Path.Combine(folder.FullName, normalized));
            if (File.Exists(candidate)) return candidate;
            string? insensitive = ResolveSegmentsCaseInsensitive(folder.FullName, normalized);
            if (insensitive is not null) return insensitive;
        }

        // Some distributed projects move resources but retain their original
        // filenames. Recover only a unique basename match; never guess when
        // multiple files with that name exist.
        string fileName = Path.GetFileName(normalized);
        folder = new DirectoryInfo(Path.GetFullPath(root));
        for (int depth = 0; depth < 5 && folder is not null; depth++, folder = folder.Parent)
        {
            try
            {
                string[] matches = Directory.EnumerateFiles(folder.FullName, "*", SearchOption.AllDirectories)
                    .Where(p => Path.GetFileName(p).Equals(fileName, StringComparison.OrdinalIgnoreCase))
                    .Take(2).ToArray();
                if (matches.Length == 1) return matches[0];
            }
            catch (UnauthorizedAccessException) { }
            catch (DirectoryNotFoundException) { }
        }
        return direct;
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

if new in text:
    print("Resolução robusta de caminhos já aplicada.")
elif old in text.count(old) == 1:
    text = text.replace(old, new, 1)
    path.write_text(text, encoding="utf-8")
    print("Resolução de recursos por caminho case-insensitive e nome único aplicada:", path)
else:
    raise SystemExit("Método ResolveResourcePath não encontrado de forma única.")
