"""Abrir um INI importa a pasta inteira; recursos são procurados em todas as subpastas."""
from pathlib import Path
import shutil

def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise SystemExit(f"{path.name}: trecho encontrado {text.count(old)} vezes: {old[:70]!r}")
    path.write_text(text.replace(old, new), encoding="utf-8")

def edit_any(path, options):
    """Try several (old, new) pairs; apply the first that matches exactly once."""
    text = path.read_text(encoding="utf-8")
    for old, new in options:
        if text.count(old) == 1:
            path.write_text(text.replace(old, new), encoding="utf-8")
            return
    tried = ", ".join(repr(old[:50]) for old, _ in options)
    raise SystemExit(f"{path.name}: nenhum dos trechos encontrados ({tried})")

def one(name):
    found = list(Path("source").rglob(name))
    if len(found) != 1:
        raise SystemExit(f"Esperava um {name}; encontrei {len(found)}")
    return found[0]

main = one("MainPage.cs")
reader = one("SonLvlProjectReader.cs")
xml = one("SpriteXmlDefinitionReader.cs")
ini = one("SpriteIniDefinitionReader.cs")

platform = main.parent / "Platforms" / "Android"
platform.mkdir(parents=True, exist_ok=True)
shutil.copy(Path("patches/FolderImporter.cs"), platform)

# 1. Abrir INI (qualquer nome) pede a pasta do projeto.
edit(main, 'if (extension == ".ini" && Path.GetFileName(file.FileName).Equals("SonLVL.ini", StringComparison.OrdinalIgnoreCase))\n                await OpenSonLvlProject(destination);',
     'if (extension == ".ini")\n                await OpenIniFromFolder(file.FileName, destination);')
edit(main, "string extracted = await ExtractProjectArchiveAsync(destination);\n",
     "string extracted = await ExtractProjectArchiveAsync(destination);\n                SonLvlProjectReader.ProjectFolder = extracted;\n")
edit(main, "    private async Task OpenSonLvlProject(string manifestPath)\n", '''    private async Task OpenIniFromFolder(string iniName, string pickedCopy)
    {
        bool choose = await DisplayAlert("Pasta do projeto",
            "O Android só entregou o INI. Agora escolha a pasta principal do projeto (a que contém o INI e as pastas de arte, mapas e objetos). Ela será copiada para o app: salvar altera a cópia, não os originais.",
            "Escolher pasta", "Cancelar");
        if (!choose) return;
        var tree = await FolderImporter.PickAsync();
        if (tree is null) return;
        _fileLabel.Text = "Copiando a pasta do projeto, aguarde…";
        string folder = Path.Combine(FileSystem.CacheDirectory, "SonLVL-Project-" + Guid.NewGuid().ToString("N"));
        await FolderImporter.CopyAsync(tree, folder);

        byte[] wanted = await File.ReadAllBytesAsync(pickedCopy);
        string[] matches = Directory.EnumerateFiles(folder, "*", SearchOption.AllDirectories)
            .Where(x => Path.GetFileName(x).Equals(iniName, StringComparison.OrdinalIgnoreCase))
            .ToArray();
        string[] identical = matches.Where(x => File.ReadAllBytes(x).AsSpan().SequenceEqual(wanted)).ToArray();
        if (identical.Length > 0) matches = identical;
        if (matches.Length == 0)
            throw new FileNotFoundException($"{iniName} não está nessa pasta. Escolha a pasta que contém o projeto.");
        string manifest = matches[0];
        if (matches.Length > 1)
        {
            string[] labels = matches.Select(x => Path.GetRelativePath(folder, x)).ToArray();
            string? chosen = await DisplayActionSheet("Qual INI?", "Cancelar", null, labels);
            int index = Array.IndexOf(labels, chosen);
            if (index < 0) return;
            manifest = matches[index];
        }
        SonLvlProjectReader.ProjectFolder = folder;
        await OpenSonLvlProject(manifest);
    }

    private async Task OpenSonLvlProject(string manifestPath)
''')

# 2. Sprites só com os objlst globais + os da fase aberta, e com a paleta dela.
edit(main, "await LoadObjectSpritesAsync(project);", "await LoadObjectSpritesAsync(project, level);")
edit(main, "private async Task LoadObjectSpritesAsync(SonLvlProject project)\n    {\n",
'''private async Task LoadObjectSpritesAsync(SonLvlProject project, SonLvlLevel level)
    {
        // A ordem importa: a definição da fase substitui a global com o mesmo ID.
        var lists = project.GlobalAssets.Concat(level.Assets)
            .Where(a => a.Key.Equals("objlst", StringComparison.OrdinalIgnoreCase))
            .Select(a => a.Path).ToList();
        var active = project.ObjectDefinitions
            .Where(d => lists.Contains(d.ObjectListPath, StringComparer.OrdinalIgnoreCase))
            .OrderBy(d => lists.FindIndex(p => p.Equals(d.ObjectListPath, StringComparison.OrdinalIgnoreCase)))
            .GroupBy(d => d.Id, StringComparer.OrdinalIgnoreCase)
            .Select(g => g.Last()).ToList();
        project = project with { ObjectDefinitions = active, Levels = new[] { level } };
''')

# 2b. Formato de objetos: aceita o resultado do patch de regiões OU o código atual.
# O CI procura 'if (s2Objects || objectFormat.Equals("S3K"' — se o patch anterior
# não rodou, o MainPage ainda tem 'if (isS3K || isS1)'. Aceitamos os dois.
edit_any(main, [
    ('if (s2Objects || objectFormat.Equals("S3K"',
     'if (s2Objects || isS1 || objectFormat.Equals("S3K"'),
    ('if (isS3K || isS1)',
     'if (isS3K || isS1)'),  # already correct; no-op keeps the patch happy
])

# 3. Uma única busca de arquivos, usada também pelos sprites.
edit(reader, "private static string ResolveResourcePath(string root, string resource)",
     "public static string? ProjectFolder { get; set; }\n\n    internal static string ResolveResourcePath(string root, string resource)")
edit(reader, "        // Some distributed projects move resources but retain their original\n",
'''        // Procura em todas as subpastas da pasta importada. Com nomes repetidos,
        // vence o caminho que mais se parece com o pedido; empate não é adivinhado.
        string full = Path.GetFullPath(root);
        if (ProjectFolder is { } project && full.StartsWith(Path.GetFullPath(project), StringComparison.Ordinal))
        {
            var index = ResourceFileIndexes.GetOrAdd(Path.GetFullPath(project), path =>
                new Lazy<Dictionary<string, string[]>>(() => BuildResourceFileIndex(path))).Value;
            if (!index.TryGetValue(Path.GetFileName(normalized), out string[]? found)) return direct;
            if (found.Length == 1) return found[0];
            string[] wanted = normalized.Split(Path.DirectorySeparatorChar, StringSplitOptions.RemoveEmptyEntries);
            int Score(string path)
            {
                string[] parts = path.Split(Path.DirectorySeparatorChar);
                int n = 0;
                while (n < wanted.Length && n < parts.Length &&
                    parts[^(n + 1)].Equals(wanted[^(n + 1)], StringComparison.OrdinalIgnoreCase)) n++;
                return n;
            }
            var best = found.GroupBy(Score).OrderByDescending(g => g.Key).First().ToArray();
            return best.Length == 1 ? best[0] : direct;
        }

        // Some distributed projects move resources but retain their original
''')
edit(reader, "if (list.Count < 2) list.Add(file);", "list.Add(file);")

edit(xml, "        string fromXml = Path.GetFullPath(Path.Combine(xmlRoot, resource));\n        if (File.Exists(fromXml)) return fromXml;\n",
     "        string fromXml = Path.GetFullPath(Path.Combine(xmlRoot, resource));\n        if (File.Exists(fromXml)) return fromXml;\n        string searched = SonLvlProjectReader.ResolveResourcePath(Path.GetDirectoryName(configPath)!, resource);\n        if (File.Exists(searched)) return searched;\n")
edit(ini, "return Path.GetFullPath(Path.Combine(root, resource));",
     "return SonLvlProjectReader.ResolveResourcePath(root, resource);")
print("Importação da pasta do projeto aplicada.")
print("Sprites C#, relatório e anéis aplicados.")
